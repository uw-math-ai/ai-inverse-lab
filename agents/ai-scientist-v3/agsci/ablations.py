"""Ablations phase (AI-Scientist-v3 variants pipeline, condensed to: extract -> generate -> select ->
implement -> execute with replications -> aggregate).

The orchestrator (tier astra) proposes and, in a separate review call, filters baselines and ablations of
the innovations in the best program. Workers (tier sol) implement each accepted variant; every variant and
both controls (best program, original baseline) are evaluated on the same fresh replication seeds, so the
comparisons are paired.
"""
from __future__ import annotations

import csv
import threading

from . import evalcore, stats
from .llm import LLMError, UsageLimitError, extract_json
from .prompts import render
from .state import Context, PhaseDegraded
from .util import fmt_score, log, program_diff, slug, write_json
from .workers import Job

ABL = "ablations"


def run(ctx: Context) -> dict:
    root = ctx.run_dir / ABL
    root.mkdir(parents=True, exist_ok=True)
    inv = ctx.state["investigation"]
    best = ctx.run_dir / "investigation" / "best_program"
    if inv["incumbent"]["source"] == "baseline":
        info = {"status": "skipped", "reason": "no candidate beat the baseline, so there are no innovations to ablate"}
        write_json(root / "summary.json", info)
        return info
    diff = program_diff(ctx.task.baseline_dir, best)
    write_json(root / "extraction.json", {"best": inv["incumbent"], "lineage": inv.get("lineage", []),
                                          "diff_chars": len(diff)})
    (root / "best_vs_baseline.diff").write_text(diff, encoding="utf-8")
    max_variants = int(ctx.cfg["max_ablations"])
    candidates, decisions = _propose(ctx, diff, max_variants)
    write_json(root / "variant_bundle.json", {"candidates": candidates})
    write_json(root / "variant_selection.json", {"decisions": decisions})
    accepted_ids = [d["variant_id"] for d in decisions if d.get("accepted")]
    variants = [c for c in candidates if c.get("variant_id") in accepted_ids][:max_variants]
    seeds = list(range(1, int(ctx.cfg["num_replications"]) + 1))
    log(f"ablations: {len(variants)} accepted variant(s) of {len(candidates)} proposed; seeds {seeds}")

    controls: dict = {}
    control_items = [{"id": f"{label}_s{s}", "program_dir": prog, "seed": s, "split": "search",
                      "out_dir": root / "controls" / label / f"s{s}"}
                     for label, prog in (("best", best), ("baseline", ctx.task.baseline_dir)) for s in seeds]

    def eval_controls():
        controls["records"] = ctx.dispatcher.evaluate_many(ctx.task.dir, control_items, ctx.eval_timeout)

    jobs = []
    for v in variants:
        vid = slug(v["variant_id"], "variant")
        spec = {"variant": v, "seeds": seeds, "repair_rounds": 1, "agent_timeout": ctx.agent_timeout,
                "eval": {"timeout": ctx.eval_timeout, "split": "search"}, "evaluate": not ctx.dispatcher.gpu,
                "mock_llm": ctx.mock, "mock": {"edit": v.get("mock_edit")} if ctx.mock else None}
        jobs.append(Job(f"variant_{vid}", "variant", spec, {"task": ctx.task.dir, "base_program": best},
                        root / "variants" / vid))
    if ctx.dispatcher.gpu:
        results = ctx.dispatcher.run(jobs, timeout=ctx.agent_timeout + 900)
        items = list(control_items)
        for r in results:
            if (r.out_dir / "program").is_dir():
                items += [{"id": f"{r.id}_s{s}", "program_dir": r.out_dir / "program", "seed": s, "split": "search",
                           "out_dir": r.out_dir / "evals" / f"s{s}"} for s in seeds]
        recs = {x["id"]: x for x in ctx.dispatcher.evaluate_many(ctx.task.dir, items, ctx.eval_timeout)}
        controls["records"] = [recs[i["id"]] for i in control_items]
        for r in results:
            r.summary["records"] = [recs[f"{r.id}_s{s}"] for s in seeds if f"{r.id}_s{s}" in recs]
    else:
        thread = threading.Thread(target=eval_controls, daemon=True)
        thread.start()
        results = ctx.dispatcher.run(jobs, timeout=ctx.agent_timeout + ctx.eval_timeout * (len(seeds) + 2) + 900)
        thread.join()
    ctx.check_handoff("ablations")

    by_label = {"best": [], "baseline": []}
    for item, rec in zip(control_items, controls.get("records") or []):
        by_label[item["id"].rsplit("_s", 1)[0]].append(rec)
    rows = []
    best_scores = _scores_by_seed(by_label["best"], seeds)
    for label, recs in by_label.items():
        rows.append(_row(label, "control", label == "best" and inv["incumbent"]["title"] or "original baseline",
                         recs, seeds, best_scores, None))
    for v, r in zip(variants, results):
        recs = r.summary.get("records") or []
        row = _row(slug(v["variant_id"]), v.get("kind", "ablation"), v.get("title"), recs, seeds, best_scores, v)
        row["implemented"] = r.summary.get("implemented", False)
        row["status"] = r.status
        row["worker"] = r.where
        rows.append(row)
    if not by_label["best"] or not any(x.get("ok") for x in by_label["best"]):
        raise PhaseDegraded("controls could not be evaluated")
    write_json(root / "summary.json", {"status": "completed", "seeds": seeds, "rows": rows,
                                       "n_proposed": len(candidates), "n_accepted": len(variants)})
    with (root / "ablation_table.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["variant_id", "kind", "title", "n", "n_failed", "mean", "std", "delta_vs_best",
                         "ci_low", "ci_high", "p_value", "relative_change_pct"])
        for row in rows:
            c = row["vs_best"] or {}
            writer.writerow([row["variant_id"], row["kind"], row["title"], row["n"], row["n_failed"], row["mean"],
                             row["std"], c.get("delta"), c.get("ci_low"), c.get("ci_high"), c.get("p_value"),
                             c.get("relative_change_pct")])
    for row in rows:
        log(f"  {row['variant_id']:<34} mean={fmt_score(row['mean'])} n={row['n']}/{row['n_total']}")
    return {"status": "completed", "n_variants": len(variants), "rows": len(rows)}


def _scores_by_seed(records: list[dict], seeds: list[int]) -> dict:
    return {r.get("seed"): r["combined_score"] for r in records if r.get("ok") and r.get("correct")}


def _row(label, kind, title, records, seeds, best_by_seed, variant) -> dict:
    summ = evalcore.summarize(records)
    own = _scores_by_seed(records, seeds)
    common = [s for s in seeds if s in own and s in best_by_seed]
    vs_best = None
    if label != "best" and common:
        vs_best = stats.compare([own[s] for s in common], [best_by_seed[s] for s in common], paired=True)
    return {"variant_id": label, "kind": kind, "title": title, "n": summ["n"], "n_total": summ["n_total"],
            "n_failed": summ["n_failed"], "mean": summ["mean"], "std": summ["std"], "scores": summ["scores"],
            "per_seed": {str(s): own.get(s) for s in seeds}, "vs_best": vs_best,
            "hypothesis": (variant or {}).get("hypothesis"), "target_components": (variant or {}).get("target_components"),
            "failures": [r.get("failure") for r in records if r.get("failure")]}


def _propose(ctx: Context, diff: str, max_variants: int) -> tuple[list[dict], list[dict]]:
    if ctx.mock:
        cands = [dict(v, base_program="best") for v in (ctx.mock_spec.get("variants") or [])][:max_variants]
        return cands, [{"variant_id": c["variant_id"], "accepted": True, "reason": "offline mock"} for c in cands]
    inv = ctx.state["investigation"]
    lineage = "; ".join(f"{x['title']} ({fmt_score(x['previous_score'])} -> {fmt_score(x['score'])})"
                        for x in inv.get("lineage", []))
    try:
        data = extract_json(ctx.model.ask(render(
            "variant_generate", TASK_MD=ctx.task.md, PROGRAM_DIFF=diff or "(no textual difference)",
            BEST_SUMMARY=f"{inv['incumbent']['title']}, search score {fmt_score(inv['incumbent']['score'])}; "
                         f"baseline {fmt_score(inv['baseline']['score'])}; promotions: {lineage}",
            MAX_VARIANTS=max_variants), role="ablation_generate"))
    except UsageLimitError:
        raise
    except LLMError as exc:
        raise PhaseDegraded(f"variant generation failed: {exc}") from None
    cands = [c for c in ((data or {}).get("candidates") or []) if isinstance(c, dict) and c.get("variant_id")]
    if not cands:
        return [], []
    try:
        sel = extract_json(ctx.model.ask(render("variant_select", TASK_MD=ctx.task.md, PROGRAM_DIFF=diff,
                                                CANDIDATES_JSON=cands, MAX_VARIANTS=max_variants),
                                         role="ablation_select"))
        decisions = [d for d in ((sel or {}).get("decisions") or []) if isinstance(d, dict)]
    except UsageLimitError:
        raise
    except LLMError as exc:
        log(f"variant selection failed ({exc}); accepting none")
        decisions = []
    return cands, decisions
