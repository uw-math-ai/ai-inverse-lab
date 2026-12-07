"""Checked interface examples and deterministic failure routing; no target solutions."""
import hashlib
import json
import re

from .verification import _axioms, _compile, _proof_error, _source, lean_status, STANDARD_AXIOMS
from .proof_language import LOCAL_NAME


TUTORIALS = [
    {"goal": "∀ (P : Prop), P → P", "body": "intro P h\nexact h"},
    {"goal": "∀ (K : Type) [Lean.Grind.Field K] (a b : K), a = b → b = a",
     "body": "intro K inst a b h\nexact Eq.symm h"},
    {"goal": "∀ (K : Type) [Lean.Grind.Field K], ∃ x : K, x = x",
     "body": "intro K inst\nexact ⟨0, rfl⟩"},
]


def interface_guide() -> dict:
    return {
        "version": 1,
        "examples": TUTORIALS,
        "plan_example": {"goal": "∀ (P : Prop), P → P", "steps": [
            {"tactic": "intro", "arguments": "P h", "indent": 0},
            {"tactic": "exact", "arguments": "h", "indent": 0}]},
        "instructions": [
            "Return only a Lean 4 tactic body, without code fences. Ordinary comments and an outer by are accepted and normalized.",
            "Introduce every quantified variable and the field instance before using them. Name the instance inst, not _.",
            "Use newlines and indentation, not Lean 3 comma/brace proof syntax.",
            "Supply witnesses with exact ⟨..., proof⟩ for an existential goal. Uniform witnesses may work for every field.",
            "Lean core includes grind for field algebra and propositional reasoning. Use only the supplied identifiers.",
            "Never invent a lemma name. Keep the fixed target and all hypotheses. Missing mathematical steps must remain disclosed.",
        ],
    }


from .lean_input import render_plan


def check_tutorials() -> dict:
    compiler = lean_status()
    if not compiler["available"]:
        return {"passed": False, "reason": compiler["reason"], "results": []}
    results = []
    for example in TUTORIALS:
        error = _proof_error(example["body"])
        source = _source({"specification": "import Lean\nnamespace MathAILab\nend MathAILab\n",
                          "target": example["goal"]}, example["body"])
        checked = _compile(source, compiler["executable"]) if not error else {}
        axioms = _axioms(checked.get("output", ""))
        passed = (not error and checked.get("return_code") == 0 and not checked.get("timed_out")
                  and not checked.get("output_truncated") and axioms is not None
                  and not (set(axioms) - STANDARD_AXIOMS))
        results.append({"goal": example["goal"], "passed": bool(passed), "error": error, "compiler": checked})
    return {"passed": all(row["passed"] for row in results), "results": results}


def certificate_fingerprint(proposal: dict) -> str | None:
    cert = proposal.get("certificate") or {}
    proof = cert.get("proof")
    if cert.get('steps'):
        return hashlib.sha256(json.dumps([cert.get('target_id'),cert['steps']],sort_keys=True).encode()).hexdigest()
    if not isinstance(proof, str) or not proof.strip():
        return None
    # Token identity ignores whitespace while preserving token boundaries.
    tokens = re.findall(r"\w+|[^\w\s]", proof)
    return hashlib.sha256(json.dumps([cert.get("target_id"), tokens]).encode()).hexdigest()


def classify_failure(result: dict) -> dict:
    status = result.get("status")
    message = " ".join(result.get("gaps", []))
    output = result.get("compiler", {}).get("output", "")
    text = (message + " " + output).lower()
    if status == "verified":
        category, action = "verified", "preserve_proof"
    elif status == "formalization_pending":
        category, action = "specification", "review_statement"
    elif status in ("unavailable", "error", "timeout") or result.get("compiler", {}).get("output_truncated"):
        category, action = "infrastructure", "stop"
    elif status == "rejected" and not result.get("compiler"):
        category, action = "submission", "formalize"
    elif status == "inconclusive" and not result.get("compiler"):
        category, action = "missing_certificate", "formalize"
    elif any(term in text for term in ("unknown identifier", "unexpected", "unknown tactic", "application type mismatch", "type mismatch")):
        category, action = "lean_interface", "formalize"
    else:
        category, action = "proof_obligation", "reconsider_argument"
    return {"category": category, "suggested_action": action,
            "reached_lean": bool(result.get("compiler")), "status": status}


def stagnation_count(records: list[dict]) -> int:
    """Consecutive identical certificates or identical final blocking diagnostics."""
    if not records or records[-1]["verification"].get("status") == "verified":
        return 0
    def signature(record):
        result = record["verification"]
        category = classify_failure(result)["category"]
        diagnostics = result.get("compiler", {}).get("output") or result.get("gaps", [])
        return certificate_fingerprint(record["proposal"]), category, diagnostics
    latest = signature(records[-1])
    count = 1
    for record in reversed(records[:-1]):
        if record["verification"].get("status") == "verified":
            break
        prior = signature(record)
        if (latest[0] and prior[0] == latest[0]) or prior[1:] == latest[1:]:
            count += 1
        else:
            break
    return count
