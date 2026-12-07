"""Rebuild and audit the structured hidden-q proof with the pinned Lean compiler.

Usage:
    python -m workflow.check_hidden_q --report path/to/check.json --require-full

Every source is copied to a fresh build directory. HiddenQSpec is generated from
the immutable registered specification, so an old .olean cannot supply evidence.
No model API, credential, campaign log, or candidate theorem statement is used.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

from .lean_input import strip_comments
from .q_obligations import specification_source
from .verification import STANDARD_AXIOMS, lean_status


LEAN_DIR = Path(__file__).with_name('lean')
MODULES = (
    'HiddenQSpec', 'HiddenQFiniteSums', 'HiddenQMoments', 'HiddenQForcing',
    'HiddenQPropagation', 'HiddenQRenewal', 'HiddenQStructured',
    'HiddenQIdentifiability',
)
FULL_TARGET = 'MathAILab.HiddenQRecoveryGoal'
_NAME = r"[A-Za-z_][A-Za-z0-9_'.]*"


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def _environment(build_dir: Path) -> dict[str, str]:
    # Do not forward provider credentials or ambient Lean/plugin search paths.
    keep = ('PATH', 'SYSTEMROOT', 'TEMP', 'TMP', 'TMPDIR', 'LANG')
    env = {key: os.environ[key] for key in keep if key in os.environ}
    env['LEAN_PATH'] = str(build_dir)
    return env


def _compile(executable: str, build: Path, module: str, source: str,
             timeout: int) -> dict:
    path = build / (module + '.lean')
    path.write_text(source, encoding='utf-8')
    start = time.monotonic()
    try:
        result = subprocess.run(
            [executable, '--json', '--root=' + str(build), '-o',
             str(build / (module + '.olean')), str(path)],
            cwd=build, env=_environment(build), capture_output=True,
            text=True, encoding='utf-8', errors='replace', timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {'status': 'failed', 'return_code': None, 'seconds': round(time.monotonic()-start, 3),
                'diagnostics': [{'severity': 'error', 'data': f'Compilation exceeded {timeout} seconds.'}]}
    diagnostics = []
    for line in (result.stdout + '\n' + result.stderr).splitlines():
        if not line.strip():
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            message = {'severity': 'unstructured', 'data': line}
        diagnostics.append(message)
    return {'status': 'passed' if result.returncode == 0 else 'failed',
            'return_code': result.returncode,
            'seconds': round(time.monotonic()-start, 3), 'diagnostics': diagnostics}


def _theorems(source: str) -> list[str]:
    """Read namespace-qualified theorem names from these ordinary Lean modules.

    The compiler remains the authority. An unsupported declaration form cannot
    create a successful audit: missing #print output is always an audit failure.
    """
    namespaces = []
    declarations = []
    for line in strip_comments(source).splitlines():
        namespace = re.match(r'^\s*namespace\s+(' + _NAME + r')\s*$', line)
        if namespace:
            namespaces.append(namespace.group(1))
            continue
        end = re.match(r'^\s*end(?:\s+(' + _NAME + r'))?\s*$', line)
        if end:
            if namespaces:
                namespaces.pop()
            continue
        theorem = re.match(r'^\s*(?:@\[[^\]]*\]\s*)?(?:protected\s+)?theorem\s+(' + _NAME + r')(?=\s|\()', line)
        if theorem:
            name = theorem.group(1)
            declarations.append('.'.join(namespaces + [name]))
    return declarations


def _imports(source: str) -> list[str]:
    return [name for line in strip_comments(source).splitlines()
            if line.startswith('import ') for name in line[7:].split()]


def _order(sources: dict[str, str]) -> list[str]:
    done = set()
    visiting = set()
    result = []
    def visit(module):
        if module in visiting:
            raise ValueError('Cyclic Lean module imports: ' + module)
        if module in done:
            return
        visiting.add(module)
        for dependency in _imports(sources[module]):
            if dependency.startswith('HiddenQ') and dependency not in sources:
                raise ValueError(f'{module} imports unavailable module {dependency}.')
            if dependency in sources:
                visit(dependency)
        visiting.remove(module)
        done.add(module)
        result.append(module)
    for module in sources:
        visit(module)
    return result


def _axiom_records(names: list[str], compiled: dict) -> list[dict]:
    found = {}
    for message in compiled.get('diagnostics', []):
        text = str(message.get('data', ''))
        match = re.fullmatch(r"'([^']+(?:'[^ ]*)?)' depends on axioms: \[([^\]]*)\]", text)
        if match:
            found[match.group(1)] = [x.strip() for x in match.group(2).split(',') if x.strip()]
        match = re.fullmatch(r"'([^']+(?:'[^ ]*)?)' does not depend on any axioms", text)
        if match:
            found[match.group(1)] = []
    records = []
    for name in names:
        axioms = found.get(name)
        records.append({'name': name, 'axioms': axioms,
                        'status': 'passed' if axioms is not None and set(axioms) <= STANDARD_AXIOMS else 'failed'})
    return records


def _discover_main(sources: dict[str, str]) -> str | None:
    """Only an unparameterized theorem is eligible for automatic discovery.

    Even that candidate must pass a separately compiled exact-type witness.
    A conditional theorem is never counted merely because its axioms are clean.
    """
    source = sources.get('HiddenQStructured', '')
    clean = strip_comments(source)
    direct = re.findall(
        r'\btheorem\s+(' + _NAME + r')\s*:\s*(?:MathAILab\.)?HiddenQRecoveryGoal\s*:=', clean)
    names = _theorems(source)
    candidates = [name for name in names if name.rsplit('.', 1)[-1] in direct]
    return candidates[-1] if candidates else None


def check(*, main_theorem: str | None = None, timeout: int = 120) -> dict:
    compiler = lean_status()
    report = {
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'kind': 'local_structured_hidden_q_proof_check',
        'provenance': 'Assistant-directed development of reusable Lean proofs; independent of the capped model-agent campaign. Original campaign outcomes are unchanged.',
        'compiler': compiler, 'target': FULL_TARGET,
        'modules': [], 'missing_optional_modules': [], 'axiom_audit': {},
        'full_target': {'status': 'unproved', 'theorem': main_theorem,
                        'reason': 'No exact complete-theorem witness has been checked.'},
        'validation_passed': False, 'full_theorem_verified': False,
    }
    if not compiler.get('available'):
        report['error'] = compiler.get('reason', 'Pinned Lean compiler unavailable.')
        return report
    sources = {'HiddenQSpec': specification_source()}
    for module in MODULES[1:]:
        path = LEAN_DIR / (module + '.lean')
        if path.is_file():
            sources[module] = path.read_text(encoding='utf-8')
        else:
            report['missing_optional_modules'].append(module)
    report['specification_sha256'] = _digest(sources['HiddenQSpec'])
    try:
        order = _order(sources)
    except ValueError as exc:
        report['error'] = str(exc)
        return report
    with tempfile.TemporaryDirectory(prefix='mathai-hiddenq-proof-') as directory:
        build = Path(directory)
        passed = []
        names = []
        for module in order:
            result = _compile(compiler['executable'], build, module, sources[module], timeout)
            report['modules'].append({'name': module, 'source_sha256': _digest(sources[module]),
                                      'generated_from_registered_specification': module == 'HiddenQSpec', **result})
            if result['status'] == 'passed':
                passed.append(module)
                names.extend(_theorems(sources[module]))
        if len(passed) != len(order):
            report['error'] = 'At least one proof module failed to compile; no complete-theorem claim is made.'
            return report
        audit_source = '\n'.join('import ' + module for module in passed) + '\n'
        audit_source += '\n'.join('#print axioms ' + name for name in names) + '\n'
        audited = _compile(compiler['executable'], build, 'HiddenQAxiomAudit', audit_source, timeout)
        records = _axiom_records(names, audited)
        audit_ok = audited['status'] == 'passed' and bool(records) and all(x['status'] == 'passed' for x in records)
        report['axiom_audit'] = {'status': 'passed' if audit_ok else 'failed',
                                 'allowed_axioms': sorted(STANDARD_AXIOMS), 'declarations': records,
                                 'compiler': audited}
        report['validation_passed'] = audit_ok
        if not audit_ok:
            report['error'] = 'A theorem failed the complete axiom audit.'
            return report
        chosen = main_theorem or _discover_main(sources)
        report['full_target']['theorem'] = chosen
        if chosen is None:
            report['full_target']['reason'] = 'Supporting proofs are valid; an unconditional main theorem was not found.'
            return report
        if not re.fullmatch(_NAME, chosen):
            report['full_target'].update(status='failed', reason='Invalid main-theorem identifier.')
            return report
        witness = '\n'.join('import ' + module for module in passed) + '\n'
        witness += 'theorem MathAILab.HiddenQExactMainWitness : ' + FULL_TARGET + ' := ' + chosen + '\n'
        witness += '#print axioms MathAILab.HiddenQExactMainWitness\n'
        checked = _compile(compiler['executable'], build, 'HiddenQMainWitness', witness, timeout)
        witness_records = _axiom_records(['MathAILab.HiddenQExactMainWitness'], checked)
        full_ok = checked['status'] == 'passed' and all(x['status'] == 'passed' for x in witness_records)
        report['full_target'] = {'status': 'verified' if full_ok else 'failed',
                                 'theorem': chosen, 'target': FULL_TARGET,
                                 'axioms': witness_records[0]['axioms'], 'compiler': checked,
                                 'reason': 'The exact original target has a closed, axiom-audited proof.' if full_ok else
                                           'The supplied theorem does not close the exact target without additional premises, or failed the axiom audit.'}
        report['full_theorem_verified'] = full_ok
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, help='Write the full JSON result to this path.')
    parser.add_argument('--main-theorem', help='Qualified constant to check against the exact main target.')
    parser.add_argument('--require-full', action='store_true', help='Exit nonzero unless the full theorem is verified.')
    parser.add_argument('--timeout', type=int, default=120, help='Per-module compiler timeout in seconds.')
    args = parser.parse_args()
    if args.timeout < 1:
        parser.error('--timeout must be positive')
    report = check(main_theorem=args.main_theorem, timeout=args.timeout)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(text+'\n', encoding='utf-8')
    print(text)
    if not report['validation_passed']:
        return 1
    if report['full_target']['status'] == 'failed':
        return 1
    if args.require_full and not report['full_theorem_verified']:
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
