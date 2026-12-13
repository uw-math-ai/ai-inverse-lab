"""Research Agent Workplace entrypoint for the V3 study-centred ML research harness (mlharness, pipeline v3).

Protocol (agents/instructions.md, section 3): read AGENT_INPUT_PATH, write artifacts to AGENT_OUTPUT_DIR, log
with flush, emit {"progress": x} lines, exit nonzero on failure. Usage reporting and the handoff signal go
through agents/shared/platform_usage.py.

Tier policy: the run's own connection is on plan tier ``sol`` (a connection on another tier is refused). The
researchers and specialists (and their <role>_escalated variants) call it directly. The orchestrator and the
critic (and their escalations) run at tier ``astra``: each of their calls is a short subagent on an astra
plan (astra_swarm.py, astra_call.py). Without an approved astra account they fall back to the sol connection.
The ``lead_tier`` input set to ``sol`` keeps every role on sol, as before.

Network: "internet" (agents/instructions.md, section 5): model calls and TheoremSearch literature queries go
through the platform's egress proxy. GPU work (agents/ml-research-v3-gpu) runs on GPU subagents
(gpu_swarm.py), because the platform runs whole agents on CPU servers only.

Autodata: with the ``autodata`` input, the autodata(-llm) agent first runs as a subagent and one of its accepted
instances becomes the simulator (autodata_link.py, examples/autodata_fpt_simulator.py, preset autodata_fpt).
During the program the orchestrator can call autodata again as a tool (actions generate_data and benchmark;
autodata.tool input): development batches to benchmark methods on, and sealed test batches evaluated once
with the exported model.

Exit codes: 0 success (or a clean handoff), 1 research run failed (or the autodata step gave no instance),
2 invalid input/spec, 3 the run's connection is not on tier sol.
"""
from __future__ import annotations

import copy
import json
import re
import os
import shutil
import sys
import tempfile
import time
import traceback
from pathlib import Path

sys.dont_write_bytecode = True                         # the agent source tree is read-only on the platform
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "shared"))        # platform_usage, platform_swarm
sys.path.insert(0, str(HERE))                          # mlharness

import platform_usage  # noqa: E402

PLAN_TIER = "sol"                  # the run's own connection: researchers and specialists
LEAD_TIER = "astra"                # default tier of the orchestrator and critic (astra subagents)
LEAD_TIERS = ("astra", "sol")
TIMEOUT_S = 86400                  # keep in step with agent.json timeout_seconds (the platform maximum)
FINISH_MARGIN_S = 300              # reporting/copying time kept free before the platform timeout
MAX_OUTPUT_BYTES = 45 * 1024 * 1024
MAX_WORKERS = 6                    # parallel runner processes (~150 MiB each) within the 2,048 MiB job memory cap
PRESETS = {"v3_example": "v3_example.yaml", "heat_v3_smoke": "heat_v3_smoke.yaml",
           "heat_v3_ablation": "heat_v3_ablation.yaml", "heat_v3_ablation_offline": "heat_v3_ablation_offline.yaml",
           "autodata_fpt": "autodata_fpt.yaml", "calderon_dtn": "calderon_dtn_v3.yaml"}
ROLE_TIERS = [f"{r}{s}" for r in ("orchestrator", "researcher", "critic", "specialist") for s in ("", "_escalated")]
LEAD_ROLES = ("orchestrator", "orchestrator_escalated", "critic", "critic_escalated")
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
    """A fresh folder per run. On the platform /tmp and /work are new for every container; locally a shared
    /tmp (e.g. C:\\tmp on Windows) would otherwise carry one run's exposure registry into the next."""
    root = Path(base)
    if root.is_dir() and os.access(root, os.W_OK):
        return Path(tempfile.mkdtemp(prefix=f"{name}_", dir=root))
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
    """A preset alone, a spec alone, or a spec deep-merged over a preset (default preset v3_example, or
    autodata_fpt with the autodata input)."""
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
    if name is None and inputs.get("autodata") is not None:
        name = "autodata_fpt"             # spec then deep-merges over it, like any preset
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
            notes.append(f"program.roles.{tier} {cfg} ignored: roles run on the platform connections (lead roles "
                         f"at the lead_tier input, the others at tier {PLAN_TIER})")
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
            "role_calls_by_tier": _calls_by_tier(calls),
            "fallbacks": {r: sum(1 for e in events if e.get("fallback_reason") == r)
                          for r in sorted({e.get("fallback_reason") for e in events if e.get("fallback_reason")})}}


def _calls_by_tier(calls: list[dict]) -> dict:
    """{role tier: {plan tier the call ran at: number of calls}}, e.g. {"critic": {"astra": 3}}."""
    table: dict = {}
    for e in calls:
        row = table.setdefault(str(e.get("tier")), {})
        row[str(e.get("plan_tier"))] = row.get(str(e.get("plan_tier")), 0) + 1
    return dict(sorted(table.items()))


def _user_sets(inputs: dict, key: str) -> bool:
    """Whether the spec / spec_yaml input itself (not the preset) sets a top-level key."""
    over = inputs.get("spec")
    if inputs.get("spec_yaml"):
        import yaml
        over = yaml.safe_load(inputs["spec_yaml"])
    return isinstance(over, dict) and key in over


def _lead_inputs(inputs: dict) -> tuple[str, str]:
    lead = inputs.get("lead_tier") or LEAD_TIER
    if lead not in LEAD_TIERS:
        raise InputError(f"lead_tier must be one of {list(LEAD_TIERS)}")
    conn = inputs.get("astra_connection") or "auto"
    if not isinstance(conn, str) or not conn.strip() or len(conn) > 128:
        raise InputError('astra_connection must be an account alias or "auto"')
    return lead, conn.strip()


def _astra_options(inputs: dict) -> dict:
    """astra_model (model name for the astra subagents), astra_max_usd (list-price cap), astra_effort."""
    model = inputs.get("astra_model")
    if model is not None and (not isinstance(model, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.:/_@-]{0,119}", model)):
        raise InputError("astra_model must be a model name such as gpt-6.3-astra")
    cap = inputs.get("astra_max_usd")
    if cap is not None and (isinstance(cap, bool) or not isinstance(cap, (int, float)) or not 0 < cap <= 5000):
        raise InputError("astra_max_usd must be a number in (0, 5000]")
    effort = inputs.get("astra_effort")
    if effort is not None and effort not in ("low", "medium", "high", "xhigh"):
        raise InputError("astra_effort must be low, medium, high or xhigh")
    return {"model": model, "max_usd": cap, "effort": effort}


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
        lead_tier, astra_connection = _lead_inputs(inputs)
        astra_opts = _astra_options(inputs)
        notes = apply_platform_policy(raw, mode)
        import autodata_link
        autodata_opts = autodata_link.validate(inputs["autodata"]) if inputs.get("autodata") is not None else None
        if preset_name == "autodata_fpt" and autodata_opts is None:
            raise InputError("preset autodata_fpt needs the autodata input, which supplies its simulator")
        autodata_info = None
        if autodata_opts is not None:
            import platform_swarm
            remaining = min(TIMEOUT_S, inputs.get("time_budget_seconds") or TIMEOUT_S) - (time.monotonic() - t0)
            try:
                sim_cfg, problem, autodata_info = autodata_link.prepare(
                    autodata_opts, platform_swarm, out, 0.5 * remaining - autodata_link.STARTUP_SECONDS, log)
            except autodata_link.AutodataError as exc:
                log(f"autodata failed: {exc}")
                _atomic(out / "result.json", json.dumps({"status": "autodata_failed", "error": str(exc),
                                                         "autodata": exc.info}, indent=2, default=str))
                return 1
            raw["simulator"] = sim_cfg
            if not _user_sets(inputs, "problem"):
                raw["problem"] = problem
            notes.append(f"simulator: autodata instance {autodata_info.get('item_id')} "
                         f"({autodata_info.get('agent') or 'given as input'}) via {autodata_link.SIMULATOR_PATH}")
            size_note = autodata_link.cap_data_sizes(raw, autodata_info["n_features"])
            if size_note:
                notes.append(size_note)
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
        msg = (f"this run's own connection must be on plan tier {PLAN_TIER!r} (researchers and specialists use it; "
               f"the orchestrator and critic reach astra through subagents); the selected connection is on tier "
               f"{tier!r}. Pick a sol connection (or Automatic with a sol plan available).")
        log(f"tier policy: {msg}")
        _atomic(out / "result.json", json.dumps({"status": "tier_refused", "error": msg, "required_tier": PLAN_TIER},
                                                indent=2))
        return 3
    roles_off = set(spec.program.get("roles", {}))
    role_llms, astra = {}, None
    if mode == "platform" and lead_tier == "astra":
        import astra_swarm
        import platform_swarm
        from mlharness.llm import make_llm
        role_llms, astra, astra_note = astra_swarm.make_astra_backends(
            platform_swarm, _scratch("mlh_astra", "/tmp"), make_llm(spec.llm), roles_off,
            connection=astra_connection, timeout=float(spec.llm.get("timeout", 900)), log=log, **astra_opts)
        notes.append(astra_note)
    elif mode == "platform":
        notes.append("lead_tier sol: the orchestrator and critic run on the sol connection like every other role")
    lead_live = "astra" if role_llms else PLAN_TIER
    for n in notes:
        log(f"platform policy: {n}")
    budget = inputs.get("time_budget_seconds")
    cap = TIMEOUT_S - FINISH_MARGIN_S - (time.monotonic() - t0)
    if isinstance(budget, (int, float)) and budget > 0:
        cap = min(cap, float(budget) - FINISH_MARGIN_S / 2 - (time.monotonic() - t0))
    spec.budget["wall_seconds"] = int(max(120, min(float(spec.budget["wall_seconds"]), cap)))
    n_mem, n_pkg = _seed_state(state, inputs)
    log(f"V3 research harness | preset {preset_name or '(custom spec)'} | {spec.name} | llm {spec.llm.get('backend')} "
        f"| orchestrator/critic at tier {lead_live if mode == 'platform' else '-'}, other roles at "
        f"{PLAN_TIER if mode == 'platform' else '-'} | workers {spec.hardware['workers']} x {spec.hardware['threads_per_worker']} "
        f"threads | GPU subagents {'on' if gpu_runner else 'off'} | literature "
        f"{'on' if spec.literature.get('enabled') else 'off'} "
        f"| wall budget {spec.budget['wall_seconds']}s | seeded memory {n_mem}, packages {n_pkg}")
    progress(0.02)

    from mlharness.scheduler_v3 import ResearchSchedulerV3
    if run_dir.exists():
        shutil.rmtree(run_dir)
    error, handoff, sched, data_tool = None, False, None, None
    try:
        sched = ResearchSchedulerV3(spec, run_dir, resume=False, verbose=True, remote=gpu_runner,
                                    role_llms=role_llms)
        if autodata_opts is not None and autodata_opts["tool"]["enabled"]:
            import platform_swarm
            if platform_swarm.available():
                total = min(TIMEOUT_S, inputs.get("time_budget_seconds") or TIMEOUT_S)
                data_tool = autodata_link.AutodataTool(
                    platform_swarm, autodata_opts, out, state / "autodata_data", spec.data, int(spec.data["seed"]),
                    deadline=t0 + total - FINISH_MARGIN_S, log=log, seen=[(autodata_info or {}).get("fingerprint")])
                sched.data_tool = data_tool
                log(f"autodata tool on: the orchestrator may request up to {autodata_opts['tool']['max_requests']} "
                    f"autodata runs ({autodata_opts['agent']})")
            else:
                log("autodata tool off: this run cannot start subagents")

        def stop_check():
            nonlocal handoff
            if platform_usage.handoff_requested():
                handoff = True
                return "handoff requested: the plan reached its usage threshold"
            reserve = min(sched.confirmation, 0.25 * float(spec.budget["wall_seconds"]))
            if data_tool is not None:
                # the sealed test batches are evaluated after the export
                reserve += min(data_tool.reserve_seconds(), 0.25 * float(spec.budget["wall_seconds"]))
            if sched.resources.wall_remaining() <= reserve:
                return "remaining wall time reserved for the certified export"
            return None

        sched.stop_check = stop_check
        sched.on_action = lambda done, total: progress(0.05 + 0.75 * max(
            done / max(total, 1), sched.resources.wall_elapsed() / max(float(sched.resources.wall_seconds), 1.0)))
        sched.run()
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
        log(f"research run failed: {error}")
        if sched is None:
            log(traceback.format_exc()[-3000:])
    if data_tool is not None:
        data_tool.cancel_running()
    progress(0.95)
    written = _copy_outputs(run_dir, state, out) if run_dir.exists() else []
    bundle_path = run_dir / "evidence_bundle.json"
    bundle = json.loads(bundle_path.read_text(encoding="utf-8")) if bundle_path.exists() else {}
    def role_route(t):
        if t in roles_off:
            return "off"
        if mode != "platform":
            return "offline"
        return "astra" if t in role_llms else PLAN_TIER

    tier_policy = {"plan_tier": PLAN_TIER, "lead_tier": lead_tier if mode == "platform" else None,
                   "roles": {t: role_route(t) for t in ROLE_TIERS},
                   "connection": f"{os.environ.get('AGENT_PROVIDER') or 'none'}"
                                 f"{' (' + os.environ['AGENT_MODEL'] + ')' if os.environ.get('AGENT_MODEL') else ''}",
                   "astra_connection": astra_connection if role_llms else None,
                   "note": ("orchestrator and critic calls run on astra subagents (falling back to sol when astra "
                            "is unavailable); researchers and specialists use the sol connection"
                            if role_llms else "every role uses the run's own connection")}
    result = {"status": "handoff" if handoff else ("error" if error else "ok"), "preset": preset_name,
              "spec_name": spec.name, "llm": mode, "gpu_agent": gpu, "platform_notes": notes, "tier_policy": tier_policy,
              "literature": bool(spec.literature.get("enabled")),
              "autodata": autodata_info,
              "data_tool": data_tool.summary() if data_tool is not None else None,
              "tier_routing": astra.summary() if astra else None,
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
            next_steps=["start a new run on a sol plan with remaining usage (and an astra plan for the lead roles)",
                        "register the open questions as program.studies in the spec input to continue them",
                        "pass memory.jsonl / method_packages.jsonl lines back as memory_records / method_packages"],
            state={"preset": preset_name, "completed_studies": done, "stop_reason": result.get("stop_reason")})
    _atomic(out / "result.json", json.dumps(result, indent=2, default=str))
    log(f"role calls: {result['role_calls']}, tokens: {result['role_tokens']}, tiers: {result['role_plan_tiers'] or '-'}")
    for role_tier, counts in result["role_calls_by_tier"].items():
        log(f"  {role_tier}: " + ", ".join(f"{n} at {t}" for t, n in sorted(counts.items())))
    if astra:
        s = astra.summary()
        log(f"astra routing: {s['calls']} lead calls, by route {s['by_route']}"
            + (f"; switched off: {s['disabled_reason']}" if s["disabled"] else ""))
    log(f"artifacts: {', '.join(result['artifacts'])}")
    progress(1.0)
    return 0 if handoff else (1 if error else 0)        # a handoff is a clean stop, even before any export


if __name__ == "__main__":
    sys.exit(main())
