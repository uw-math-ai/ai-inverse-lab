"""One role call (formalizer, judge, planner, prover, critic, ...), run as a subagent by run.py.

The parent stages /run/parent-files/request.json:
    {"role", "llm": "platform" | "mock", "system", "prompt", "timeout", "brief", "mock", "model", "lean"}
and this script writes /output/response.json:
    {"role", "text", "model", "requested_model", "provider", "plan_tier", "seconds", "cost_usd", "tokens",
     "error", "error_kind", "lean"}

``model`` (optional) is the model the parent's routing chose for this call; it takes precedence over the
connection's AGENT_MODEL. ``lean`` (optional, formalizers and provers) describes the Lean + Mathlib install in
the server's shared cache: when it is usable here, the call runs a compile-and-repair loop (lps/repair.py) and
returns the best reply with its compile status. Without it the call is one model call, as before.

An error that should move the call to the next model route starts with usage_limit:, rate_limit: or
model_unavailable: (see lps/routing.py). Prompts and replies are never printed. Exit 0 when a reply was
written, 1 when the call failed.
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
from lps.routing import USAGE, classify  # noqa: E402

LEAN_ROLES = ("formalizer", "prover", "prover_strong")


def _atomic(path: Path, data: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, default=str), encoding="utf-8")
    os.replace(tmp, path)


def _scratch() -> Path | None:
    work = Path(os.environ.get("LPS_SCRATCH") or "/work")
    return work if work.is_dir() and os.access(work, os.W_OK) else None


def _handoff_requested() -> bool:
    try:
        import platform_usage
        return bool(platform_usage.handoff_requested())
    except Exception:                 # noqa: BLE001 - outside the platform there is no handoff
        return False


def run_call(req: dict, log=print) -> dict:
    """The call itself (also used by tests): returns the response record."""
    record = {"role": req.get("role"), "text": None, "error": None, "error_kind": None,
              "plan_tier": os.environ.get("AGENT_PLAN_TIER"), "requested_model": req.get("model") or None,
              "lean": {"used": False}}
    t0 = time.time()
    try:
        if req.get("llm") == "mock":
            llm = MockLLM(req.get("role", ""), req.get("brief") or {}, req.get("mock"), model=req.get("model"))
        else:
            if _handoff_requested():
                raise LLMError("the plan reached its usage handoff threshold before this call", USAGE)
            work = _scratch()
            llm = make_platform_llm(work / "llm" if work else None, model=req.get("model"))
        checker, why = None, "not a Lean role"
        if req.get("role") in LEAN_ROLES and req.get("lean"):
            from lps.repair import ChildLean
            work = _scratch() or Path(os.environ.get("TMPDIR") or ".")
            checker, why = ChildLean.from_request(req["lean"], work / "lean-child", req["lean"].get("context") or "")
            if checker is None:
                log(f"Lean not used in this subagent: {why}")
        if checker is not None:
            from lps.repair import repair_loop
            rounds = int(req["lean"].get("rounds") or 4)
            deadline = t0 + float(req["lean"].get("budget_seconds") or 1e9)
            base = {**req, "role": "prover"} if req.get("role") == "prover_strong" else req
            out = repair_loop(llm, base, checker, rounds, deadline, log=log)
            resp, u = out["response"], out["usage"]
            record.update(text=out["text"], model=getattr(resp, "model", None), provider=getattr(resp, "provider", None),
                          cost_usd=round(u["cost_usd"], 6), tokens=u["tokens"], input_tokens=u["input_tokens"],
                          output_tokens=u["output_tokens"], lean=out["lean"])
        else:
            resp = llm.complete(req["system"], req["prompt"], float(req.get("timeout") or 900))
            record.update(text=resp.text, model=resp.model, provider=resp.provider, cost_usd=resp.cost_usd,
                          tokens=resp.tokens(), input_tokens=resp.input_tokens, output_tokens=resp.output_tokens,
                          lean={"used": False, "reason": why if req.get("role") in LEAN_ROLES else None})
    except (LLMError, OSError, ValueError, KeyError) as exc:
        kind = getattr(exc, "kind", None) or classify(str(exc))
        msg = str(exc)[:300]
        record["error"] = msg if kind and msg.startswith(kind) else f"{type(exc).__name__}: {msg}"
        record["error_kind"] = kind
    record["seconds"] = round(time.time() - t0, 2)
    return record


def main() -> int:
    out = Path(os.environ.get("AGENT_OUTPUT_DIR") or "/output")
    out.mkdir(parents=True, exist_ok=True)
    files = Path(os.environ.get("AGENT_PARENT_FILES_DIR") or "/run/parent-files")
    try:
        req = json.loads((files / "request.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        record = {"role": None, "text": None, "error": f"{type(exc).__name__}: {str(exc)[:300]}", "error_kind": None}
    else:
        print(f"role call: {req.get('role')} | llm {req.get('llm')} | tier {os.environ.get('AGENT_PLAN_TIER') or '-'}"
              + (f" | model {req['model']}" if req.get("model") else ""), flush=True)
        record = run_call(req, log=lambda m: print(m, flush=True))
    _atomic(out / "response.json", record)
    print("role call " + (f"failed: {record['error']}" if record["error"] else "done"), flush=True)
    return 1 if record["error"] else 0


if __name__ == "__main__":
    sys.exit(main())
