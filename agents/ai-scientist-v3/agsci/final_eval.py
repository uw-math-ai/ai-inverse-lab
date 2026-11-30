"""Sealed final evaluation (AI-Scientist-v3 ``final_evaluation``): once-only and harness-owned.

The search winner and the original baseline are evaluated on the task's held-out ``final`` split when the
task contract declares one (``AGSCI_EVAL_SPLIT=final``), otherwise on fresh replication seeds of the search
split. No agent sees these results before they are sealed. The winner *qualifies* when every final run is
correct and its mean score is higher than the baseline's.
"""
from __future__ import annotations

import shutil

from . import evalcore, stats
from .state import Context, PhaseDegraded
from .util import fmt_score, log, now_iso, read_json, write_json

FINAL = "final_evaluation"


def run(ctx: Context) -> dict:
    root = ctx.run_dir / FINAL
    sealed = root / "summary.json"
    inv = ctx.state["investigation"]
    previous = read_json(sealed) if sealed.exists() else None
    if previous and ((previous.get("winner") or {}).get("attempt_id") == inv["incumbent"].get("attempt_id")):
        # once-only per program: a resumed run reuses the sealed result and never re-evaluates it
        log("final evaluation already sealed for this winner; reusing it")
        return previous
    if previous:
        shutil.move(str(root), str(ctx.run_dir / f"final_evaluation_superseded_{previous.get('sealed_at', 'old').replace(':', '')}"))
        log("a new winner was found after the previous seal; the old seal is kept as superseded")
    best = ctx.run_dir / "investigation" / "best_program"
    n = max(1, int(ctx.cfg["final_seeds"]))
    if ctx.task.final_split:
        split, seeds = "final", list(range(n))
    else:
        split, seeds = "search", [100 + i for i in range(n)]
    programs = [("baseline", ctx.task.baseline_dir)]
    no_winner = inv["incumbent"]["source"] == "baseline"
    if not no_winner:
        programs.insert(0, ("best", best))
    items = [{"id": f"{label}_s{s}", "program_dir": prog, "seed": s, "split": split, "out_dir": root / label / f"s{s}"}
             for label, prog in programs for s in seeds]
    log(f"final evaluation: {len(items)} sealed run(s) on split '{split}' seeds {seeds}")
    records = ctx.dispatcher.evaluate_many(ctx.task.dir, items, ctx.eval_timeout)
    by = {label: [r for i, r in zip(items, records) if i["id"].startswith(label + "_")] for label, _ in programs}
    summaries = {label: evalcore.summarize(recs) for label, recs in by.items()}
    for label, summ in summaries.items():
        summ["per_seed"] = {str(r.get("seed")): r.get("combined_score") for r in by[label]}
        summ["public_means"] = _public_means(root / label, seeds)
    if not summaries["baseline"]["n"]:
        raise PhaseDegraded("the baseline failed every final evaluation run")
    result = {"sealed_at": now_iso(), "split": split, "seeds": seeds, "programs": summaries,
              "winner": None if no_winner else inv["incumbent"], "outcome": "no_winner" if no_winner else None,
              "qualified": False, "comparison": None}
    if not no_winner:
        b, base = summaries["best"], summaries["baseline"]
        paired = [s for s in seeds if summaries["best"]["per_seed"].get(str(s)) is not None
                  and summaries["baseline"]["per_seed"].get(str(s)) is not None]
        comp = stats.compare([b["per_seed"][str(s)] for s in paired], [base["per_seed"][str(s)] for s in paired],
                             paired=True)
        qualified = bool(b["all_correct"] and b["mean"] is not None and base["mean"] is not None and b["mean"] > base["mean"])
        result.update(qualified=qualified, outcome="qualified" if qualified else "not_qualified", comparison=comp,
                      reason=None if qualified else ("winner failed at least one final run" if not b["all_correct"]
                                                     else "winner's final mean does not exceed the baseline's"))
        log(f"final: best {fmt_score(b['mean'])} vs baseline {fmt_score(base['mean'])} -> {result['outcome']}")
    else:
        log(f"final: no search winner; baseline {fmt_score(summaries['baseline']['mean'])}")
    write_json(sealed, result)
    return result


def _public_means(label_root, seeds) -> dict:
    """Mean over final runs of the evaluator's numeric public metrics (one nesting level)."""
    acc: dict[str, list[float]] = {}
    for s in seeds:
        metrics = read_json(label_root / f"s{s}" / "metrics.json", {}) or {}
        public = metrics.get("public") if isinstance(metrics.get("public"), dict) else {}
        for key, value in public.items():
            if isinstance(value, dict):
                for k2, v2 in value.items():
                    if isinstance(v2, (int, float)) and not isinstance(v2, bool):
                        acc.setdefault(f"{key}.{k2}", []).append(float(v2))
            elif isinstance(value, (int, float)) and not isinstance(value, bool):
                acc.setdefault(key, []).append(float(value))
    return {k: sum(v) / len(v) for k, v in acc.items() if v}
