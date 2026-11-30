"""Write result.json, report.md and the Lean sources that were checked."""
import json

LAYERS = {"proof": {1: "Structure", 2: "Statement and proof", 3: "Independent kernel audit"},
          "workflow": {1: "Structure", 2: "Contracts on every path", 3: "Recorded run"}}
MEANING = {
    "verified": "Every check passed.",
    "verified_needs_review": "Every Lean check passed, but a human must read the listed items.",
    "rejected": "At least one check failed.",
    "partial": "Nothing was rejected, but some Lean could not be checked.",
    "no_proofs_found": "There was no Lean to check, so **nothing was verified**.",
    "inconclusive": "Lean ran out of time; nothing is concluded.",
    "unavailable": "Lean could not be run, so **nothing was verified**.",
    "invalid_input": "The input is malformed, so **nothing was verified**.",
    "self_check_failed": "The verifier failed its own tests, so **nothing was verified**.",
}


def cell(text):
    return str(text).replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ").replace("<", "&lt;")[:600]


def write(output, result):
    (output / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    for name, text in result.get("lean_sources", {}).items():
        (output / name).parent.mkdir(exist_ok=True)
        (output / name).write_text(text, encoding="utf-8")
    lines = ["# Lean verification report", "", f"**Verdict: {result['verdict']}.** {MEANING[result['verdict']]}", "",
             cell(result["summary"]), ""]
    if result.get("lean"):
        lines += [f"- Lean: {cell(result['lean']['version'])} (from {cell(result['lean']['source'])})"]
    if result["checks"]:
        lines += [f"- Axioms used: {', '.join(result.get('axioms') or []) or 'none'}"]
    if result.get("canaries"):
        good = sum(c["ok"] for c in result["canaries"])
        lines += [f"- Quality checks: {good} of {len(result['canaries'])} canaries gave the expected answer"]
    for layer, title in LAYERS.get(result["mode"], {}).items():
        rows = [c for c in result["checks"] if c["layer"] == layer]
        if not rows:
            continue
        passed = sum(c["status"] == "passed" for c in rows)
        lines += ["", f"## Layer {layer}: {title}", "", f"{passed} of {len(rows)} checks passed."]
        rest = [c for c in rows if c["status"] != "passed"]
        if rest:
            lines += ["", "| Check | Where | Status | Checked by | Detail |", "|---|---|---|---|---|"]
            for c in rest[:100]:
                where = c.get("node") or c.get("goal") or ""
                where = f"step {c['step']}: {where}" if "step" in c else where
                lines.append(f"| {c['name']} | {cell(where)} | {c['status']} | {c['engine']} | {cell(c['detail'])} |")
    trace = result.get("trajectory")
    if trace and trace["first_failure"]:
        f = trace["first_failure"]
        lines += ["", "## First failure in the run", "", f"Step {f['step']}, `{cell(f['node'])}`: {cell(f['detail'])}."]
    if trace and trace["unobservable_facts"]:
        lines += ["", f"{trace['unobservable_facts']} fact(s) about conversation history could not be observed in the run."]
    if result.get("pieces"):
        lines += ["", "## Lean found", "", "| # | Where | Status | Names | Detail |", "|---|---|---|---|---|"]
        for p in result["pieces"][:300]:
            lines.append(f"| {p['id']} | {cell(p['where'])} | {p['status']} | {cell(', '.join(p['names']))} | {cell(p['detail'])} |")
        shown = [(p, t) for p in result["pieces"] if p["status"] == "verified" and not p.get("repeat") for t in p["theorems"]]
        if shown:
            lines += ["", "## What Lean proved", "", "Printed from the kernel, not copied from the agent's text. The files are in `checked/`.", ""]
            for p, t in shown[:200]:
                lines += [f"**{p['id']}. {cell(t['name'])}** (axioms: {', '.join(t['axioms']) or 'none'})", "",
                          "```lean", t["statement"].replace("```", "'''")[:3000], "```", ""]
    if result.get("skipped_files"):
        lines += ["", "## Files not read", "", *[f"- {cell(f)}" for f in result["skipped_files"][:50]]]
    if result.get("claims"):
        lines += ["", "## Claims for a human to review", "", "Lean assumes these; it cannot check them.", ""]
        lines += [f"- `{cell(c['node'])}`: {cell(c['claim'])}" for c in result["claims"]]
    if result.get("warnings"):
        lines += ["", "## Warnings", "", *[f"- {cell(w)}" for w in result["warnings"]]]
    if result["mode"] == "workflow" and result["checks"]:
        lines += ["", "## What this does and does not show", "",
                  "Lean checked the declared contracts. It did not check that the contracts match the written "
                  "instructions, nor that a model will meet them on a future run."]
    if result["mode"] == "scan":
        lines += ["", "## What this does and does not show", "",
                  "Only Lean written out in these texts was checked. Mathematics in words was not, and neither was "
                  "reasoning that was never saved. A verified theorem may be weaker than the claim around it."]
    if result["mode"] == "proof" and result["checks"]:
        lines += ["", "## What this does and does not show", "",
                  "Lean checked the formal statement below. Whether it says what the mathematics intends needs a human.",
                  "", "```lean", result["statement"].replace("```", "'''"), "```"]
    (output / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
