"""Task-drafting phase (AI-Scientist-v3 ``task_drafting``).

A shipped scaffold (task.md + evaluate.py + program_0) is only validated. A bare task.md brief is
drafted by a worker coding agent (default plan tier astra: it defines the benchmark), and the harness
qualifies the draft: the baseline must be accepted, a deliberately broken candidate rejected, and both
result files always written. Experimental, as upstream.
"""
from __future__ import annotations

import shutil

from . import tasks
from .state import Context
from .util import TASKS_DIR, copy_tree, log, write_json
from .workers import Job
from .worker_jobs import qualify_scaffold


def run(ctx: Context) -> dict:
    task = ctx.task
    root = ctx.run_dir / "task_drafting"
    root.mkdir(parents=True, exist_ok=True)
    if task.has_scaffold:
        problems = tasks.validate_scaffold(task)
        if problems:
            raise RuntimeError("task scaffold is invalid: " + "; ".join(problems))
        tasks.write_contract_defaults(task)
        info = {"drafted": False, "note": "shipped scaffold snapshotted and validated"}
        write_json(root / "audit.json", info)
        return info
    log("task has only a brief: drafting evaluator, baseline and contract (experimental)")
    spec = {"eval": {"timeout": ctx.eval_timeout}, "max_attempts": int(ctx.cfg.get("draft_max_attempts", 3)),
            "agent_timeout": ctx.agent_timeout, "mock_llm": ctx.mock,
            "mock_scaffold": str(TASKS_DIR / "circpack") if ctx.mock else None}
    job = Job("task-draft", "draft", spec, {"task": task.dir}, root / "draft")
    result = ctx.dispatcher.run([job], tier=ctx.dispatcher.drafting_tier, timeout=ctx.agent_timeout * spec["max_attempts"] + 1800)[0]
    summary = result.summary
    draft = result.out_dir / "workspace"
    if not summary.get("qualified") or not draft.is_dir():
        raise RuntimeError("task drafting failed qualification: " + "; ".join(summary.get("problems") or [result.error or "no draft"]))
    # Re-qualify in this container before publishing the scaffold into the run snapshot.
    problems, _ = qualify_scaffold(draft, ctx.eval_timeout, ctx.work / "draft_requal")
    shutil.rmtree(ctx.work / "draft_requal", ignore_errors=True)
    if problems:
        raise RuntimeError("drafted task failed harness re-qualification: " + "; ".join(problems))
    for path in draft.iterdir():
        target = task.dir / path.name
        if path.is_dir():
            shutil.rmtree(target, ignore_errors=True)
            copy_tree(path, target)
        else:
            shutil.copyfile(path, target)
    ctx.task = tasks.load(task.name, task.dir)
    tasks.write_contract_defaults(ctx.task)
    problems = tasks.validate_scaffold(ctx.task)
    if problems:
        raise RuntimeError("drafted scaffold is invalid: " + "; ".join(problems))
    info = {"drafted": True, "qualification": summary.get("qualification"), "worker": result.where}
    write_json(root / "audit.json", info)
    return info
