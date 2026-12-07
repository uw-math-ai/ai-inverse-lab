"""Aggregate only the implementation-validation runs, keeping replays separate."""
from collections import Counter, defaultdict
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ids = {
    "20261130T011525-single-9df2220f7f", "20261130T011553-multi-15ffe2ce69",
    "20261130T011917-single-de1a7ea8be", "20261130T011946-multi-9a760974c4",
    "20261130T012241-single-6eeb8bd59e", "20261130T012303-multi-bedcbf0ec9",
    "20261130T012459-single-1625846ecd", "20261130T012521-multi-5fc61a531c",
    "20261130T012759-single-968704c727", "20261130T012926-single-8afdf88cea",
    "20261130T015033-single-e10d98a8bb",
}
rows, statuses = [], Counter()
tokens = defaultdict(lambda: {"input": 0, "output": 0, "missing": 0})
for path in sorted((ROOT / "workflow/runs").rglob("summary.json")):
    if path.parent.name not in ids:
        continue
    r = json.loads(path.read_text(encoding="utf-8"))
    counts = Counter(x["verification"]["status"] for x in r["records"])
    statuses.update(counts)
    rows.append({"run_id": r["run_id"], "path": str(path.relative_to(ROOT)).replace("\\", "/"),
                 "benchmark": r["benchmark_id"], "mode": r["mode"], "role_models": r["role_models"],
                 "status": r["status"], "calls": r["model_calls"], "iterations": len(r["records"]),
                 "verified": r["has_verified_proof"], "statuses": dict(counts),
                 "reached_lean": sum(bool(x["verification"].get("compiler")) for x in r["records"]),
                 "usage": r["usage"]})
    for action in r["agent_evaluations"]:
        t = tokens[action["model"]]
        usage = action.get("usage", {})
        t["input"] += usage.get("input_tokens", 0)
        t["output"] += usage.get("output_tokens", 0)
        t["missing"] += "input_tokens" not in usage
cal = json.loads((ROOT / "workflow/runs/calibration-de60ecbc8ac4/calibration.json").read_text())
for row in cal["rows"]:
    t = tokens[row["model"]]
    t["input"] += (row.get("usage") or {}).get("input_tokens", 0)
    t["output"] += (row.get("usage") or {}).get("output_tokens", 0)
result = {"live_proof_runs": rows, "completed_proof_iterations": sum(r["iterations"] for r in rows),
          "workflow_model_requests": sum(r["calls"] for r in rows), "calibration_requests": len(cal["rows"]),
          "statuses": dict(statuses), "tokens_by_model": dict(tokens), "calibration_metrics": cal["metrics"],
          "cost_note": "Recorded tokens exclude failed requests without usage metadata. Offline replays make no new model requests."}
(ROOT / "workflow/runs/guided-validation-20261129/metrics.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps({k: v for k, v in result.items() if k != "live_proof_runs"}, indent=2))
