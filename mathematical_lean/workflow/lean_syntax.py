"""Parser-only Lean validation: syntax boundaries come from Lean, not line regexes."""
from functools import lru_cache
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


# Closed tactic syntax, measured from trusted fixtures with the pinned compiler.
# These include structural/parser nodes, not just executable tactic roots.
TACTIC_KINDS = frozenset('''
allGoals apply assumption case caseArg cases change constructor dsimp elimTarget
exact first grind induction inductionAlt inductionAltLHS inductionAlts intro intros
location locationWildcard locationHyp omega optConfig refine renameI revert rwRule
rwRuleSeq rwSeq show simp simpAll simpArgs simpLemma simpa simpaArgsRest subst
tacticHave__ tacticLet__ tacticRfl tacticSeq tacticSeq1Indented tacticSeqBracketed
tacticTrivial «tacticNext_=>_» obtain rcases rcasesPat.one rcasesPat.tuple
rcasesPatLo rcasesPatMed paren
'''.split())
OTHER_KINDS = frozenset(('null', 'group', 'hygieneInfo', 'num', 'scientific', 'fieldIdx',
    'tacticFunext___', '«tacticBy_cases_:_»', 'Lean.calcFirstStep', 'Lean.calcStep',
    'Lean.calcSteps', 'Lean.calcTactic', 'Lean.cdot', 'Lean.cdotTk'))


def allowed_kind(kind):
    if kind.startswith('Lean.Parser.Tactic.'):
        name = kind.removeprefix('Lean.Parser.Tactic.')
        return name in TACTIC_KINDS or name.startswith('rcasesPat.')
    return (kind in OTHER_KINDS or kind.startswith('Lean.Parser.Term.')
            or kind.startswith(('«term', 'term')))


@lru_cache(maxsize=128)
def _parse(proof, executable, helper_source):
    from .verification import _compiler_environment
    owner, utility = _native_utility(executable, helper_source)
    env = _compiler_environment()
    env['PATH'] = str(Path(executable).parent)+os.pathsep+env.get('PATH','')
    with tempfile.TemporaryDirectory(prefix='mathai-proof-syntax-') as folder:
        folder = Path(folder)
        data = folder/'proof.json'
        term = 'by\n'+'\n'.join('  '+line for line in proof.splitlines())
        data.write_text(json.dumps([term], ensure_ascii=False), encoding='utf-8')
        result = subprocess.run([str(utility), str(data), str(Path(executable).parent.parent)],
                                cwd=folder, env=env, capture_output=True,
                                text=True, encoding='utf-8', errors='replace', timeout=30)
        if result.returncode:
            raise RuntimeError('Trusted Lean syntax utility failed: '+result.stdout[:1500]+result.stderr[:1500])
        return json.loads(result.stdout)[0]


@lru_cache(maxsize=4)
def _native_utility(executable, helper_source):
    """Compile trusted parser code once; never compile or run submitted tactics here.

    The Lean interpreter's marshalling of larger Syntax objects is too expensive.
    Lake's supportInterpreter exports the standard parser-extension symbols.
    The TemporaryDirectory owner remains alive with the cached executable.
    """
    from .verification import _compiler_environment
    from .benchmarks import LEAN_VERSION
    owner = tempfile.TemporaryDirectory(prefix='mathai-parser-build-')
    folder = Path(owner.name)
    (folder/'ProofSyntax.lean').write_text(helper_source, encoding='utf-8')
    (folder/'lakefile.lean').write_text('import Lake\nopen Lake DSL\npackage syntaxcheck\nlean_exe proofsyntax where\n  root := `ProofSyntax\n  supportInterpreter := true\n', encoding='utf-8')
    (folder/'lean-toolchain').write_text('leanprover/lean4:v'+LEAN_VERSION+'\n', encoding='utf-8')
    suffix = '.exe' if os.name == 'nt' else ''
    tools = Path(executable).parent
    env = _compiler_environment()
    env['PATH'] = str(tools)+os.pathsep+env.get('PATH','')
    try:
        result = subprocess.run([str(tools/('lake'+suffix)), 'build', 'proofsyntax'],
                                cwd=folder, env=env, capture_output=True,
                                text=True, encoding='utf-8', errors='replace', timeout=120)
        if result.returncode:
            raise RuntimeError('Could not build trusted parser utility: '+result.stdout[-1500:]+result.stderr[-1500:])
    except BaseException:
        owner.cleanup()
        raise
    return owner, folder/'.lake'/'build'/'bin'/('proofsyntax'+suffix)


def check_syntax(proof, executable):
    helper = Path(__file__).with_name('lean')/'ProofSyntax.lean'
    parsed = _parse(proof, executable, helper.read_text(encoding='utf-8'))
    if parsed.get('error'):
        return {'status': 'syntax_error', 'message': parsed['error']}
    unsupported = sorted({kind for kind in parsed['nodes'] if not allowed_kind(kind)})
    if unsupported:
        return {'status': 'rejected', 'message': 'Unsupported Lean syntax nodes: '+', '.join(unsupported)}
    return {'status': 'accepted', 'parser': 'Lean.Parser.runParserCategory',
            'note': 'Parsed without executing tactics. Elaboration and the axiom audit remain required.'}


def parser_diagnostics(result, source):
    """Map parser-only locations onto the actual generated candidate file."""
    message = result['message']
    match = re.match(r'<input>:(\d+):(\d+):\s*(.*)', message, re.S)
    start = source[:source.rfind('theorem MathAILab.candidate')].count('\n')+1
    line = start+int(match[1])-1 if match else start
    diagnostic = {'severity': 'error', 'data': match[3] if match else message,
                  'pos': {'line': line, 'column': max(0, int(match[2])-1) if match else 0}}
    return {'return_code': 1, 'timed_out': False, 'output_truncated': False,
            'phase': 'lean_parser', 'output': json.dumps(diagnostic, ensure_ascii=False)+'\n'}
