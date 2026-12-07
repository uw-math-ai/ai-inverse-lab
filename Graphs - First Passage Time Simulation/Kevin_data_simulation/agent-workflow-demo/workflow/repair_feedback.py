"""Evidence-based repair briefs. No model reflection is treated as verification."""
import json
import re

from .formalization import classify_failure
from .records import digest


REPAIR_INSTRUCTION = """Read repair_brief before proposing a proof. In repair_intent, name the
diagnostic you are addressing, explain its cause, state a concrete change and predict
what the checker should establish. These are hypotheses, not evidence of success.
For local_repair, change the failed step or substitution and retain useful context.
For change_strategy, derive a fresh argument from the frozen goal; do not copy the
failed plan. Use the failed-substitution memory to avoid repeating it. Inspect the
supporting theorem's hypotheses after substitution before selecting proof references.
Do not mistake a formalizer failure for your own previous output. A different wording,
fewer errors, or a new plan is not a verified mathematical improvement."""


def diagnostics(result):
    """Extract Lean errors without retaining huge sources, logs or info messages."""
    errors = []
    for line in (result.get("compiler") or {}).get("output", "").splitlines():
        try:
            entry = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(entry, dict) and entry.get("severity") == "error":
            errors.append({"message": str(entry.get("data", ""))[:2400],
                           "line": (entry.get("pos") or {}).get("line")})
    if not errors:
        errors = [{"message": str(gap)[:2400], "line": None} for gap in result.get("gaps", [])]
    return errors[:3]


def failure_key(result):
    items = diagnostics(result)
    # Ignore source positions; preserve actual type/identifier distinctions.
    return digest({"status": result.get("status"),
                   "first_error": re.sub(r"\s+", " ", items[0]["message"]) if items else ""})


def plan_key(output):
    def clean(value):
        if isinstance(value, str):
            return re.sub(r"\s+", " ", value.strip())
        if isinstance(value, list):
            return [clean(x) for x in value]
        if isinstance(value, dict):
            return {k: clean(v) for k, v in value.items()}
        return value
    return digest(clean({"steps": output.get("steps", []), "applications": output.get("applications", [])}))


def author_output(record):
    if record.get("author_output"):
        return record["author_output"]
    return next((r.get("raw_output", {}) for r in record.get("agent_evaluations", []) if r["role"] == "CA"), {})


def brief(records, identifier):
    history = [r for r in records if r.get("candidate_id") == identifier]
    if not history:
        return {"route": "initial_attempt", "instruction": "Derive a plan from the frozen statement.", "failed_substitutions": []}
    last = history[-1]
    failures = []
    for role, field in (("CA", "author_verification"), ("FA/final", "verification")):
        result = last[field]
        failures.append({"role": role, **classify_failure(result), "diagnostics": diagnostics(result),
                         "application_scope": result.get("application_scope"),
                         "application_obligations": result.get("application_obligations", [])})
    consecutive = 0
    latest_key = failure_key(last["verification"])
    for record in reversed(history):
        if record["verification"].get("status") == "verified" or failure_key(record["verification"]) != latest_key:
            break
        consecutive += 1
    current_plan = plan_key(author_output(last))
    repeated_plan = sum(plan_key(author_output(r)) == current_plan for r in history[-4:]) >= 2
    # Also escape changing-error cycles: at most three local attempts since reset.
    since_reset = 0
    for record in reversed(history):
        since_reset += 1
        if record.get("repair_brief", {}).get("route") == "change_strategy":
            break
    route = "change_strategy" if consecutive >= 2 or repeated_plan or since_reset >= 3 else "local_repair"
    memory, seen = [], set()
    for record in reversed(history[-8:]):
        for output, result in ((author_output(record), record["author_verification"]),
                               (record.get("formalization") or {}, record["verification"])):
            if result.get("status") == "verified":
                continue
            for application in output.get("applications", []):
                substitution = application.get("scalar_arguments", [])
                key = digest(substitution)
                if key not in seen:
                    seen.add(key)
                    memory.append({"scalar_arguments": substitution, "diagnostics": diagnostics(result),
                                   "note": "This application failed in its context; the substitution itself is not proved impossible."})
    return {"route": route, "previous_iteration": last["iteration"], "failures": failures,
            "first_actionable_error": next((d for f in failures for d in f["diagnostics"]), None),
            "same_final_diagnostic_count": consecutive, "repeated_author_plan": repeated_plan,
            "failed_substitutions": memory[:6],
            "instruction": "Explain cause, concrete change, and expected checker result. Only Lean establishes correctness."}


def assess(output, result, previous=None):
    """Record observable changes separately from unverified self-assessment."""
    old = author_output(previous) if previous else None
    old_result = previous["author_verification"] if previous else None
    intent = output.get("repair_intent") or {}
    return {"plan_changed": plan_key(output) != plan_key(old) if old is not None else None,
            "diagnostic_changed": failure_key(result) != failure_key(old_result) if old_result else None,
            "repair_intent_complete": all(intent.get(k, "").strip() for k in ("diagnostic", "cause", "change", "expected_check")),
            "author_verified": result.get("status") == "verified",
            "note": "Plan or diagnostic changes are search activity, not proof of mathematical progress."}
