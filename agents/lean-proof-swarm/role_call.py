"""One role call (formalizer, judge, planner, prover or critic), run as a subagent by run.py.

The parent stages /run/parent-files/request.json:
    {"role", "llm": "platform" | "mock", "system", "prompt", "timeout", "brief", "mock"}
and this script writes /output/response.json:
    {"role", "text", "model", "provider", "plan_tier", "seconds", "cost_usd", "tokens", "error"}

Prompts and replies are never printed. Exit 0 when a reply was written, 1 when the call failed.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
for _stream in (sys.stdout, sys.stderr):          # Lean text (ℕ, ∀, ...) must never crash logging
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "shared"))     # platform_usage, platform_swarm
sys.path.insert(0, str(HERE))

from lps.llm import LLMError, MockLLM, make_platform_llm  # noqa: E402


def _atomic(path: Path, data: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, default=str), encoding="utf-8")
    os.replace(tmp, path)


def main() -> int:
    out = Path(os.environ.get("AGENT_OUTPUT_DIR") or "/output")
    out.mkdir(parents=True, exist_ok=True)
    files = Path(os.environ.get("AGENT_PARENT_FILES_DIR") or "/run/parent-files")
    record = {"role": None, "text": None, "error": None, "plan_tier": os.environ.get("AGENT_PLAN_TIER")}
    try:
        req = json.loads((files / "request.json").read_text(encoding="utf-8"))
        record["role"] = req.get("role")
        print(f"role call: {req.get('role')} | llm {req.get('llm')} | tier {record['plan_tier'] or '-'}", flush=True)
        t0 = time.time()
        if req.get("llm") == "mock":
            llm = MockLLM(req.get("role", ""), req.get("brief") or {}, req.get("mock"))
        else:
            work = Path("/work") if os.path.isdir("/work") and os.access("/work", os.W_OK) else None
            llm = make_platform_llm(work / "llm" if work else None)
        resp = llm.complete(req["system"], req["prompt"], float(req.get("timeout") or 900))
        record.update(text=resp.text, model=resp.model, provider=resp.provider, seconds=round(time.time() - t0, 2),
                      cost_usd=resp.cost_usd, tokens=resp.tokens(), input_tokens=resp.input_tokens,
                      output_tokens=resp.output_tokens)
    except (LLMError, OSError, ValueError, KeyError) as exc:
        record["error"] = f"{type(exc).__name__}: {str(exc)[:300]}"
    _atomic(out / "response.json", record)
    print("role call " + (f"failed: {record['error']}" if record["error"] else "done"), flush=True)
    return 1 if record["error"] else 0


if __name__ == "__main__":
    sys.exit(main())
