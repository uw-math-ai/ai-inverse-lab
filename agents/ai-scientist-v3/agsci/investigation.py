"""Investigation phase: the agentic idea -> experiment -> evaluate loop (AI-Scientist-v3 ``agsci investigate``).

Each round, the orchestrator (tier astra) writes the distilled-conclusions update and ``workers`` new idea
bundles in one call. Each idea goes to a worker (tier sol) that implements it on a copy of the current
incumbent. The harness evaluates the candidate and checks the rubrics (correctness, canonical
``combined_score > incumbent`` gate, implementation source patterns). The best passing candidate of the
round becomes the new incumbent.
"""
from __future__ import annotations

import shutil

from . import rubrics
from .llm import LLMError, UsageLimitError, extract_json
from .prompts import render
from .state import Context, PhaseDegraded
from .util import (TASKS_DIR, append_jsonl, copy_tree, finite, fmt_score, log, program_source_text, progress,
                   read_jsonl, read_text, slug, tree_files, write_json)
from .workers import Job

INV = "investigation"


def _paths(ctx: Context) -> dict:
    root = ctx.run_dir / INV
    return {"root": root, "best": root / "best_program", "ideas": root / "ideas.jsonl",
            "attempts": root / "attempts.jsonl", "attempt_dirs": root / "attempts", "baseline": root / "baseline",
            "conclusions": root / "conclusions.md", "conclusions_history": root / "conclusions_history.jsonl",
            "manifest": root / "best_manifest.json"}


# ---------------------------------------------------------------------- baseline
def evaluate_baseline(ctx: Context) -> dict:
    p = _paths(ctx)
    inv = ctx.state.setdefault("investigation", {})
    if inv.get("baseline"):
        return inv["baseline"]
    log("evaluating the baseline program_0 (harness-owned)")
    rec = ctx.dispatcher.evaluate_many(ctx.task.dir, [{"id": "baseline_s0", "program_dir": ctx.task.baseline_dir,
                                                       "seed": 0, "split": "search", "out_dir": p["baseline"] / "eval"}],
                                       ctx.eval_timeout)[0]
    if not (rec.get("ok") and rec.get("correct")):
        tail = read_text(p["baseline"] / "eval" / "harness_stderr.log")[-1500:]
        raise RuntimeError(f"baseline program_0 was not accepted by the evaluator ({rec.get('failure')}: "
                           f"{rec.get('message')}). Fix the task scaffold. stderr tail:\n{tail}")
    copy_tree(ctx.task.baseline_dir, p["best"], exclude_artifacts=True)
    inv["baseline"] = {"score": rec["combined_score"], "seconds": rec.get("seconds")}
    inv["incumbent"] = {"score": rec["combined_score"], "source": "baseline", "attempt_id": None, "idea_id": None,
                        "title": "baseline (program_0)"}
    inv["lineage"] = []
    inv.setdefault("cycles_done", 0)
    inv.setdefault("round", 0)
    ctx.save_state()
    _write_manifest(ctx)
    ctx.memory("evaluate", "campaign", f"baseline program_0 combined_score={fmt_score(rec['combined_score'])}",
               evidence="harness evaluation, seed 0, search split", next_action="start idea rounds",
               program_id="program_0", metrics={"combined_score": rec["combined_score"], "correct": True})
    log(f"baseline combined_score = {fmt_score(rec['combined_score'])}")
    return inv["baseline"]


def _write_manifest(ctx: Context) -> None:
    inv = ctx.state["investigation"]
    write_json(_paths(ctx)["manifest"], {"incumbent": inv["incumbent"], "baseline": inv["baseline"],
                                        "lineage": inv.get("lineage", []), "program_dir": "investigation/best_program"})


# ---------------------------------------------------------------------- ideation
def _recent_attempts(ctx: Context, n: int = 14) -> str:
    rows = read_jsonl(_paths(ctx)["attempts"])[-n:]
    if not rows:
        return "(none yet)"
    lines = []
    for r in rows:
        rub = ", ".join(f"{x['id']}={'pass' if x['pass'] else 'fail'}" for x in (r.get("rubrics") or [])[:6])
        lines.append(f"- {r['attempt_id']} \"{r.get('title')}\": status={r.get('status')} score={fmt_score(r.get('score'))} "
                     f"correct={r.get('correct')} promoted={r.get('promoted')} failure={r.get('failure')} "
                     f"rubrics[{rub}] note: {str(r.get('agent_note') or '')[:240]}")
    return "\n".join(lines)


def _recent_ideas(ctx: Context, n: int = 20) -> str:
    rows = read_jsonl(_paths(ctx)["ideas"])[-n:]
    return "\n".join(f"- round {r.get('round')}: {r.get('idea_id')} - {r.get('title')}" for r in rows) or "(none yet)"


def _mock_ideas(ctx: Context, round_index: int, n: int) -> list[dict]:
    out = []
    prepared = list(ctx.mock_spec.get("ideas") or [])
    for i in range(n):
        number = ctx.state[INV].get("cycles_done", 0) + i + 1
        if round_index == 1 and i < len(prepared):
            idea = dict(prepared[i])
        else:
            iid = f"r{round_index}_mock_marker_{i + 1}"
            idea = {"idea_id": iid, "title": f"Offline mock marker {number}",
                    "hypothesis": "Plumbing check: an inert change should not beat the incumbent.",
                    "implementation_plan": ["Append an inert marker constant"],
                    "target_rubrics": [{"id": "adds_mock_marker", "description": "The marker constant is present",
                                        "type": "implementation",
                                        "verification": {"type": "source_contains", "patterns": [f'AGSCI_MOCK_MARKER = "{iid}"']}}],
                    "notes_for_agent": "offline mock"}
        out.append(idea)
    return out


def ideate(ctx: Context, round_index: int, n: int, first_cycle: int) -> list[dict]:
    inv = ctx.state[INV]
    harness_mode = ctx.cfg["evaluation_mode"] == "harness"
    p = _paths(ctx)
    if ctx.mock:
        ideas = _mock_ideas(ctx, round_index, n)
    else:
        conclusions = read_text(p["conclusions"]).strip() or "(no conclusions yet)"
        memory = "\n".join(f"- [{m.get('step')}] {m.get('summary')} -> {m.get('next_action')}" for m in ctx.recent_memory(15))
        inc = inv["incumbent"]
        base_prompt = dict(
            NUM_IDEAS=n, TASK_GOAL=ctx.task.md, RESEARCH_INSTRUCTIONS=ctx.cfg.get("research_instructions") or "(none)",
            ROUND_INDEX=round_index, CYCLE_RANGE=f"{first_cycle}-{first_cycle + n - 1}", MAX_CYCLES=ctx.cfg["max_idea_cycles"],
            EVALS_PER_ATTEMPT=ctx.cfg["max_program_evals_per_attempt"],
            INCUMBENT_SUMMARY=f"{inc['title']} (combined_score={fmt_score(inc['score'])}, source={inc['source']})",
            INCUMBENT_SOURCE=program_source_text(p["best"], 30000), RECENT_IDEAS_SUMMARY=_recent_ideas(ctx),
            RECENT_ATTEMPTS_SUMMARY=_recent_attempts(ctx),
            BEST_MANIFEST_SUMMARY=f"baseline score {fmt_score(inv['baseline']['score'])}; incumbent {inc['title']} "
                                  f"score {fmt_score(inc['score'])}; promotions so far: {len(inv.get('lineage', []))}",
            CONCLUSIONS=conclusions, MEMORY_SUMMARY=memory or "(empty)",
            HARNESS_RUBRIC_REQUIREMENTS=("- " + rubrics.HARNESS_RUBRIC_REQUIREMENTS) if harness_mode else
            "- Include at least one `metric` rubric (e.g. `combined_score > X`) and one `implementation` rubric; "
            "implementation rubrics should still carry `verification` source patterns, which the harness checks.")
        ideas, feedback = [], ""
        for attempt in range(max(1, int(ctx.cfg.get("max_idea_generation_attempts", 2)))):
            try:
                text = ctx.model.ask(render("idea", **base_prompt, RETRY_FEEDBACK=feedback), role="ideation")
            except UsageLimitError:
                raise
            except LLMError as exc:
                log(f"ideation call failed: {exc}")
                break
            data = extract_json(text)
            raw = (data or {}).get("ideas") if isinstance(data, dict) else None
            problems, ideas = [], []
            for i, idea in enumerate(raw or []):
                errs = rubrics.validate_idea(idea, harness_mode=True)
                if errs:
                    problems.append(f"idea {i + 1}: " + "; ".join(errs[:6]))
                else:
                    ideas.append(idea)
            if isinstance(data, dict):
                _update_conclusions(ctx, data.get("conclusions_update"), round_index)
            if len(ideas) >= n or (ideas and attempt >= 1):
                break
            feedback = ("\n# Retry feedback\nYour previous output was rejected by the harness validator:\n- "
                        + ("\n- ".join(problems) if problems else "no parseable JSON object with an `ideas` array")
                        + f"\nReturn the full JSON object again with exactly {n} valid ideas.")
        ideas = ideas[:n]
    for idea in ideas:
        append_jsonl(p["ideas"], {"round": round_index, **{k: idea.get(k) for k in ("idea_id", "title", "hypothesis")}})
        ctx.memory("idea", "idea", f"{idea.get('idea_id')}: {idea.get('title')}", evidence=str(idea.get("hypothesis"))[:400],
                   next_action="implement and evaluate", idea_id=idea.get("idea_id"),
                   rubrics=[{"id": r.get("id"), "type": r.get("type")} for r in idea.get("target_rubrics", [])])
    return ideas


def _update_conclusions(ctx: Context, update, round_index: int) -> None:
    p = _paths(ctx)
    if not isinstance(update, dict):
        return
    gate, text = update.get("gate"), str(update.get("text") or "").strip()
    reason = str(update.get("reason") or "")[:300]
    if gate == "updated" and text:
        words = len(text.split())
        if words > 300 or "\n\n" in text:
            gate, reason = "skipped", f"validation failed ({words} words or blank line)"
        else:
            p["conclusions"].write_text(text + "\n", encoding="utf-8")
    append_jsonl(p["conclusions_history"], {"round": round_index, "gate": gate, "trigger": update.get("trigger"),
                                            "reason": reason, "text": text if gate == "updated" else None})
    ctx.memory("conclusions", "campaign", f"gate={gate}; trigger={update.get('trigger')}; reason={reason}")


# ---------------------------------------------------------------------- attempts
def _mock_payload(ctx: Context, idea: dict) -> dict:
    name = idea.get("mock_program")
    if not name:
        return {}
    root = TASKS_DIR / ctx.task.name / "mock" / name
    if not root.is_dir():
        return {}
    return {"program_files": {path.relative_to(root).as_posix(): path.read_text(encoding="utf-8")
                              for path in tree_files(root)}}


def _attempt_jobs(ctx: Context, ideas: list[dict], first_cycle: int, agent_time: float) -> list[Job]:
    p = _paths(ctx)
    inc = ctx.state[INV]["incumbent"]
    jobs = []
    for i, idea in enumerate(ideas):
        cycle = first_cycle + i
        attempt_id = f"c{cycle:02d}_{slug(idea.get('title') or idea.get('idea_id'), 'idea', 40)}"
        idea["idea_id"] = idea.get("idea_id") or attempt_id
        spec = {"idea": idea, "harness_rubrics": rubrics.harness_rubrics(idea, inc["score"]),
                "incumbent_score": inc["score"], "max_evals": ctx.cfg["max_program_evals_per_attempt"],
                "evaluation_mode": ctx.cfg["evaluation_mode"], "agent_timeout": agent_time,
                "eval": {"timeout": ctx.eval_timeout, "split": "search"}, "evaluate": not ctx.dispatcher.gpu,
                "mock_llm": ctx.mock, "mock": _mock_payload(ctx, idea) if ctx.mock else None, "cycle": cycle}
        dest = p["attempt_dirs"] / attempt_id
        shutil.rmtree(dest, ignore_errors=True)
        dest.mkdir(parents=True)
        write_json(dest / "idea_bundle.json", idea)
        jobs.append(Job(attempt_id, "attempt", spec, {"task": ctx.task.dir, "base_program": p["best"]}, dest))
    return jobs


def _gpu_evaluate_attempts(ctx: Context, jobs: list[Job], results) -> None:
    """GPU tasks: workers return unevaluated candidates; the orchestrator evaluates them on GPU subagents."""
    items = [{"id": f"{r.id}_e1", "program_dir": r.out_dir / "program", "seed": 0, "split": "search",
              "out_dir": r.out_dir / "evals" / f"{r.id}_e1"}
             for r in results if (r.out_dir / "program").is_dir() and r.status == "completed"]
    records = {rec["id"]: rec for rec in ctx.dispatcher.evaluate_many(ctx.task.dir, items, ctx.eval_timeout)}
    for job, r in zip(jobs, results):
        rec = records.get(f"{r.id}_e1")
        if rec is None:
            continue
        status = rubrics.check(r.out_dir / "program", job.spec["harness_rubrics"], rec)
        r.summary["records"] = [rec]
        r.summary["rubric_status"] = {"attempt_id": r.id, "idea_id": job.spec["idea"].get("idea_id"), **status}
        write_json(r.out_dir / "rubric_status.json", r.summary["rubric_status"])


def run(ctx: Context, reserve_seconds: float) -> dict:
    p = _paths(ctx)
    inv = ctx.state.setdefault(INV, {})
    evaluate_baseline(ctx)
    max_cycles = int(ctx.cfg["max_idea_cycles"])
    width = max(1, int(ctx.cfg["workers"]))
    per_round = ctx.agent_timeout + ctx.eval_timeout * ctx.cfg["max_program_evals_per_attempt"] + 300
    stop_reason = "cycle budget reached"
    failures_in_a_row = 0
    while inv.get("cycles_done", 0) < max_cycles:
        ctx.check_handoff("investigation")
        round_budget = ctx.deadline.remaining() - reserve_seconds
        eval_part = ctx.eval_timeout * ctx.cfg["max_program_evals_per_attempt"] + 120
        if round_budget < 600:
            stop_reason = "time budget (reserved for later phases)"
            break
        agent_time = max(300.0, min(ctx.agent_timeout, round_budget - eval_part))
        round_index = inv.get("round", 0) + 1
        n = min(width, max_cycles - inv["cycles_done"])
        first_cycle = inv["cycles_done"] + 1
        log(f"investigation round {round_index}: generating {n} idea(s) (orchestrator, tier {ctx.model.tier or 'n/a'})")
        ideas = ideate(ctx, round_index, n, first_cycle)
        if not ideas:
            failures_in_a_row += 1
            ctx.memory("idea", "campaign", "idea generation produced no valid idea", next_action="retry next round")
            if failures_in_a_row >= 2:
                stop_reason = "idea generation failed twice in a row"
                break
            inv["round"] = round_index
            ctx.save_state()
            continue
        failures_in_a_row = 0
        jobs = _attempt_jobs(ctx, ideas, first_cycle, agent_time)
        log(f"round {round_index}: dispatching {len(jobs)} attempt(s) to workers (agent time {agent_time / 60:.0f} min)")
        results = ctx.dispatcher.run(jobs, timeout=min(per_round, agent_time + eval_part + 180))
        if ctx.dispatcher.gpu:
            _gpu_evaluate_attempts(ctx, jobs, results)
        promoted = _record_round(ctx, round_index, jobs, results)
        inv["round"] = round_index
        inv["cycles_done"] = first_cycle + len(jobs) - 1
        ctx.save_state()
        progress(0.05 + 0.55 * inv["cycles_done"] / max_cycles)
        if all(r.status == "usage_limit" for r in results):
            stop_reason = "worker plans hit their usage limits"
            break
        log(f"round {round_index} done: {'new incumbent ' + promoted if promoted else 'no promotion'}; "
            f"incumbent score {fmt_score(inv['incumbent']['score'])}")
    inv["stop_reason"] = stop_reason
    ctx.save_state()
    attempts = read_jsonl(p["attempts"])
    summary = {"cycles_done": inv.get("cycles_done", 0), "rounds": inv.get("round", 0), "stop_reason": stop_reason,
               "n_attempts": len(attempts), "n_scored": sum(1 for a in attempts if finite(a.get("score"))),
               "n_correct": sum(1 for a in attempts if a.get("correct")),
               "n_promoted": sum(1 for a in attempts if a.get("promoted")),
               "baseline_score": inv["baseline"]["score"], "best_score": inv["incumbent"]["score"],
               "best_source": inv["incumbent"]["source"], "best_title": inv["incumbent"]["title"]}
    write_json(p["root"] / "summary.json", summary)
    if summary["n_attempts"] == 0:
        raise PhaseDegraded(f"no attempt completed ({stop_reason})")
    return summary


def _record_round(ctx: Context, round_index: int, jobs: list[Job], results) -> str | None:
    p = _paths(ctx)
    inv = ctx.state[INV]
    inc_score = inv["incumbent"]["score"]
    candidates, rows = [], []
    for job, r in zip(jobs, results):
        rec = (r.summary.get("records") or [{}])[-1] if r.summary.get("records") else {}
        rs = r.summary.get("rubric_status") or {}
        score = rec.get("combined_score")
        passed = bool(rs.get("overall_pass")) and finite(score) and float(score) > float(inc_score)
        row = {"attempt_id": r.id, "round": round_index, "cycle": job.spec["cycle"],
               "idea_id": job.spec["idea"].get("idea_id"), "title": job.spec["idea"].get("title"),
               "status": r.status, "where": r.where, "score": score, "correct": bool(rec.get("correct")),
               "failure": rec.get("failure") or (r.error if r.status != "completed" else None),
               "overall_pass": bool(rs.get("overall_pass")), "implementation_verified": rs.get("implementation_verified"),
               "rubrics": rs.get("rubrics"), "n_evaluations": len(r.summary.get("records") or []),
               "evaluation_mode": r.summary.get("evaluation_mode"), "incumbent_score_at_start": inc_score,
               "agent_note": read_text(r.out_dir / "agent_summary.md", 600).strip(), "usage": r.usage,
               "promoted": False}
        if passed:
            candidates.append((float(score), row, r))
        rows.append(row)
        ctx.memory("evaluate", "attempt",
                   f"{r.id}: score={fmt_score(score)} correct={row['correct']} overall_pass={row['overall_pass']}",
                   evidence="; ".join(f"{x['id']}={'pass' if x['pass'] else 'fail'}" for x in (rs.get("rubrics") or [])),
                   next_action="promote" if passed else "keep incumbent", attempt_id=r.id,
                   idea_id=row["idea_id"], program_id="program_1", metrics={"combined_score": score, "correct": row["correct"]})
    winner = None
    if candidates:
        score, row, r = max(candidates, key=lambda c: c[0])
        shutil.rmtree(p["best"], ignore_errors=True)
        copy_tree(r.out_dir / "program", p["best"], exclude_artifacts=True)
        inv["incumbent"] = {"score": score, "source": "attempt", "attempt_id": r.id, "idea_id": row["idea_id"],
                            "title": row["title"]}
        inv.setdefault("lineage", []).append({"attempt_id": r.id, "title": row["title"], "score": score,
                                              "round": round_index, "previous_score": inc_score})
        row["promoted"] = True
        winner = r.id
        _write_manifest(ctx)
    for row in rows:
        append_jsonl(p["attempts"], row)
    return winner
