"""One orchestrator or critic model call at plan tier astra (an astra subagent started by astra_swarm.py).

The parent stages /run/parent-files/request.json ({system, prompt, timeout, role}). This script calls the
subagent's own connection (the astra plan the router picked) exactly as the parent's platform backend does
(mlharness.llm.PlatformLLM, agents/instructions.md section 5), reports usage to that plan through
agents/shared/platform_usage.py and writes /output/response.json:

    {"text", "model", "provider", "plan_tier", "seconds", "cost_usd", "input_tokens", "output_tokens",
     "cache_creation_tokens", "cache_read_tokens", "thinking_tokens", "model_usage", "error"}

The prompt and reply are never printed. Exit 0 when a reply was written, 1 when the call failed (the
response file then carries "error" and the parent retries on its sol connection).
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "shared"))        # platform_usage
sys.path.insert(0, str(HERE))                          # mlharness


def _atomic(path: Path, data: dict):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, default=str), encoding="utf-8")
    os.replace(tmp, path)


def main() -> int:
    out = Path(os.environ.get("AGENT_OUTPUT_DIR") or "/output")
    out.mkdir(parents=True, exist_ok=True)
    files = Path(os.environ.get("AGENT_PARENT_FILES_DIR") or "/run/parent-files")
    tier = (os.environ.get("AGENT_PLAN_TIER") or "").strip().lower() or None
    provider = os.environ.get("AGENT_PROVIDER")
    record = {"provider": provider, "plan_tier": tier, "text": None, "error": None}
    try:
        request = json.loads((files / "request.json").read_text(encoding="utf-8"))
        print(f"astra call for {request.get('role')} | provider {provider or '-'} | plan tier {tier or '-'}", flush=True)
        if not provider:
            raise RuntimeError("this subagent has no model connection")
        if request.get("effort") in ("low", "medium", "high", "xhigh"):
            os.environ["MLH_OPENAI_EFFORT"] = request["effort"]     # OpenAI API reasoning effort
        from mlharness.llm import make_platform_llm
        work = Path("/work") if os.path.isdir("/work") and os.access("/work", os.W_OK) else Path(tempfile.mkdtemp())
        llm = make_platform_llm(timeout=float(request.get("timeout") or 900), workdir=work / "llm")
        llm.plan_tier = tier or "astra"
        t0 = time.time()
        resp = llm.complete(request["system"], request["prompt"])
        record.update(text=resp.text, model=resp.model, seconds=round(time.time() - t0, 3), cost_usd=resp.cost_usd,
                      input_tokens=resp.input_tokens, output_tokens=resp.output_tokens,
                      cache_creation_tokens=resp.cache_creation_tokens, cache_read_tokens=resp.cache_read_tokens,
                      thinking_tokens=resp.thinking_tokens, model_usage=resp.model_usage)
    except Exception as exc:                            # never echo request text or raw provider bodies
        record["error"] = f"{type(exc).__name__}: {str(exc)[:300]}"
    _atomic(out / "response.json", record)
    print(f"astra call {'failed: ' + record['error'] if record['error'] else 'done'}", flush=True)
    return 1 if record["error"] else 0


if __name__ == "__main__":
    sys.exit(main())
