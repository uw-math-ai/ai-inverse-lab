"""Lean verification of fixed targets using a closed, bounded tactic language.

Agents supply a proof body, never a file, import, theorem statement or command.
The allowlist excludes executable metaprogramming. Lean must close the fixed
goal and report only standard foundational axioms. Failure is not a counterexample.
"""
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

from .benchmarks import LEAN_DIR, LEAN_VERSION, load_benchmark
from .proof_language import ALLOWED_WORDS, FORBIDDEN_WORDS, WORDS, SAFE_CHARACTERS, introduced_names, referenced_words, tactic_heads
from .lean_input import normalize_proof, prepare_certificate, strip_comments
from .proof_diagnostics import repair_feedback

TIMEOUT_SECONDS = 30
MAX_OUTPUT_BYTES = 128 * 1024
MAX_PROOF_CHARS = 16000
STANDARD_AXIOMS = frozenset({"propext", "Classical.choice", "Quot.sound"})


def _digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":"), allow_nan=False).encode()).hexdigest()


class _LeanReceipt(dict):
    """In-process authority; a JSON flag cannot award a verified-proof score."""

    def __init__(self, result: dict, proposal: dict):
        super().__init__(result)
        self._result_digest = _digest(result)
        self._proposal_digest = _digest(proposal)


def is_verified_receipt(proposal: dict, result: dict) -> bool:
    return (isinstance(result, _LeanReceipt)
            and result.get("status") == "verified"
            and result._result_digest == _digest(result)
            and result._proposal_digest == _digest(proposal))


def _compiler_environment() -> dict:
    # No API credentials, LEAN_PATH, or project-specific plugin settings.
    allowed = ("PATH", "SYSTEMROOT", "TMPDIR", "TEMP", "TMP", "LANG")
    return {key: os.environ[key] for key in allowed if key in os.environ}


@lru_cache(maxsize=1)
def lean_status() -> dict:
    """Discover a local compiler; never install or download at runtime."""
    configured = os.environ.get("MATHAI_LEAN_BIN")
    lean_name = "lean.exe" if os.name == "nt" else "lean"
    installed = Path.home() / ".elan" / "toolchains" / f"leanprover--lean4---v{LEAN_VERSION}" / "bin" / lean_name
    executable = configured or (str(installed) if installed.is_file() else shutil.which("lean"))
    result = {"engine": "lean4", "required_version": LEAN_VERSION,
              "available": False, "executable": executable, "version": None}
    if not executable:
        return {**result, "reason": "Lean is not installed. Install the pinned toolchain or set MATHAI_LEAN_BIN."}
    try:
        checked = subprocess.run([executable, "--version"], cwd=LEAN_DIR,
                                 env=_compiler_environment(), capture_output=True,
                                 text=True, timeout=5, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        return {**result, "reason": f"Lean could not start: {exc}"}
    version = checked.stdout.strip()
    if checked.returncode or not re.search(rf"\bversion {re.escape(LEAN_VERSION)}(?:,|\))", version):
        return {**result, "version": version, "reason": "Lean does not match the pinned toolchain."}
    return {**result, "available": True, "version": version, "reason": None}


def _proof_error(proof: object, *, extra_identifiers: frozenset[str] = frozenset(), extra_symbols: str = '', lean_parser: bool = False) -> str | None:
    if not isinstance(proof, str) or not proof.strip() or len(proof) > MAX_PROOF_CHARS:
        return "Supply a nonempty Lean tactic body of at most 16000 characters."
    try: proof = strip_comments(proof)
    except ValueError as exc: return str(exc)
    characters_only = proof.translate(str.maketrans({c:' ' for c in extra_symbols}))
    if not SAFE_CHARACTERS.fullmatch(characters_only):
        bad = sorted({f'{c!r} (U+{ord(c):04X})' for c in characters_only if not SAFE_CHARACTERS.fullmatch(c)})
        return 'Unsupported proof characters: ' + ', '.join(bad) + '. Use the documented Lean syntax; strings and commands are not allowed.'
    words = set(WORDS.findall(proof))
    forbidden = {word for word in words if word.split(".")[0] in FORBIDDEN_WORDS and word not in extra_identifiers}
    if forbidden:
        return "Disallowed proof commands or identifiers: " + ", ".join(sorted(forbidden)) + "."
    if lean_parser:
        # The actual parser checks tactic structure; Lean elaboration resolves
        # term names and scopes. Keep the command/IO/metaprogramming deny rules.
        return None
    local_names = introduced_names(proof)
    if (tactic_heads(proof) & local_names) - ALLOWED_WORDS:
        return "A newly bound local name cannot introduce a new tactic. Use the documented tactic language."
    # Named argument labels are not identifier references. Filter their exact
    # token positions only; forbidden commands above are always scanned in full.
    unknown = referenced_words(proof) - ALLOWED_WORDS - local_names - extra_identifiers
    if unknown:
        return ("Unsupported Lean identifiers: " + ", ".join(sorted(unknown)) +
                ". Lean has not run. Use identifiers in verification_contract.proof_language; "
                "Mathlib is not installed. Use Lean core tactics and valid Lean 4 syntax, or submit no certificate.")
    return None


def _source(contract: dict, proof: str) -> str:
    # Indent every line; agent text cannot supply a top-level declaration.
    proof, _ = normalize_proof(proof)
    body = "\n".join("  " + line for line in proof.splitlines())
    # Accept either a tactic body or a complete `by` term without double wrapping.
    # The original proof still passes the same language gate and axiom audit.
    wrapper = "" if re.match(r"^by(?:\s|$)", proof.strip()) else " by"
    graph_namespace = 'open MathAILab.HiddenQ\n' if 'namespace MathAILab.HiddenQ' in contract['specification'] else ''
    return (contract["specification"] + "\nopen MathAILab\n"
            + graph_namespace +
            "set_option maxHeartbeats 200000\nset_option maxRecDepth 512\n"
            f"theorem MathAILab.candidate : {contract['target']} :={wrapper}\n{body}\n\n"
            "#print axioms MathAILab.candidate\n")


def _compile(source: str, executable: str) -> dict:
    started = time.monotonic()
    # File-backed diagnostics avoid unbounded in-memory subprocess output.
    with tempfile.TemporaryDirectory(prefix="mathai-lean-") as temporary:
        directory = Path(temporary)
        (directory / "Candidate.lean").write_text(source, encoding="utf-8")
        with (directory / "diagnostics.txt").open("w+b") as output:
            process = subprocess.Popen(
                [executable, "--json", "-j1", "-M2048", "Candidate.lean"],
                cwd=directory, env=_compiler_environment(), stdin=subprocess.DEVNULL,
                stdout=output, stderr=subprocess.STDOUT, shell=False,
            )
            timed_out = False
            try:
                process.wait(timeout=TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                timed_out = True
                process.kill()
                process.wait(timeout=5)
            output.seek(0)
            raw = output.read(MAX_OUTPUT_BYTES + 1)
    return {"return_code": process.returncode, "timed_out": timed_out,
            "output_truncated": len(raw) > MAX_OUTPUT_BYTES,
            "output": raw[:MAX_OUTPUT_BYTES].decode("utf-8", errors="replace"),
            "elapsed_seconds": round(time.monotonic() - started, 4)}


def _axioms(output: str) -> list[str] | None:
    # Parse compiler JSON info, not arbitrary stdout or source text.
    audits = []
    for line in output.splitlines():
        try:
            item = json.loads(line)
        except (ValueError, TypeError):
            continue
        if not isinstance(item, dict) or item.get("severity") != "information":
            continue
        message = item.get("data", "")
        if not isinstance(message, str):
            continue
        if message == "'MathAILab.candidate' does not depend on any axioms":
            audits.append([])
        match = re.fullmatch(r"'MathAILab\.candidate' depends on axioms: \[([^\]]*)\]", message, re.DOTALL)
        if match:
            audits.append([name.strip() for name in match[1].split(",") if name.strip()])
    return audits[0] if len(audits) == 1 else None


def verify(proposal: dict, benchmark: dict, *, context=None) -> dict:
    result = {
        "engine": "lean4", "status": "inconclusive", "target": "formal_proof",
        "scope": "Only the repository-owned Lean statement; prose and experimental modelling require review.",
        "independently_verified": False, "certificate_valid": None,
        "checks": [], "gaps": [], "summary": "No formal proof has been verified.",
    }
    try:
        trusted = load_benchmark(benchmark["id"])
    except (KeyError, TypeError, ValueError):
        result["gaps"] = ["This verifier does not support the requested benchmark."]
        return result
    if benchmark != trusted:
        result.update(status="rejected", gaps=["Benchmark packet differs from the repository-owned specification."])
        return result
    contract = trusted["verification_contract"]
    if context is not None:
        from .q_dependency import CheckedDependencyContext
        if not isinstance(context,CheckedDependencyContext) or not context.valid_for(trusted):
            result.update(status='rejected',gaps=['Invalid or stale checked dependency context.'])
            return result
        contract={**contract,'specification':context.source,
                  'trusted_extra_identifiers':list(contract.get('trusted_extra_identifiers',[]))+context.names}
        result['checked_dependencies']=context.evidence
    result["benchmark_sha256"] = _digest(trusted)
    result["target_id"] = contract.get("target_id")
    result["formal_target"] = contract.get("target")
    if contract.get("status") != "ready":
        result.update(status="formalization_pending", summary="This benchmark's exact theorem has not yet been formalized in Lean.")
        result["gaps"] = ["Complete and review the formal statement before submitting a proof. No substitute theorem is accepted."]
        return result
    if not isinstance(proposal, dict):
        result["gaps"] = ["Proposal must be an object."]
        return result
    # Prose is evidence for human review, never the source of a Lean declaration.
    # Even a wildly different narrative cannot weaken the repository-owned goal.
    result["narrative_alignment"] = {
        "claim_text_matches": proposal.get("claim") == trusted["statement"],
        "assumptions_text_match": proposal.get("assumptions") == trusted["assumptions"],
        "semantic_equivalence": "not_assessed",
        "blocks_formal_check": False,
    }
    result["target_binding"] = "repository_owned"
    certificate = proposal.get("certificate")
    if certificate is None:
        result["gaps"] = ["No Lean certificate was submitted. Natural-language reasoning alone is not checked by Lean."]
        return result
    if (not isinstance(certificate, dict) or set(certificate)-{"kind", "target_id", "proof", "steps"}
            or certificate.get("kind") != "lean4" or certificate.get("target_id") != contract["target_id"]):
        result.update(status="rejected", gaps=["Supply a lean4 certificate for this exact target_id."])
        return result
    try:
        proof, preparation = prepare_certificate(certificate)
        result['proof_input'] = preparation
    except (ValueError,TypeError,KeyError) as exc:
        result.update(status='rejected', gaps=[str(exc)])
        result['repair_feedback'] = repair_feedback(result,contract)
        return result
    use_parser = contract.get('proof_parser') == 'lean-ast-v1'
    error = _proof_error(proof, extra_identifiers=frozenset(contract.get('trusted_extra_identifiers', [])), extra_symbols=contract.get('trusted_extra_symbols',''), lean_parser=use_parser)
    if error:
        result.update(status="rejected", gaps=[error])
        result['repair_feedback'] = repair_feedback(result,contract)
        return result
    source = _source(contract, proof)
    result.update(source=source, source_sha256=hashlib.sha256(source.encode()).hexdigest())
    status = lean_status()
    result["toolchain"] = dict(status)
    if not status["available"]:
        result.update(status="unavailable", gaps=[status["reason"]], summary="Lean is unavailable; no proof check ran.")
        return result
    if use_parser:
        from .lean_syntax import check_syntax, parser_diagnostics
        try:
            parsed = check_syntax(proof, status['executable'])
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
            result.update(status='error', gaps=['Lean syntax validation unavailable: '+str(exc)])
            return result
        result['syntax_check'] = parsed
        if parsed['status'] == 'rejected':
            result.update(status='rejected', gaps=[parsed['message']])
            result['repair_feedback'] = repair_feedback(result,contract)
            return result
        if parsed['status'] == 'syntax_error':
            result.update(status='failed', compiler=parser_diagnostics(parsed, source),
                          gaps=['Lean could not parse the proof. Inspect the exact syntax diagnostic.'],
                          summary='Lean syntax check failed before tactic execution; no proof was verified.')
            result['repair_feedback'] = repair_feedback(result,contract)
            result['repair_feedback'].update(category='lean_syntax', goal=None, enclosing_obligation=None,
                next_action='Correct the syntax at the reported proof line. Lean has not elaborated the proof yet.')
            return result
    try:
        compilation = _compile(source, status["executable"])
    except (OSError, subprocess.SubprocessError) as exc:
        result.update(status="error", gaps=[f"Lean could not run: {exc}"])
        return result
    result["compiler"] = compilation
    if compilation["timed_out"]:
        result.update(status="timeout", gaps=["Lean exceeded the 30-second verification limit."],
                      summary="Proof check timed out; no conclusion about the claim.")
        return result
    if compilation["return_code"] or compilation["output_truncated"]:
        result.update(status="failed", certificate_valid=False,
                      gaps=["Lean did not close the fixed goal. Inspect compiler diagnostics and repair the proof."],
                      summary="Formal proof attempt failed to check; this does not refute the mathematical statement.")
        result['repair_feedback'] = repair_feedback(result,contract)
        return result
    axioms = _axioms(compilation["output"])
    result["axioms"] = axioms
    if axioms is None or set(axioms) - STANDARD_AXIOMS:
        result.update(status="rejected", certificate_valid=False,
                      gaps=["Missing axiom audit or nonstandard axioms (including sorryAx); proof rejected."])
        return result
    result.update(status="verified", independently_verified=True, certificate_valid=True,
                  checks=[{"kind": "lean_kernel", "passed": True}, {"kind": "axiom_audit", "passed": True, "axioms": axioms}],
                  summary="Lean verified the fixed formal target with only standard foundational axioms. "
                          "Claims beyond that target and the prose/model interpretation require separate review.")
    return _LeanReceipt(result, proposal)
