"""Human-readable REPORT.md and machine-readable result.json for the run archive."""
from __future__ import annotations

from .state import PHASES, Context
from .util import fmt_score, read_json, read_jsonl


def build(ctx: Context, *, status: str, error: str | None = None) -> dict:
    run = ctx.run_dir
    inv_state = ctx.state.get("investigation", {})
    inv = read_json(run / "investigation" / "summary.json", {}) or {}
    attempts = read_jsonl(run / "investigation" / "attempts.jsonl")
    abl = read_json(run / "ablations" / "summary.json", {}) or {}
    final = read_json(run / "final_evaluation" / "summary.json", {}) or {}
    post = read_json(run / "posthoc" / "summary.json", {}) or {}
    paper = read_json(run / "paper" / "summary.json", {}) or {}
    usage = {"orchestrator": ctx.model.usage.as_dict(), "workers": getattr(ctx.dispatcher, "child_usage", {})}
    result = {
        "status": status, "error": error, "task": ctx.task.name if ctx.task else None,
        "orchestrator_model": ctx.model.describe(), "workers": ctx.dispatcher.describe() if ctx.dispatcher else None,
        "phases": ctx.state.get("phases", {}),
        "baseline_search_score": (inv_state.get("baseline") or {}).get("score"),
        "best_search_score": (inv_state.get("incumbent") or {}).get("score"),
        "best_method": inv_state.get("incumbent"), "investigation": inv,
        "final_evaluation": {k: final.get(k) for k in ("split", "seeds", "outcome", "qualified", "reason", "comparison")}
        | {"means": {k: v.get("mean") for k, v in (final.get("programs") or {}).items()}},
        "ablations": [{k: r.get(k) for k in ("variant_id", "kind", "title", "mean", "std", "n")} | {"vs_best": r.get("vs_best")}
                      for r in abl.get("rows") or []],
        "posthoc_valid": [a.get("id") for a in post.get("valid") or []],
        "paper": paper, "usage": usage, "elapsed_seconds": round(ctx.deadline.elapsed(), 1),
    }
    lines = [f"# AI Scientist v3 run: {result['task']}", "",
             f"Status: **{status}**" + (f" ({error})" if error else ""), "",
             f"- Orchestrator: {result['orchestrator_model']}",
             f"- Workers: {result['workers']}", f"- Wall time: {result['elapsed_seconds'] / 60:.1f} min", "",
             "## Phases", "", "| phase | status | note |", "|---|---|---|"]
    for ph in PHASES:
        info = ctx.state.get("phases", {}).get(ph) or {}
        lines.append(f"| {ph} | {info.get('status', 'not run')} | {str(info.get('note') or info.get('error') or '')[:160]} |")
    lines += ["", "## Investigation", "",
              f"Baseline search score {fmt_score(result['baseline_search_score'])}; best {fmt_score(result['best_search_score'])} "
              f"({(result['best_method'] or {}).get('title')}). Stop reason: {inv.get('stop_reason')}.", "",
              "| cycle | configuration | score | valid | rubrics pass | accepted | worker |", "|---|---|---|---|---|---|---|"]
    for a in attempts:
        lines.append(f"| {a.get('cycle')} | {str(a.get('title'))[:60]} | {fmt_score(a.get('score'))} | {a.get('correct')} | "
                     f"{a.get('overall_pass')} | {'yes' if a.get('promoted') else ''} | {a.get('where')} |")
    lines += ["", "## Final evaluation (sealed)", ""]
    if final:
        means = result["final_evaluation"]["means"]
        comp = final.get("comparison") or {}
        lines.append(f"Split `{final.get('split')}`, seeds {final.get('seeds')}: " +
                     ", ".join(f"{k} mean {fmt_score(v)}" for k, v in means.items()) +
                     f". Outcome: **{final.get('outcome')}**" +
                     (f"; delta {fmt_score(comp.get('delta'))} [{fmt_score(comp.get('ci_low'))}, {fmt_score(comp.get('ci_high'))}], "
                      f"p={fmt_score(comp.get('p_value'), 3)} ({comp.get('test')})" if comp.get("delta") is not None else ""))
    else:
        lines.append("Not run.")
    lines += ["", "## Ablations", ""]
    if abl.get("rows"):
        lines += ["| variant | kind | mean | std | n | delta vs best | p |", "|---|---|---|---|---|---|---|"]
        for r in abl["rows"]:
            vb = r.get("vs_best") or {}
            lines.append(f"| {str(r.get('title'))[:50]} | {r.get('kind')} | {fmt_score(r.get('mean'))} | {fmt_score(r.get('std'), 3)} | "
                         f"{r.get('n')}/{r.get('n_total')} | {fmt_score(vb.get('delta'), 4)} | {fmt_score(vb.get('p_value'), 3)} |")
    else:
        lines.append(abl.get("reason") or "Not run.")
    lines += ["", "## Post-hoc analyses", ""]
    for a in post.get("analyses") or []:
        lines.append(f"- {a.get('title')} (`{a.get('id')}`): {'valid' if a.get('valid') else 'invalid: ' + '; '.join((a.get('errors') or [])[:2])}")
    if not post.get("analyses"):
        lines.append(post.get("note") or "Not run.")
    lines += ["", "## Paper", ""]
    if paper:
        lines.append(f"`paper.tex` with {paper.get('n_figures')} figure(s) and {paper.get('n_references')} reference(s); "
                     f"harness validation {'passed' if paper.get('validated') else 'has ' + str(paper.get('validation_errors')) + ' open error(s)'}; "
                     f"review rounds {paper.get('review_rounds')} (last status {paper.get('final_review_status')}, "
                     f"score {(paper.get('review_score') or {}).get('value')}). Compile `paper_overleaf.zip` on Overleaf.")
    else:
        lines.append("Not written.")
    o, w = usage["orchestrator"], usage["workers"]
    lines += ["", "## Model usage", "",
              f"- Orchestrator: {o['calls']} calls, {o['tokens']:,} tokens, ${o['cost_usd']:.2f} reported",
              f"- Workers: {w.get('children', 0)} jobs, {w.get('tokens', 0):,} tokens, ${w.get('cost_usd', 0.0):.2f} reported",
              "", "Subscription connections report token counts; dollar amounts are provider-reported and may be 0.", "",
              "Full run tree (ideas, attempts, programs, evaluator outputs, memory, conclusions, ablations, post-hoc "
              "workspaces, paper sources) is in `run_archive.zip`.", ""]
    (ctx.out / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    return result
