"""Research Agent Workplace entrypoint for the V3 study-centred ML research harness (mlharness, pipeline v3).

Protocol (agents/instructions.md, section 3): read AGENT_INPUT_PATH, write artifacts to AGENT_OUTPUT_DIR, log
with flush, emit {"progress": x} lines, exit nonzero on failure. Usage reporting and the handoff signal go
through agents/shared/platform_usage.py.

Tier policy: every agent role (orchestrator, researchers, critic, specialists and every <role>_escalated
variant) inherits the run's single connection at plan tier ``sol``. A connection on another tier is refused.

Network: "internet" (agents/instructions.md, section 5): model calls and TheoremSearch literature queries go
through the platform's egress proxy. GPU work (agents/ml-research-v3-gpu) runs on GPU subagents
(gpu_swarm.py), because the platform runs whole agents on CPU servers only.

Exit codes: 0 success (or a clean handoff), 1 research run failed, 2 invalid input/spec, 3 connection tier is
not sol.
"""
from __future__ import annotations

import copy
import json
import os
import shutil
import sys
import tempfile
import time
import traceback
from pathlib import Path

sys.dont_write_bytecode = True                         # the agent source tree is read-only on the platform
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "shared"))        # platform_usage
sys.path.insert(0, str(HERE))                          # mlharness

import platform_usage  # noqa: E402

PLAN_TIER = "sol"
TIMEOUT_S = 14400                  # keep in step with agent.json timeout_seconds
FINISH_MARGIN_S = 300              # reporting/copying time kept free before the platform timeout
MAX_OUTPUT_BYTES = 45 * 1024 * 1024
MAX_WORKERS = 6                    # parallel runner processes (~150 MiB each) within the 2,048 MiB job memory cap
PRESETS = {"v3_example": "v3_example.yaml", "heat_v3_smoke": "heat_v3_smoke.yaml",
           "heat_v3_ablation": "heat_v3_ablation.yaml", "heat_v3_ablation_offline": "heat_v3_ablation_offline.yaml"}
ROLE_TIERS = [f"{r}{s}" for r in ("orchestrator", "researcher", "critic", "specialist") for s in ("", "_escalated")]
RUN_FILES = ["report.md", "evidence_bundle.json", "research_trace_v3.json", "program_evaluation.json", "status.json",
             "spec.json", "v3_result.json", "v3_final.json", "harness.log"]


class InputError(ValueError):
    pass


def log(msg):
    print(msg, flush=True)


def progress(x):
    print(json.dumps({"progress": round(min(max(float(x), 0.0), 1.0), 4)}), flush=True)


def _atomic(path: Path, text: str):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _scratch(name: str, base: str) -> Path:
    root = Path(base)
    if root.is_dir() and os.access(root, os.W_OK):
        return root / name
    return Path(tempfile.mkdtemp(prefix=f"mlh3_{name}_"))


def _cpu_limit() -> int:
    """CPUs this job may use. Jobs have no CPU cap unless the manifest sets ``cpu``; then the platform sets
    OMP_NUM_THREADS to it (agents/instructions.md, sections 2 and 4)."""
    try:
        return max(1, int(float(os.environ["OMP_NUM_THREADS"])))
    except (KeyError, ValueError):
        pass
    try:
        return max(1, len(os.sched_getaffinity(0)))
    except AttributeError:
        return max(1, os.cpu_count() or 1)


def resolve_spec(inputs: dict) -> tuple[dict, str | None]:
    """A preset alone, a spec alone, or a spec deep-merged over a preset (default preset v3_example)."""
    import yaml
    from mlharness.spec import deep_merge
    name = inputs.get("preset")
    over = inputs.get("spec")
    if inputs.get("spec_yaml"):
        if over is not None:
            raise InputError("give spec or spec_yaml, not both")
        try:
            over = yaml.safe_load(inputs["spec_yaml"])
        except yaml.YAMLError as exc:
            raise InputError(f"spec_yaml is not valid YAML: {exc}") from None
    if over is not None and not isinstance(over, dict):
        raise InputError("spec must be a mapping")
    if name is None and over is None:
        name = "v3_example"
    if name is not None and name not in PRESETS:
        raise InputError(f"unknown preset {name!r}; choose from {sorted(PRESETS)}")
    raw = yaml.safe_load((HERE / "specs" / PRESETS[name]).read_text(encoding="utf-8")) if name else {}
    if over:
        if name and "simulator" in over:
            raw.pop("simulator", None)          # a new simulator replaces the preset's; params are not merged
        raw = deep_merge(raw, over)
    return raw, name


def apply_platform_policy(raw: dict, mode: str) -> list[str]:
    """Adapt a V3 spec to the platform. Returns human-readable notes on what was changed."""
    notes = []
    if raw.get("pipeline", "v3") != "v3":
        raise InputError(f"this agent runs pipeline v3 only, got {raw.get('pipeline')!r}")
    raw["pipeline"] = "v3"
    llm = raw.get("llm") or {}
    if mode == "none":
        raw["llm"] = {"backend": "none"}
    else:
        if llm.get("model") or llm.get("effort") or llm.get("backend") not in (None, "auto", "platform", "none"):
            notes.append(f"llm {llm} replaced by the platform connection (tier {PLAN_TIER})")
        raw["llm"] = {"backend": "platform", "timeout": float(llm.get("timeout", 900))}
    program = raw.setdefault("program", {})
    roles = {}
    for tier, cfg in (program.get("roles") or {}).items():
        if isinstance(cfg, dict) and str(cfg.get("backend", "")).lower() == "none":
            roles[tier] = {"backend": "none"}   # a role may be switched off (e.g. the no-critic ablation)
        else:
            notes.append(f"program.roles.{tier} {cfg} ignored: every role runs on the tier-{PLAN_TIER} connection")
    unknown = sorted(set(roles) - set(ROLE_TIERS))
    if unknown:
        raise InputError(f"unknown program.roles entries {unknown}; use {ROLE_TIERS}")
    program["roles"] = roles
    hw = dict(raw.get("hardware") or {})
    if hw.pop("remote", None):
        notes.append("hardware.remote (SSH) removed: choose the server at launch; GPU arms need the "
                     "ml-research-v3-gpu agent, which sends them to GPU subagents")
    cpus = _cpu_limit()
    want = hw.get("workers", "auto")
    cap = min(cpus, MAX_WORKERS)
    if want in (None, "auto"):
        hw["workers"] = max(1, min(8, cpus // 2 if cpus >= 4 else cpus, cap))   # the harness's own rule, capped
    else:
        if int(want) > cap:
            notes.append(f"hardware.workers {want} capped at {cap} (CPUs on this server: {cpus}; at most "
                         f"{MAX_WORKERS} runner processes fit the 2,048 MiB job memory limit)")
        hw["workers"] = max(1, min(int(want), cap))
    if hw.get("gpus") not in (None, 0, "0", "auto"):
        notes.append(f"hardware.gpus {hw['gpus']} set to 0: the agent runs on a CPU server (GPU arms go to GPU "
                     "subagents in ml-research-v3-gpu)")
    hw["gpus"] = 0
    raw["hardware"] = hw
    ev = raw.setdefault("evaluation", {})
    if ev.get("exposure_registry"):
        notes.append("evaluation.exposure_registry path replaced by the run's state directory")
        ev.pop("exposure_registry")
    mem = raw.get("memory") or {}
    if mem.get("path"):
        notes.append("memory.path replaced by the run's state directory")
        mem.pop("path")
    return notes


def _seed_state(state: Path, inputs: dict):
    mem_dir = state / ".research_memory"
    mem_dir.mkdir(parents=True, exist_ok=True)
    records = [r for r in inputs.get("memory_records") or [] if isinstance(r, dict) and isinstance(r.get("id"), str)]
    if records:
        (mem_dir / "memory.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    from mlharness.knowledge_v3 import MethodPackageStore
    store, seeded = MethodPackageStore(mem_dir / "v3_packages"), 0
    for pkg in inputs.get("method_packages") or []:
        if isinstance(pkg, dict) and isinstance(pkg.get("method"), dict):
            store.save(pkg["method"], provenance=pkg.get("provenance"), applicability=pkg.get("applicability"),
                       failure_conditions=pkg.get("failure_conditions"), validation=pkg.get("validation"),
                       requirements=pkg.get("requirements"))
            seeded += 1
    return len(records), seeded


def _copy_outputs(run_dir: Path, state: Path, out: Path) -> list[str]:
    sources = [(run_dir / n, n) for n in RUN_FILES]
    final = run_dir / "final"
    if final.is_dir():
        sources += [(f, f.name) for f in sorted(final.iterdir()) if f.is_file()]
    sources += [(state / ".research_memory" / "memory.jsonl", "memory.jsonl"), (run_dir / "artifacts.jsonl", "artifacts.jsonl")]
    written, total, skipped = [], 0, []
    for src, name in sources:                   # the ledger goes last: it is the largest file
        if not src.is_file():
            continue
        size = src.stat().st_size
        if total + size > MAX_OUTPUT_BYTES:
            skipped.append(name)
            continue
        shutil.copyfile(src, out / name)
        total += size
        written.append(name)
    lines = []
    for pj in sorted((state / ".research_memory" / "v3_packages").glob("*/package.json")):
        lines.append(json.dumps({"package_id": pj.parent.name, **json.loads(pj.read_text(encoding="utf-8"))},
                                sort_keys=True))
    if lines:
        (out / "method_packages.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
        written.append("method_packages.jsonl")
    if skipped:
        log(f"output size limit: not copied {skipped}")
    return written


def _summary(bundle: dict) -> dict:
    final = bundle.get("final") or {}
    cert = final.get("certificate") or {}
    events = bundle.get("role_events") or []
    calls = [e for e in events if e.get("call_attempted")]
    tokens = sum(int(e.get(k) or 0) for e in calls for k in ("input_tokens", "output_tokens",
                                                             "cache_creation_tokens", "cache_read_tokens"))
    return {"stop_reason": (bundle.get("program") or {}).get("stop_reason"),
            "final": {"kind": final.get("kind"), "labels": final.get("labels"), "val": final.get("val"),
                      "test": final.get("test"), "certified": bool(cert.get("certified", False))} if final else None,
            "studies": [{"id": s.get("id"), "status": s.get("status"), "question": s.get("question"),
                         "verdicts": [{"claim_id": v.get("claim_id"), "outcome": v.get("outcome"),
                                       "effect": v.get("effect"), "interval": v.get("interval")}
                                      for v in s.get("verdicts", [])]} for s in bundle.get("studies", [])],
            "objections_open": sum(1 for o in (bundle.get("program") or {}).get("objections", [])
                                   if o.get("status") == "open"),
            "agents": len(bundle.get("agents") or {}), "specialist_tasks": len(bundle.get("specialist_tasks") or []),
            "role_calls": len(calls), "role_tokens": tokens,
            "role_cost_usd_known": sum(float(e.get("cost_usd") or 0) for e in calls),
            "role_plan_tiers": sorted({str(e.get("plan_tier")) for e in calls}),
            "fallbacks": {r: sum(1 for e in events if e.get("fallback_reason") == r)
                          for r in sorted({e.get("fallback_reason") for e in events if e.get("fallback_reason")})}}


def main(gpu: bool = False) -> int:
    t0 = time.monotonic()
    out = Path(os.environ["AGENT_OUTPUT_DIR"])
    out.mkdir(parents=True, exist_ok=True)
    state = _scratch("mlh_state", "/tmp")       # dataset cache, memory, packages, exposure registry
    run_dir = _scratch("run", "/work")          # ledger, evidence bundle, experiments, final export
    os.environ["MLH_STATE_DIR"] = str(state)    # read by mlharness at import time
    try:
        inputs = json.loads(Path(os.environ["AGENT_INPUT_PATH"]).read_text(encoding="utf-8"))
        if not isinstance(inputs, dict):
            raise InputError("inputs must be a JSON object")
        raw, preset_name = resolve_spec(inputs)
        mode = inputs.get("llm") or ("platform" if os.environ.get("AGENT_PROVIDER") else "none")
        if mode not in ("platform", "none"):
            raise InputError("llm must be platform or none")
        if mode == "platform" and not os.environ.get("AGENT_PROVIDER"):
            raise InputError("llm platform needs a model connection: pick a sol connection at launch, or set "
                             "llm to none for the offline policy")
        notes = apply_platform_policy(raw, mode)
        gpu_runner = None
        if gpu:
            import gpu_swarm
            import platform_swarm
            gpu_runner, gpu_note = gpu_swarm.make_gpu_runner(platform_swarm, _scratch("mlh_gpu", "/tmp"), log)
            notes.append(gpu_note)
            if gpu_runner is not None:
                os.environ["MLH_REMOTE_TORCH"] = "1"    # torch methods are offered although this process has no torch
        from mlharness.resources import detect_hardware
        from mlharness.spec import compile_spec
        spec = compile_spec(raw, hardware={**detect_hardware(), "cpus": _cpu_limit()})
    except (InputError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        log(f"invalid input: {type(exc).__name__}: {exc}")
        _atomic(out / "result.json", json.dumps({"status": "invalid_input", "error": str(exc)}, indent=2))
        return 2
    tier = (os.environ.get("AGENT_PLAN_TIER") or "").strip().lower()
    if mode == "platform" and tier and tier != PLAN_TIER:
        msg = (f"every role of this agent runs at plan tier {PLAN_TIER!r}; the selected connection is on tier "
               f"{tier!r}. Pick a sol connection (or Automatic with a sol plan available).")
        log(f"tier policy: {msg}")
        _atomic(out / "result.json", json.dumps({"status": "tier_refused", "error": msg, "required_tier": PLAN_TIER},
                                                indent=2))
        return 3
    for n in notes:
        log(f"platform policy: {n}")
    budget = inputs.get("time_budget_seconds")
    cap = TIMEOUT_S - FINISH_MARGIN_S - (time.monotonic() - t0)
    if isinstance(budget, (int, float)) and budget > 0:
        cap = min(cap, float(budget) - FINISH_MARGIN_S / 2)
    spec.budget["wall_seconds"] = int(max(120, min(float(spec.budget["wall_seconds"]), cap)))
    n_mem, n_pkg = _seed_state(state, inputs)
    log(f"V3 research harness | preset {preset_name or '(custom spec)'} | {spec.name} | llm {spec.llm.get('backend')} "
        f"| all roles at tier {PLAN_TIER} | workers {spec.hardware['workers']} x {spec.hardware['threads_per_worker']} "
        f"threads | GPU subagents {'on' if gpu_runner else 'off'} | literature "
        f"{'on' if spec.literature.get('enabled') else 'off'} "
        f"| wall budget {spec.budget['wall_seconds']}s | seeded memory {n_mem}, packages {n_pkg}")
    progress(0.02)

    from mlharness.scheduler_v3 import ResearchSchedulerV3
    if run_dir.exists():
        shutil.rmtree(run_dir)
    error, handoff, sched = None, False, None
    try:
        sched = ResearchSchedulerV3(spec, run_dir, resume=False, verbose=True, remote=gpu_runner)

        def stop_check():
            nonlocal handoff
            if platform_usage.handoff_requested():
                handoff = True
                return "handoff requested: the plan reached its usage threshold"
            reserve = min(sched.confirmation, 0.25 * float(spec.budget["wall_seconds"]))
            if sched.resources.wall_remaining() <= reserve:
                return "remaining wall time reserved for the certified export"
            return None

        sched.stop_check = stop_check
        sched.on_action = lambda done, total: progress(0.05 + 0.75 * done / max(total, 1))
        sched.run()
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
        log(f"research run failed: {error}")
        if sched is None:
            log(traceback.format_exc()[-3000:])
    progress(0.95)
    written = _copy_outputs(run_dir, state, out) if run_dir.exists() else []
    bundle_path = run_dir / "evidence_bundle.json"
    bundle = json.loads(bundle_path.read_text(encoding="utf-8")) if bundle_path.exists() else {}
    tier_policy = {"plan_tier": PLAN_TIER, "roles": {t: PLAN_TIER if t not in spec.program.get("roles", {})
                                                     else "off" for t in ROLE_TIERS},
                   "connection": f"{os.environ.get('AGENT_PROVIDER') or 'none'}"
                                 f"{' (' + os.environ['AGENT_MODEL'] + ')' if os.environ.get('AGENT_MODEL') else ''}",
                   "note": "no astra tier; escalation re-asks the same sol connection"}
    result = {"status": "handoff" if handoff else ("error" if error else "ok"), "preset": preset_name,
              "spec_name": spec.name, "llm": mode, "gpu_agent": gpu, "platform_notes": notes, "tier_policy": tier_policy,
              "literature": bool(spec.literature.get("enabled")),
              "gpu_subagents": {"enabled": gpu_runner is not None,
                                "disabled_after_errors": bool(gpu_runner and gpu_runner.disabled),
                                "last_error": gpu_runner.last_error if gpu_runner else None,
                                "dispatches": gpu_runner.dispatches if gpu_runner else []} if gpu else None,
              "inputs": {k: v for k, v in inputs.items() if k not in ("memory_records", "method_packages")},
              **_summary(bundle), "error": error, "artifacts": sorted(written + ["result.json"])}
    if handoff:
        done = [s["id"] for s in bundle.get("studies", []) if s.get("status") == "complete"]
        produced = ("The model export, certification and report were still produced." if not error else
                    f"No model could be exported yet ({error}); report.md records the program state.")
        platform_usage.write_handoff(
            f"The plan reached its usage threshold. The V3 program stopped before its next action. {produced}",
            completed=[f"study {sid} complete" for sid in done] or ["no study completed"],
            next_steps=["start a new run on a sol plan with remaining usage",
                        "register the open questions as program.studies in the spec input to continue them",
                        "pass memory.jsonl / method_packages.jsonl lines back as memory_records / method_packages"],
            state={"preset": preset_name, "completed_studies": done, "stop_reason": result.get("stop_reason")})
    _atomic(out / "result.json", json.dumps(result, indent=2, default=str))
    log(f"role calls: {result['role_calls']}, tokens: {result['role_tokens']}, tiers: {result['role_plan_tiers'] or '-'}")
    log(f"artifacts: {', '.join(result['artifacts'])}")
    progress(1.0)
    return 0 if handoff else (1 if error else 0)        # a handoff is a clean stop, even before any export


if __name__ == "__main__":
    sys.exit(main())
