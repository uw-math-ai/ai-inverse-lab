"""Paired live repair pilot: three historical failures, two feedback conditions, <=30 loops."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import shutil
from uuid import uuid4

from .discovery import DiscoverySession, create_session
from .records import write_json, utc_now
from .repair_feedback import REPAIR_INSTRUCTION


class ComparisonSession(DiscoverySession):
    def repair_context(self, history, identifier):
        if self.state.get("feedback_condition") == "raw_feedback":
            return {"route": "raw_feedback", "instruction": "Original failed proposal and compiler feedback; repair controller disabled."}
        return super().repair_context(history, identifier)

    def call(self, role, schema, instruction, payload):
        if self.state.get("feedback_condition") == "raw_feedback" and role in ("CA", "FA"):
            payload = deepcopy(payload)
            payload.pop("repair_brief", None)
            history = self.state.get("feedback_seed", []) + self.state["records"]
            previous = history[-1] if history else None
            payload["previous_attempt"] = ({"proposal": previous["proposal"], "verification": previous["verification"],
                                             "formalization": previous.get("formalization")} if previous else None)
            instruction = instruction.replace(REPAIR_INSTRUCTION, "Use the previous compiler feedback to repair the proof. Fill repair_intent with the error, cause, change and expected check.")
        return super().call(role, schema, instruction, payload)

    def check_output(self, candidate, output, argument, role, require_reuse):
        if self.state.get("feedback_condition") == "raw_feedback":
            return self.check_plan(candidate, argument, output["steps"], require_reuse, output.get("applications"))
        return super().check_output(candidate, output, argument, role, require_reuse)


def prepare(source, destination, model, reasoning_effort=""):
    old = json.loads((source / "discovery-state.json").read_text(encoding="utf-8"))
    destination.mkdir(parents=True, exist_ok=False)
    experiment = {"created_at": utc_now(), "model": model, "reasoning_effort": reasoning_effort,
                  "source": str(source.resolve()), "max_total_loops": 30, "runs": [],
                  "design": "Three failure contexts for the same frozen three-map theorem, paired feedback conditions. Same model, typed schemas, frozen target, supporting lemma, max five loops and ten requests per arm. Alternating order. No target proof supplied. Not a cross-problem success-rate estimate."}
    for pair, seed_iteration in enumerate((2, 13, 30), 1):
        seed = deepcopy(next(r for r in old["records"] if r["iteration"] == seed_iteration))
        seed.update(iteration=0, source_iteration=seed_iteration, source_run=old["id"])
        conditions = ("raw_feedback", "repair_controller") if pair % 2 else ("repair_controller", "raw_feedback")
        for condition in conditions:
            directory = create_session(destination, model, model, 5, 10, "Repair the historically unresolved generated theorem with checked reuse.")
            with ComparisonSession(directory) as session:
                candidates = [deepcopy(c) for c in old["candidates"] if c["id"] in ("c007", "c011")]
                for candidate in candidates:
                    shutil.copyfile(source / "statements" / (candidate["id"] + ".json"), directory / "statements" / (candidate["id"] + ".json"))
                    if candidate["id"] == "c011":
                        candidate.update(status="frozen", verified=False, reuse_verified=False)
                        candidate.pop("verified_proof", None)
                session.state.update(candidates=candidates, feedback_seed=[seed], feedback_condition=condition,
                    reasoning_effort=reasoning_effort, max_output_tokens=16384 if model.startswith("gpt-5") else 8192,
                    experiment_notes=[experiment["design"], f"Condition: {condition}; source failure loop {seed_iteration}. Iteration 0 is supplied historical context, not a new proof attempt.",
                                      "The root theorem was imported from the earlier run and is freshly checked when used. Only verification of c011 in the new records counts as an experiment success."])
                session.event("experiment_initialized", condition=condition, source_run=old["id"], source_iteration=seed_iteration)
                session.save()
                manifest_path = directory / "manifest.json"
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                manifest.update(feedback_condition=condition, source_iteration=seed_iteration, experiment=destination.name,
                                reasoning_effort=reasoning_effort, max_output_tokens=session.state["max_output_tokens"])
                write_json(manifest_path, manifest)
            experiment["runs"].append({"pair": pair, "seed_iteration": seed_iteration, "condition": condition, "directory": directory.name})
    write_json(destination / "experiment.json", experiment)
    return experiment


def report(destination, experiment):
    rows = []
    for entry in experiment["runs"]:
        state = json.loads((destination / entry["directory"] / "discovery-state.json").read_text(encoding="utf-8"))
        records = state["records"]
        rows.append({**entry, "status": state["status"], "loops": state["loops_started"], "calls": state["model_calls"],
                     "target_verified": any(r["verification"].get("status") == "verified" for r in records),
                     "reuse_verified": any(r.get("reuse_confirmed") for r in records),
                     "author_reuse_verified": any(r["author_verification"].get("status") == "verified" and r["author_verification"].get("reused_lemma_in_printed_term") for r in records),
                     "first_success_loop": next((r["iteration"] for r in records if r.get("reuse_confirmed")), None),
                     "usage": state["usage"]})
    assert sum(r["loops"] for r in rows) <= 30
    write_json(destination / "results.json", {"experiment": experiment, "results": rows})
    lines = ["# Live repair comparison", "", f"Model: **{experiment['model']}** for both CA and formalizer.", "", experiment["design"], "",
             "The raw-feedback control retains the typed application schema and repair-intent fields. The treatment adds compact role-specific feedback, failed-substitution memory, strategy resets, bounded obligation probes and failed-plan caching. This tests that package, not each component separately.", "",
             "| Source failure | Condition | Status | Loops | Requests | Theorem verified | Checked reuse | CA checked reuse | First reuse success | Details |",
             "| ---: | --- | --- | ---: | ---: | --- | --- | --- | --- | --- |"]
    for r in rows:
        lines.append(f"| {r['seed_iteration']} | {r['condition']} | {r['status']} | {r['loops']} | {r['calls']} | {r['target_verified']} | {r['reuse_verified']} | {r['author_reuse_verified']} | {r['first_success_loop']} | [Run report]({r['directory']}/report.md) |")
    lines += ["", f"Total proof loops: **{sum(r['loops'] for r in rows)}/30**. Model requests: **{sum(r['calls'] for r in rows)}/60**, excluding model access checks.", "", "## Interpretation", ""]
    for condition in ("raw_feedback", "repair_controller"):
        subset = [r for r in rows if r["condition"] == condition]
        lines.append(f"- {condition}: {sum(r['target_verified'] for r in subset)}/{len(subset)} arms verified the theorem; {sum(r['reuse_verified'] for r in subset)}/{len(subset)} achieved checked reuse; {sum(r['author_reuse_verified'] for r in subset)} had a successful author reuse certificate (possibly bounded tactic completion).")
    if experiment.get("access_note"):
        lines += ["", "## Model access", "", experiment["access_note"]]
    if experiment.get("findings"):
        lines += ["", "## Findings and next step", ""] + ["- " + note for note in experiment["findings"]]
    lines += ["", "These are three repeated contexts for one elementary theorem, selected from development failures. They are not independent new theorems or a statistically reliable general success-rate estimate. Both arms use the same stronger model, so any paired difference is not due to upgrading only one arm. Comparison with the earlier mini-model run remains confounded by interface and protocol changes.", "",
              "A proof may succeed on the first new attempt using the supplied historical feedback. That demonstrates recovery from that supplied failure, not learning across multiple new iterations. Compiled reuse does not establish that the lemma was necessary. Failed experiments and provider errors remain in the denominator.", "",
              "## Evidence", "", "- [Protocol](experiment.json)", "- [Machine-readable results](results.json)"]
    (destination / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--model", default="gpt-5")
    parser.add_argument("--reasoning-effort", default="")
    args = parser.parse_args()
    destination = args.source.parent / ("repair-comparison-" + uuid4().hex[:12])
    experiment = prepare(args.source, destination, args.model, args.reasoning_effort)
    print("Experiment: " + str(destination.resolve()), flush=True)
    for entry in experiment["runs"]:
        print(f"Pair {entry['pair']}: {entry['condition']}", flush=True)
        try:
            with ComparisonSession(destination / entry["directory"]) as session:
                session.prove("c011", attempts=5)
        except Exception as exc:
            print("Arm stopped: " + type(exc).__name__, flush=True)
        report(destination, experiment)
    print(json.dumps(report(destination, experiment), indent=2), flush=True)


if __name__ == "__main__":
    main()
