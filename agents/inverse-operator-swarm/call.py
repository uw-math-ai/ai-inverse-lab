"""One orchestrator or critic call on another approved account (started by ios/llm.py as a subagent)."""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "shared")]
from ios.llm import LLMError, raw_call  # noqa: E402

request = json.loads((Path(os.environ["AGENT_PARENT_FILES_DIR"]) / "request.json").read_text(encoding="utf-8"))
try:
    reply = raw_call(request["prompt"], request["model"], request["timeout"], tempfile.mkdtemp())
except LLMError as exc:
    reply = {"error": str(exc)}
(Path(os.environ["AGENT_OUTPUT_DIR"]) / "response.json").write_text(json.dumps(reply), encoding="utf-8")
print("lead call", "failed" if reply.get("error") else "done", flush=True)
sys.exit(1 if reply.get("error") else 0)
