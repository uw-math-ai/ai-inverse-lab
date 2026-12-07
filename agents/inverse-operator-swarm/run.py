"""Inverse Operator Swarm (V4): entry point. See README.md."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "shared")]

import platform_swarm as swarm  # noqa: E402
import platform_usage as usage  # noqa: E402

PRESETS = {
    "pilot": {"hours": 23.5, "gate_hours": 12.0, "rungs": [300, 1200, 2400], "steer_every": 12, "finalists": 3,
              "sizes": {"screen": 96, "val": 200, "test": 320, "stress": 40, "ceiling": 96}},
    "smoke": {"hours": 1.0, "gate_hours": 1.0, "rungs": [45, 60, 60], "steer_every": 4, "finalists": 2,
              "sizes": {"screen": 16, "val": 16, "test": 24, "stress": 8, "ceiling": 8}},
}
COMMON = {"labs": list("ABCDEFGH"), "gate": True, "adversary": True, "seed": 0, "max_usd": 1000.0, "max_jobs": 380,
          "cpu_slots": 3, "llm_parallel": 2, "models": {}, "lead_connection": None, "resume_dataset": None, "llm": None}


def log(text):
    print(text, flush=True)


def config(inputs) -> dict:
    cfg = {**COMMON, **PRESETS[inputs.get("preset", "smoke")], **{k: v for k, v in inputs.items() if k != "preset"}}
    cfg["labs"] = sorted(set(cfg["labs"]))
    cfg["llm"] = cfg["llm"] or "none"
    cfg["gate_hours"] = min(cfg["gate_hours"], cfg["hours"])
    return cfg


def main(mock=None) -> int:
    from ios import labs as L, report
    from ios.jobs import Jobs
    from ios.llm import LLM, Ledger, LLMError
    from ios.pilot import Pilot

    cfg = config(json.loads(Path(os.environ["AGENT_INPUT_PATH"]).read_text(encoding="utf-8")))
    out = Path(os.environ["AGENT_OUTPUT_DIR"])
    state = None
    if cfg["resume_dataset"]:
        state = json.loads((Path(os.environ["AGENT_DATASETS_DIR"]) / cfg["resume_dataset"] / "state.json").read_text(encoding="utf-8"))
        log(f"resuming: {len(state['candidates'])} methods, ${state['spent_usd']:.2f} already spent")
    if cfg["llm"] == "platform" and not os.environ.get("AGENT_PROVIDER") and not mock:
        log("llm is 'platform' but this run has no model connection. Pick one at launch, or set llm to 'none'.")
        return 2
    sw = swarm if swarm.available() else None
    jobs = Jobs(sw, cfg["cpu_slots"], cfg["max_jobs"], log)
    if not jobs.can_torch:
        log("WARNING: no GPU server was approved, so methods that need PyTorch will fail. Tick americano under Subagents.")
    llm = None
    if cfg["llm"] == "platform" or mock:
        ledger = Ledger(cfg["max_usd"], (state or {}).get("spent_usd", 0.0))
        llm = LLM(ledger, cfg["models"], cfg["llm_parallel"], cfg["lead_connection"], sw, mock)
        log(f"model calls on, hard cap ${ledger.max_usd:.0f} (${ledger.spent:.2f} already spent)")
    pilot = Pilot(cfg, llm, jobs, out, state=state, handoff=usage.handoff_requested, log=log)
    pilot.save()
    pilot.run()
    if pilot.stop_reason == "handoff":
        pilot.save()
        usage.write_handoff("The plan behind this run is nearly used up. All results so far are in state.json.",
                            next_steps=["Save these outputs as a shared dataset", "Start a new run with resume_dataset set to that dataset's name"])
        report.write(out, report.summarise(pilot, []))
        return 0
    result = report.summarise(pilot, pilot.finals())
    critic = None
    if llm:
        try:
            critic = llm.call("critic", L.critic_prompt(result))
            result = {**result, "spend": report.summarise(pilot, [])["spend"]}
        except LLMError as exc:
            log(f"final critic skipped: {exc}")
    report.write(out, result, critic)
    log(json.dumps({"progress": 1.0}))
    log(result["verdict"])
    return 0 if any(c.get("screen") for c in pilot.items) else 1


if __name__ == "__main__":
    sys.exit(main())
