"""Worker subagent for the ai-scientist-v3 orchestrator (plan tier sol).

The orchestrator spawns this agent with a job folder (``/run/parent-files``: job.json, task/,
base_program/ or evidence/) and reads the files it writes to ``/output``. It has no use on its own.
"""
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ai-scientist-v3"))
sys.path.insert(0, str(HERE.parent / "shared"))

from agsci.llm import Model  # noqa: E402
from agsci.worker_jobs import run_job  # noqa: E402


def main() -> int:
    files = os.environ.get("AGENT_PARENT_FILES_DIR")
    output = Path(os.environ.get("AGENT_OUTPUT_DIR", "/output"))
    if not files or not (Path(files) / "job.json").is_file():
        print("This is the worker subagent of 'AI Scientist v3'. Launch the ai-scientist-v3 agent instead; it "
              "starts workers like this one with a job folder.", flush=True)
        return 2
    job = json.loads((Path(files) / "job.json").read_text(encoding="utf-8"))
    work = Path("/work") if Path("/work").is_dir() else Path(os.environ.get("TMPDIR", "/tmp")) / "agsci_worker"
    model = Model(mock=bool(job.get("mock_llm")), workdir=work / "llm", ledger=output / "model_calls.jsonl")
    print(f"worker job {job.get('id')} ({job.get('mode')}) on {model.describe()}", flush=True)
    print(json.dumps({"progress": 0.05}), flush=True)
    summary = run_job(Path(files), output, model, work)
    print(json.dumps({"progress": 1.0}), flush=True)
    print(f"worker job {summary.get('id')} finished: {summary.get('status')}"
          + (f" ({summary.get('error')})" if summary.get("error") else ""), flush=True)
    return 0 if summary.get("status") in ("completed", "usage_limit", "agent_failed") else 1


if __name__ == "__main__":
    sys.exit(main())
