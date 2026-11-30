"""AI Scientist v3 orchestrator (plan tier astra) for the Research Agent Workplace.

A port of Sakana AI's AI-Scientist-v3 ("The Agentic Scientist", github.com/SakanaAI/AI-Scientist-v3) to the
platform's container, swarm and plan-tier model: six phases (task drafting -> investigation -> ablations ->
sealed final evaluation -> post-hoc analysis -> paper with review/revision). The orchestrator makes the
judgment calls at tier astra; ai-scientist-v3-worker subagents do the hands-on coding at tier sol.
See README.md.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "shared"))

import platform_usage  # noqa: E402
from agsci import ablations, drafting, final_eval, investigation, paper, posthoc, report, tasks  # noqa: E402
from agsci.llm import LLMError, Model, UsageLimitError  # noqa: E402
from agsci.state import PHASES, Context, HandoffRequested, PhaseDegraded  # noqa: E402
from agsci.util import (TASKS_DIR, Deadline, log, progress, read_json, safe_extract, safe_rel, write_json,  # noqa: E402
                        zip_dir)
from agsci.workers import Dispatcher  # noqa: E402

DEFAULTS = {
    "phases": list(PHASES), "max_idea_cycles": 4, "workers": 2, "max_program_evals_per_attempt": 2,
    "evaluation_mode": "harness", "max_idea_generation_attempts": 2, "num_replications": 3, "max_ablations": 3,
    "final_seeds": 3, "max_posthoc_analyses": 2, "paper_review_rounds": 1, "paper_max_repair_rounds": 2,
    "min_refs": 8, "max_refs": 20, "time_budget_seconds": 21600, "eval_timeout_seconds": 900,
    "agent_timeout_seconds": 2400, "draft_max_attempts": 3, "evaluation_device": "cpu",
}
ORCHESTRATOR_TIER = "astra"


def _config(inputs: dict) -> dict:
    cfg = {**DEFAULTS, **{k: v for k, v in inputs.items() if v is not None}}
    run_timeout = int(os.environ.get("AGENT_TIMEOUT_SECONDS") or 86400)
    cfg["time_budget_seconds"] = min(int(cfg["time_budget_seconds"]), run_timeout - 300)
    if cfg["evaluation_device"] == "gpu":
        cfg["evaluation_mode"] = "harness"  # workers cannot reach GPUs; the orchestrator evaluates
    phases = [p for p in PHASES if p in set(cfg["phases"]) | {"task_drafting"}]
    cfg["phases"] = phases
    return cfg


def _workdir() -> Path:
    for candidate in (Path("/work"),):
        if candidate.is_dir() and os.access(candidate, os.W_OK):
            return candidate
    return Path(tempfile.mkdtemp(prefix="agsci_"))


def _reserve(ctx: Context, after: str) -> float:
    """Seconds to keep for the phases after ``after``."""
    order = list(PHASES)
    later = [p for p in ctx.cfg["phases"] if order.index(p) > order.index(after)]
    a, e = ctx.agent_timeout, ctx.eval_timeout
    est = {"ablations": a + e * 2 + 600, "final_evaluation": e * 2 + 300, "posthoc": a + 900, "paper": 2700}
    return min(sum(est.get(p, 0) for p in later), 0.6 * ctx.deadline.seconds)


def _resume(inputs: dict, run_dir: Path) -> bool:
    if not inputs.get("resume_from"):
        return False
    base, rel = os.environ.get("AGENT_DATASETS_DIR"), safe_rel(str(inputs["resume_from"]))
    if not base or not rel:
        raise tasks.TaskError("resume_from needs the previous run's outputs saved as a shared dataset: give '<dataset>/<folder>'")
    archive = Path(base) / rel
    archive = archive if archive.suffix == ".zip" else archive / "run_archive.zip"
    if not archive.is_file():
        raise tasks.TaskError(f"resume_from: {archive} not found (expected the run_archive.zip of a previous run)")
    safe_extract(archive, run_dir)
    log(f"resumed run state from {rel}")
    return True


def _winner(ctx: Context):
    return (ctx.state.get("investigation", {}).get("incumbent") or {}).get("attempt_id")


def _run_phase(ctx: Context, phase: str, fn, *args, fatal: bool = False):
    done = ctx.phase_status(phase) in ("completed", "skipped") and phase != "investigation"
    if done and phase != "task_drafting" and (ctx.state["phases"][phase].get("winner") != _winner(ctx)):
        done = False  # a resumed search found a new winner: downstream evidence must be rebuilt
        log(f"phase {phase}: winner changed since it last ran; running it again")
    if done:
        log(f"phase {phase}: already {ctx.phase_status(phase)} (resumed)")
        return None
    log(f"===== phase: {phase} =====")
    ctx.event("phase_start", phase=phase)
    try:
        info = fn(ctx, *args)
        status = "skipped" if isinstance(info, dict) and info.get("status") == "skipped" else "completed"
        ctx.set_phase(phase, status, note=(info or {}).get("reason") or (info or {}).get("note"), winner=_winner(ctx))
        return info
    except (HandoffRequested, UsageLimitError):
        raise
    except PhaseDegraded as exc:
        log(f"phase {phase} degraded: {exc}")
        ctx.set_phase(phase, "degraded", note=str(exc))
    except Exception as exc:  # noqa: BLE001
        log(f"phase {phase} failed: {type(exc).__name__}: {exc}")
        ctx.set_phase(phase, "failed", error=f"{type(exc).__name__}: {exc}", traceback=traceback.format_exc()[-4000:])
        if fatal:
            raise
    return None


def _package(ctx: Context, status: str, error: str | None) -> dict:
    out, run = ctx.out, ctx.run_dir
    write_json(run / "model_usage.json", {"orchestrator": ctx.model.usage.as_dict(),
                                          "workers": getattr(ctx.dispatcher, "child_usage", {})})
    result = report.build(ctx, status=status, error=error)
    write_json(out / "result.json", result)
    pdir = run / "paper"
    for name in ("paper.tex", "references.bib", "claims_grounding.json", "paper_review.json", "validation_report.json",
                 "paper_overleaf.zip", "paper_data.json"):
        if (pdir / name).exists():
            shutil.copyfile(pdir / name, out / name)
    for svg in sorted((pdir / "figures").glob("*.svg")) if (pdir / "figures").exists() else []:
        shutil.copyfile(svg, out / svg.name)
    best = run / "investigation" / "best_program"
    if best.exists():
        zip_dir(best, out / "best_program.zip")
    zip_dir(run, out / "run_archive.zip", max_file_bytes=4 * 1024 * 1024)
    return result


def main() -> int:
    inputs = json.loads(Path(os.environ.get("AGENT_INPUT_PATH", "/run/inputs.json")).read_text(encoding="utf-8")) \
        if Path(os.environ.get("AGENT_INPUT_PATH", "/run/inputs.json")).exists() else {}
    out = Path(os.environ.get("AGENT_OUTPUT_DIR", "/output"))
    out.mkdir(parents=True, exist_ok=True)
    cfg = _config(inputs)
    work = _workdir()
    run_dir = work / "run"
    shutil.rmtree(run_dir, ignore_errors=True)  # state only ever comes from resume_from, never from leftovers
    run_dir.mkdir(parents=True, exist_ok=True)
    os.environ["AGSCI_EVAL_SCRATCH"] = str(work / "evalscratch")
    Path(os.environ["AGSCI_EVAL_SCRATCH"]).mkdir(parents=True, exist_ok=True)
    progress(0.01)
    llm_choice = inputs.get("llm") or ("platform" if os.environ.get("AGENT_PROVIDER") else "none")
    try:
        model = Model(mock=llm_choice == "none", workdir=work / "llm", tier=os.environ.get("AGENT_PLAN_TIER") or ORCHESTRATOR_TIER,
                      ledger=run_dir / "model_calls.jsonl")
    except LLMError as exc:
        print(f"ERROR: {exc}", flush=True)
        return 2
    log(f"AI Scientist v3 orchestrator on {model.describe()}")
    deadline = Deadline(cfg["time_budget_seconds"])
    ctx = Context(run_dir=run_dir, work=work, out=out, task=None, model=model, dispatcher=None, cfg=cfg,
                  deadline=deadline, mock=model.mock)
    status, error = "failed", None
    try:
        resumed = _resume(inputs, run_dir)
        ctx.load_state()
        if resumed and ctx.state.get("task_name"):
            ctx.task = tasks.load(ctx.state["task_name"], run_dir / "task")
        else:
            name, source = tasks.resolve_source(inputs, work / "staging")
            shutil.rmtree(run_dir / "task", ignore_errors=True)
            tasks.snapshot(source, run_dir / "task")
            ctx.task = tasks.load(name, run_dir / "task")
            ctx.state.update(task_name=ctx.task.name, task_source=str(inputs.get("task") or inputs.get("task_dataset")
                                                                          or "inline"), config=cfg)
            ctx.save_state()
        mock_file = TASKS_DIR / ctx.task.name / "mock" / "mock.json"
        ctx.mock_spec = read_json(mock_file, {}) if ctx.mock and mock_file.exists() else {}
        ctx.dispatcher = Dispatcher(work=work, model=model, inputs=cfg, mock=ctx.mock)
        log(f"task: {ctx.task.name}; phases: {', '.join(cfg['phases'])}; budget {cfg['time_budget_seconds'] / 3600:.1f} h")
        _run_phase(ctx, "task_drafting", drafting.run, fatal=True)
        progress(0.04)
        if "investigation" in cfg["phases"]:
            _run_phase(ctx, "investigation", investigation.run, _reserve(ctx, "investigation"), fatal=True)
        elif not ctx.state.get("investigation", {}).get("baseline"):
            investigation.evaluate_baseline(ctx)  # later phases need the baseline even without a search
        if ctx.phase_status("investigation") == "failed":
            raise RuntimeError(ctx.state["phases"]["investigation"].get("error"))
        progress(0.6)
        steps = (("ablations", ablations.run, 0.7), ("final_evaluation", final_eval.run, 0.76),
                 ("posthoc", posthoc.run, 0.84), ("paper", paper.run, 0.98))
        for phase, fn, prog in steps:
            if phase not in cfg["phases"]:
                continue
            ctx.check_handoff(phase)
            if phase != "paper" and not deadline.has(min(_reserve(ctx, phase), 0.25 * deadline.seconds) + 300):
                ctx.set_phase(phase, "skipped", note="time budget")
                continue
            _run_phase(ctx, phase, fn)
            progress(prog)
        status = "completed"
        degraded = [p for p in cfg["phases"] if ctx.phase_status(p) in ("degraded", "failed")]
        if degraded:
            status = "completed_with_degraded_phases"
            error = "degraded: " + ", ".join(degraded)
    except (HandoffRequested, UsageLimitError) as exc:
        status, error = "handoff", f"{type(exc).__name__}: {exc}"
        ctx.save_state()
        done = [p for p in PHASES if ctx.phase_status(p) in ("completed", "skipped")]
        platform_usage.write_handoff(
            "The AI Scientist v3 run stopped early because the connection's plan is nearly used up. The run "
            "archive holds the complete state.",
            completed=done, next_steps=["Save this run's outputs as a shared dataset (Save these outputs as a "
                                        "shared dataset), then start a new run with resume_from='<dataset>/' "
                                        "and the same task inputs on a plan with budget left."],
            state={"phases": ctx.state.get("phases"), "investigation": {k: ctx.state.get("investigation", {}).get(k)
                                                                        for k in ("cycles_done", "round", "incumbent")}})
    except Exception as exc:  # noqa: BLE001
        status, error = "failed", f"{type(exc).__name__}: {exc}"
        log(f"run failed: {error}")
        traceback.print_exc()
    finally:
        if ctx.dispatcher is not None:
            ctx.dispatcher.cancel_all()
        try:
            _package(ctx, status, error)
        except Exception as exc:  # noqa: BLE001
            log(f"packaging outputs failed: {type(exc).__name__}: {exc}")
            status = "failed"
    progress(1.0)
    log(f"run finished: {status}" + (f" ({error})" if error else ""))
    return 0 if status in ("completed", "completed_with_degraded_phases", "handoff") else 1


if __name__ == "__main__":
    sys.exit(main())
