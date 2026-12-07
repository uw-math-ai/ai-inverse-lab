"""Offline validation using previously recorded live model outputs verbatim."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from workflow.runtime import RunConfig, run_workflow


class Replay:
    def __init__(self, rows):
        self.rows = iter(rows)

    def invoke(self, stage, schema, messages):
        row = next(self.rows)
        if row["role"] != stage:
            raise ValueError(f"Replay diverged: expected {row['role']}, requested {stage}")
        return {"parsed": deepcopy(row["output"]), "parsing_error": None,
                "usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
                "raw": {"content": "Recorded response replay; no API request", "response_metadata": {}, "additional_kwargs": {}}}


paths = [
    ROOT / "workflow/runs/20261130T012926-single-8afdf88cea/summary.json",
    ROOT / "workflow/runs/comparison-72da944b82dc/20261130T012241-single-6eeb8bd59e/summary.json",
]
results = []
for path in paths:
    source = json.loads(path.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(prefix="mathai-offline-replay-") as directory:
        _, result = run_workflow(RunConfig(mode="single", backend="openai", pipeline="guided",
            rounds=1 if len(source["records"]) == 1 else 2, model=source["model"],
            benchmark_id=source["benchmark_id"], stop_on_verified=True), Path(directory), Replay(source["agent_evaluations"]))
        results.append({"source_summary": str(path.relative_to(ROOT)).replace("\\", "/"),
                        "benchmark": source["benchmark_id"], "execution_kind": "offline_replay",
                        "new_api_calls": 0, "replayed_calls": result["model_calls"],
                        "original_verified": source["has_verified_proof"], "replay_verified": result["has_verified_proof"],
                        "status": result["status"], "error": result["error"],
                        "checks": [{"iteration": r["iteration"], "formalization": r["formalization"],
                                    "verification": r["verification"]} for r in result["records"]]})
out = ROOT / "workflow/runs/guided-validation-20261129"
out.mkdir(exist_ok=True)
(out / "replay.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(json.dumps([{k: v for k, v in r.items() if k != "checks"} for r in results], indent=2))
