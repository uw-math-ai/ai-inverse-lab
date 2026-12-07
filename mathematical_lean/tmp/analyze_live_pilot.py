"""Summarize the completed pilot without modifying its original records."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from workflow.benchmarks import load_benchmark
from workflow.verification import verify

directories = [
    ROOT / "workflow/runs/comparison-e3102d5c8b0b",
    ROOT / "workflow/runs/comparison-45066205ffa7",
]
rows = []
role_totals = defaultdict(lambda: {"calls": 0, "input_tokens": 0, "output_tokens": 0, "scores": Counter()})
all_statuses = Counter()
for directory in directories:
    for path in sorted(directory.glob("*/summary.json")):
        run = json.loads(path.read_text(encoding="utf-8"))
        records = run["records"]
        statuses = Counter(record["verification"]["status"] for record in records)
        all_statuses.update(statuses)
        certificates = [record["proposal"].get("certificate") for record in records]
        normalized = [re.sub(r"\s+", "", cert["proof"]) if cert else None for cert in certificates]
        repeated_normalized = sum(bool(item) and item in normalized[:i] for i, item in enumerate(normalized))
        row = {
            "run_id": run["run_id"], "benchmark": run["benchmark_id"], "mode": run["mode"],
            "summary_path": str(path.relative_to(ROOT)), "status": run["status"],
            "iterations": len(records), "model_calls": run["model_calls"],
            "verified": run["has_verified_proof"], "statuses": dict(statuses),
            "attempts_reaching_lean": run["trajectory"]["attempts_reaching_lean"],
            "usage": run["usage"], "elapsed_seconds": run["elapsed_seconds"],
            "uncached_cost_estimate_usd": (run["usage"]["input_tokens"] * 0.15 + run["usage"]["output_tokens"] * 0.60) / 1_000_000,
            "repeated_certificates_recorded": run["trajectory"]["repeated_certificates"],
            "repeated_certificates_ignoring_whitespace": repeated_normalized,
            "scores_by_iteration": [record["score"]["score"] for record in records],
            "compiler_diagnostics": [
                {"iteration": rec["iteration"], "output": rec["verification"]["compiler"]["output"]}
                for rec in records if rec["verification"].get("compiler")
            ],
        }
        for action in run["agent_evaluations"]:
            key = action["role"]
            total = role_totals[key]
            total["calls"] += 1
            for token_key in ("input_tokens", "output_tokens"):
                total[token_key] += action["usage"].get(token_key, 0)
            total["scores"][str(action["score"]["score"])] += 1
        rows.append(row)

packet = load_benchmark("bench-sum-counterexample")
# This is a separate analyst-written formalization of the model's original
# mathematical witnesses. It does not replace or rescore any model submission.
proof = "intro K inst\nexact ⟨1, 1, 0, 2, by constructor <;> grind⟩"
checked = verify({"claim": packet["statement"], "assumptions": packet["assumptions"],
                  "certificate": {"kind": "lean4", "target_id": packet["id"], "proof": proof}}, packet)
output_dir = ROOT / "workflow/runs/live-pilot-analysis-20261129"
output_dir.mkdir(exist_ok=True)
(output_dir / "witness-check.json").write_text(json.dumps(dict(checked), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
result = {
    "model": "gpt-4o-mini", "backend": "openai", "budget_policy": "equal model calls",
    "runs": rows, "role_totals": dict(role_totals), "status_counts": dict(all_statuses),
    "total_iterations": sum(r["iterations"] for r in rows),
    "total_model_calls": sum(r["model_calls"] for r in rows),
    "total_input_tokens": sum(r["usage"]["input_tokens"] for r in rows),
    "total_output_tokens": sum(r["usage"]["output_tokens"] for r in rows),
    "uncached_cost_estimate_usd": sum(r["uncached_cost_estimate_usd"] for r in rows),
    "analyst_witness_check": {"status": checked["status"], "path": str((output_dir / "witness-check.json").relative_to(ROOT)),
                              "attribution": "Analyst-written formalization, not a model-run success"},
}
(output_dir / "metrics.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(json.dumps(result, indent=2, ensure_ascii=False))
