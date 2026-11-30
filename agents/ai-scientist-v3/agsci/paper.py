"""Paper phase (AI-Scientist-v3 ``paper``): grounded LaTeX manuscript, validation, review and revision.

1. ``paper_data.json``: a registry of grounding sources (id -> value + description) built from the sealed
   results, plus context (search trajectory, ablations, final evaluation, post-hoc analyses).
2. Figures rendered by the harness (PDF for LaTeX, SVG preview) and references fetched from OpenAlex/arXiv.
3. The orchestrator (tier astra) writes ``paper_strategy.json``, ``paper.tex`` and ``claims_grounding.json``.
4. The harness validates structure, citations, cross-references, figures, pipeline vocabulary and numeric
   grounding; failures go back to the writer for repair.
5. ``paper_review_rounds`` rounds of independent review (fresh call, review-paper contract) and revision.
6. ``paper_overleaf.zip``: paper.tex, references.bib, author block, ICLR style files and figures. The runtime
   has no LaTeX compiler, so the PDF is compiled outside the platform (Overleaf or a local TeX install).
"""
from __future__ import annotations

import json
import re
import zipfile

from . import figures, references
from .llm import LLMError, UsageLimitError, extract_blocks, extract_json
from .prompts import render
from .state import Context, PhaseDegraded
from .util import (PROMPTS_DIR, TEMPLATES_DIR, finite, log, program_source_text, read_json, read_jsonl, read_text,
                   write_json)

PAPER = "paper"
AUTHOR_BLOCK = (r"\author{AI Scientist v3 automated research pipeline\thanks{This manuscript was generated "
                r"automatically by an AI system (a port of Sakana AI's AI-Scientist-v3 running on the UW Math AI Lab "
                r"Research Agent Workplace). It has not been peer reviewed; every number is traced to the run "
                r"artifacts in claims\_grounding.json.}}" + "\n")
REQUIRED_SECTIONS = ("introduction", "related work", "method", "results", "conclusion", "supplementary information")
FORBIDDEN_VISIBLE = ("combined_score", "combined\\_score", "rubric", "incumbent")
NUM_RE = re.compile(r"(?<![\w.\\])[-+]?\d+\.\d+(?![\w.])")


# ---------------------------------------------------------------------- grounding registry
class Registry:
    def __init__(self):
        self.sources: dict[str, dict] = {}

    def add(self, sid: str, value, description: str):
        if isinstance(value, bool) or value is None:
            if isinstance(value, bool):
                self.sources[sid] = {"value": value, "description": description}
            return
        if isinstance(value, (int, float)) and finite(value):
            self.sources[sid] = {"value": float(value) if isinstance(value, float) else value, "description": description}
        elif isinstance(value, str):
            self.sources[sid] = {"value": value, "description": description}

    def numbers(self) -> list[float]:
        out = []
        for s in self.sources.values():
            v = s["value"]
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                out += [float(v), abs(float(v))]
        return out


def build_paper_data(ctx: Context) -> dict:
    run = ctx.run_dir
    inv_state = ctx.state.get("investigation", {})
    inv = read_json(run / "investigation" / "summary.json", {}) or {}
    attempts = read_jsonl(run / "investigation" / "attempts.jsonl")
    abl = read_json(run / "ablations" / "summary.json", {}) or {}
    final = read_json(run / "final_evaluation" / "summary.json", {}) or {}
    post = read_json(run / "posthoc" / "summary.json", {}) or {}
    reg = Registry()
    reg.add("task.name", ctx.task.name, "task identifier")
    reg.add("search.n_configurations", len(attempts), "candidate configurations generated during the search")
    reg.add("search.n_scored", sum(1 for a in attempts if finite(a.get("score")) and a.get("correct")),
            "configurations that produced a valid score")
    reg.add("search.n_failed", sum(1 for a in attempts if not (finite(a.get("score")) and a.get("correct"))),
            "configurations that failed to run or were rejected by the evaluator")
    reg.add("search.n_improvements", sum(1 for a in attempts if a.get("promoted")), "accepted improvements")
    reg.add("search.n_rounds", inv.get("rounds"), "search rounds")
    base = (inv_state.get("baseline") or {}).get("score")
    best = (inv_state.get("incumbent") or {}).get("score")
    reg.add("search.baseline_score", base, "baseline score on the search split (seed 0)")
    reg.add("search.best_score", best, "best search-split score (seed 0)")
    if finite(base) and finite(best) and base:
        reg.add("search.best_minus_baseline", best - base, "search-split improvement (absolute)")
        reg.add("search.relative_improvement_pct", 100 * (best - base) / abs(base), "search-split improvement (%)")
    for label, summ in (final.get("programs") or {}).items():
        name = "found method" if label == "best" else "baseline"
        for key in ("mean", "std", "min", "max", "n", "n_failed"):
            reg.add(f"final.{label}.{key}", summ.get(key), f"{name}: {key} of the sealed final score")
        for seed, value in (summ.get("per_seed") or {}).items():
            reg.add(f"final.{label}.seed_{seed}", value, f"{name}: final score for seed {seed}")
        for key, value in (summ.get("public_means") or {}).items():
            reg.add(f"final.{label}.metric.{key}", value, f"{name}: evaluator metric {key}, mean over final runs")
    comp = final.get("comparison") or {}
    for key in ("delta", "ci_low", "ci_high", "p_value", "relative_change_pct"):
        reg.add(f"final.comparison.{key}", comp.get(key), f"found method minus baseline on the final split: {key} ({comp.get('test')})")
    reg.add("final.n_seeds", len(final.get("seeds") or []), "seeded final runs per method")
    reg.add("final.qualified", final.get("qualified"), "the found method qualified on the sealed final evaluation")
    reg.add("final.split", final.get("split"), "final evaluation split")
    reg.add("ablations.n_seeds", len(abl.get("seeds") or []), "replication seeds per ablation variant")
    for row in abl.get("rows") or []:
        vid = row["variant_id"]
        for key in ("mean", "std", "n", "n_failed"):
            reg.add(f"ablation.{vid}.{key}", row.get(key), f"{row.get('title')}: {key} over replication seeds")
        for key in ("delta", "ci_low", "ci_high", "p_value", "relative_change_pct"):
            reg.add(f"ablation.{vid}.vs_best.{key}", (row.get("vs_best") or {}).get(key),
                    f"{row.get('title')} minus the found method (paired over seeds): {key}")
    for a in post.get("valid") or []:
        for key, value in (a.get("key_numbers") or {}).items():
            reg.add(f"posthoc.{a['id']}.{key}", value, f"post-hoc analysis '{a.get('title')}': {key}")
    promoted = [a for a in attempts if a.get("promoted")]
    data = {
        "paper_profile": "standalone",
        "task_name": ctx.task.name,
        "grounding_sources": reg.sources,
        "search": {"n_configurations": len(attempts), "stop_reason": inv.get("stop_reason"),
                   "trajectory": [{"step": a.get("cycle"), "title": a.get("title"), "score": a.get("score"),
                                   "valid": bool(a.get("correct")), "accepted": a.get("promoted")} for a in attempts],
                   "accepted_improvements": [{"title": a.get("title"), "score": a.get("score"),
                                              "previous": a.get("incumbent_score_at_start")} for a in promoted]},
        "method_lineage": [_idea_card(run, a["attempt_id"]) for a in promoted],
        "final_evaluation": {k: final.get(k) for k in ("split", "seeds", "outcome", "qualified", "reason", "comparison")},
        "ablations": {"status": abl.get("status"), "reason": abl.get("reason"),
                      "rows": [{k: r.get(k) for k in ("variant_id", "kind", "title", "hypothesis", "target_components",
                                                      "mean", "std", "n", "n_failed")} for r in abl.get("rows") or []]},
        "posthoc_analyses": [{k: a.get(k) for k in ("id", "title", "family", "claim", "summary", "key_numbers")}
                             for a in post.get("valid") or []],
        "distilled_conclusions": read_text(run / "investigation" / "conclusions.md").strip(),
        "presentation_contract": "Do not surface internal field names (attempt, program, rubric, combined_score, "
                                 "incumbent, worker) in visible text.",
    }
    return data


def _idea_card(run, attempt_id: str) -> dict:
    idea = read_json(run / "investigation" / "attempts" / attempt_id / "idea_bundle.json", {}) or {}
    return {k: idea.get(k) for k in ("title", "hypothesis", "implementation_plan")}


# ---------------------------------------------------------------------- figures and references
def make_figures(ctx: Context, fig_dir) -> list[dict]:
    run = ctx.run_dir
    out = []
    attempts = read_jsonl(run / "investigation" / "attempts.jsonl")
    base = ctx.state["investigation"]["baseline"]["score"]
    if attempts:
        figures.search_trajectory(attempts, base, fig_dir / "fig_search")
        out.append({"path": "figures/fig_search.pdf", "shows": "Search-split score of every configuration evaluated "
                    "during the automated search, by search step, with the running best (orange line) and the "
                    "baseline (dashed). Hollow markers at the bottom are configurations that failed or were rejected."})
    abl = read_json(run / "ablations" / "summary.json", {}) or {}
    if abl.get("rows"):
        if figures.ablation_comparison(abl["rows"], fig_dir / "fig_ablations"):
            out.append({"path": "figures/fig_ablations.pdf", "shows": "Mean score over the ablation replication seeds "
                        "(bar: one standard deviation) for the found method, the original baseline and each variant; "
                        "the dashed line marks the found method's mean."})
    final = read_json(run / "final_evaluation" / "summary.json", {}) or {}
    if final.get("programs"):
        if figures.final_evaluation(final["programs"], fig_dir / "fig_final", {"best": "found method", "baseline": "baseline"},
                                   "Final score (held-out)" if final.get("split") == "final" else "Final score (fresh seeds)"):
            out.append({"path": "figures/fig_final.pdf", "shows": f"Sealed final evaluation on the '{final.get('split')}' "
                        "split: one dot per seeded run and the mean (black tick) for the baseline and the found method."})
    return out


def get_references(ctx: Context, root) -> list[dict]:
    cached = read_json(root / "references.json")
    if isinstance(cached, list):
        return cached
    if ctx.mock:
        write_json(root / "references.json", [])
        return []
    lineage = read_json(ctx.run_dir / "investigation" / "best_manifest.json", {}) or {}
    summary = "; ".join(f"{x['title']}" for x in lineage.get("lineage", [])) or "baseline method only"
    queries: list[str] = []
    try:
        data = extract_json(ctx.model.ask(render("reference_queries", TASK_MD=ctx.task.md, METHOD_SUMMARY=summary,
                                                 NUM_QUERIES=8), role="paper_references"))
        queries = [q["query"] for q in ((data or {}).get("queries") or []) if isinstance(q, dict) and q.get("query")][:10]
    except UsageLimitError:
        raise
    except LLMError as exc:
        log(f"reference query planning failed: {exc}")
    refs = references.search(queries, int(ctx.cfg["max_refs"])) if queries else []
    write_json(root / "reference_queries.json", queries)
    write_json(root / "references.json", refs)
    log(f"references: {len(refs)} works retrieved for {len(queries)} queries")
    return refs


# ---------------------------------------------------------------------- validation
def _strip_for_numbers(tex: str) -> str:
    tex = re.sub(r"(?<!\\)%.*", "", tex)
    tex = re.sub(r"\\(?:includegraphics|vspace|hspace|setlength|addtolength|resizebox|scalebox)\*?(\[[^\]]*\])?\{[^}]*\}(\{[^}]*\})?", " ", tex)
    tex = re.sub(r"\\(?:label|ref|autoref|cref|eqref|cite[pt]?|url|href|input|bibliography\w*|usepackage|documentclass)\*?(\[[^\]]*\])?\{[^}]*\}", " ", tex)
    tex = re.sub(r"\[[^\]]*\]", lambda m: " " if re.search(r"width|height|scale|angle", m.group(0)) else m.group(0), tex)
    tex = re.sub(r"\d*\.?\d+\s*\\(?:textwidth|linewidth|columnwidth|textheight)", " ", tex)
    tex = re.sub(r"\d*\.?\d+\s*(?:pt|cm|mm|in|em|ex)\b", " ", tex)
    tex = re.sub(r"\\begin\{tabular\}\{[^}]*\}", " ", tex)
    return tex


def _decimals(s: str) -> int:
    return len(s.split(".", 1)[1]) if "." in s else 0


def number_grounded(printed: str, numbers: list[float]) -> bool:
    try:
        value = float(printed)
    except ValueError:
        return True
    tol = 0.5 * 10 ** (-_decimals(printed)) * 1.000001 + 1e-12
    return any(abs(value - n) <= tol for n in numbers)


def validate(tex: str, claims, bib_keys: set[str], fig_paths: set[str], reg_numbers: list[float],
             sources: dict) -> dict:
    errors, warnings = [], []
    for needle, what in ((r"\documentclass", "\\documentclass"), (r"\begin{document}", "\\begin{document}"),
                         (r"\end{document}", "\\end{document}"), (r"\begin{abstract}", "an abstract"),
                         (r"\input{paper_authors.tex}", "\\input{paper_authors.tex} author block"),
                         (r"\appendix", "\\appendix before the Supplementary Information"),
                         (r"\bibliography{references}", "\\bibliography{references}")):
        if needle not in tex:
            errors.append(f"missing {what}")
    if re.search(r"\\author\s*\{", tex):
        errors.append("do not write \\author{...}; keep \\input{paper_authors.tex}")
    sections = [s.lower() for s in re.findall(r"\\section\*?\{([^}]*)\}", tex)]
    for req in REQUIRED_SECTIONS:
        if not any(req in s for s in sections):
            errors.append(f"missing section '{req}'")
    for env in set(re.findall(r"\\begin\{([^}]+)\}", tex)):
        b, e = tex.count(f"\\begin{{{env}}}"), tex.count(f"\\end{{{env}}}")
        if b != e:
            errors.append(f"unbalanced environment {env}: {b} begin vs {e} end")
    body = re.sub(r"(?<!\\)%.*", "", tex)
    if body.count("{") != body.count("}"):
        warnings.append(f"brace count differs ({body.count('{')} open vs {body.count('}')} close)")
    cited = {k.strip() for group in re.findall(r"\\cite[pt]?\*?(?:\[[^\]]*\])*\{([^}]*)\}", tex) for k in group.split(",")}
    for key in sorted(cited - bib_keys):
        errors.append(f"citation key not in references.bib: {key}")
    labels = set(re.findall(r"\\label\{([^}]*)\}", tex))
    for ref in sorted(set(re.findall(r"\\(?:ref|autoref|cref|eqref)\{([^}]*)\}", tex)) - labels):
        errors.append(f"\\ref without \\label: {ref}")
    for path in re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]*)\}", tex):
        if path not in fig_paths and path + ".pdf" not in fig_paths:
            errors.append(f"figure file does not exist: {path}")
    if re.search(r"\bTODO\b|Replace with|XXX|\?\?\?", tex):
        errors.append("placeholder text (TODO / 'Replace with' / XXX) left in the paper")
    visible = re.sub(r"\\(?:texttt|verb|label|ref|cite[pt]?)\{[^}]*\}", " ", body)
    for word in FORBIDDEN_VISIBLE:
        if word in visible.lower():
            errors.append(f"pipeline vocabulary '{word}' in visible text")
    ungrounded = sorted({n for n in NUM_RE.findall(_strip_for_numbers(body)) if not number_grounded(n, reg_numbers)})
    if ungrounded:
        errors.append(f"numbers not matching any grounding source at the printed precision: {ungrounded[:25]}")
    if not isinstance(claims, dict) or not isinstance(claims.get("claims"), list) or not claims["claims"]:
        errors.append("claims_grounding.json must be {\"claims\": [...]} with at least one claim")
    else:
        for i, c in enumerate(claims["claims"]):
            if not isinstance(c, dict) or not c.get("claim") or not c.get("source_ids"):
                errors.append(f"claim {i}: needs `claim` and non-empty `source_ids`")
                continue
            for sid in c.get("source_ids") or []:
                if sid not in sources:
                    errors.append(f"claim {i}: unknown source id {sid}")
            for v in c.get("values") or []:
                sid, printed = (v or {}).get("source_id"), str((v or {}).get("printed", ""))
                src = sources.get(sid, {}).get("value")
                if isinstance(src, (int, float)) and not isinstance(src, bool):
                    m = re.search(r"[-+]?\d*\.?\d+", printed)
                    if m and not number_grounded(m.group(0), [float(src), abs(float(src))]):
                        errors.append(f"claim {i}: printed {printed} does not match {sid}={src}")
            for key in c.get("citation_keys") or []:
                if key not in bib_keys:
                    errors.append(f"claim {i}: citation key {key} not in references.bib")
    words = len(re.sub(r"\\[a-zA-Z]+|[{}$]", " ", body).split())
    if words < 1500:
        warnings.append(f"paper is short ({words} words)")
    return {"errors": errors, "warnings": warnings, "stats": {"words": words, "citations": len(cited),
                                                             "figures": len(re.findall(r'\\includegraphics', tex)),
                                                             "claims": len((claims or {}).get("claims") or []) if isinstance(claims, dict) else 0}}


# ---------------------------------------------------------------------- writing
def _compact_data(data: dict) -> str:
    return json.dumps({k: v for k, v in data.items() if not k.startswith("_")}, indent=1, default=str)[:90000]


def _figures_text(figs: list[dict]) -> str:
    return "\n".join(f"- `{f['path']}`: {f['shows']}" for f in figs) or "(no figures)"


def _mock_paper(data: dict, figs: list[dict], refs: list[dict]) -> tuple[str, dict]:
    src = data["grounding_sources"]

    def v(sid, fmt="{:.4f}"):
        val = src.get(sid, {}).get("value")
        return fmt.format(val) if isinstance(val, (int, float)) and not isinstance(val, bool) else "n/a"

    fig_tex = "".join(f"\\begin{{figure}}[t]\\centering\\includegraphics[width=0.9\\linewidth]{{{f['path']}}}"
                      f"\\caption{{{f['shows'].replace('%', ' percent').replace('_', ' ')}}}\\label{{fig:{i}}}\\end{{figure}}\n"
                      for i, f in enumerate(figs))
    refs_text = " ".join(f"\\citep{{{r['key']}}}" for r in refs[:3])
    lines = [r"\documentclass{article}", r"\usepackage{paper,times}", r"\usepackage{hyperref}", r"\usepackage{url}",
             r"\usepackage{graphicx}", r"\usepackage{booktabs}", r"\usepackage{amsmath,amssymb}", r"\iclrfinalcopy",
             r"\title{Offline Smoke-Test Report for an Automated Research Pipeline}", r"\input{paper_authors.tex}",
             r"\begin{document}", r"\maketitle", r"\begin{abstract}",
             f"This offline smoke-test manuscript is generated from a template without any model calls. The search "
             f"split score moved from {v('search.baseline_score')} to {v('search.best_score')}.", r"\end{abstract}",
             r"\section{Introduction}", f"Template introduction. {refs_text}",
             r"\section{Related Work}", "Template related work.", r"\section{Method}", "Template method.",
             r"\section{Experimental Setup}", "Template setup.", r"\section{Results}",
             f"On the sealed final evaluation the found method scored {v('final.best.mean')} on average against "
             f"{v('final.baseline.mean')} for the baseline (see Figure~\\ref{{fig:0}}).", fig_tex,
             r"\section{Limitations}", "Template limitations.", r"\section{Conclusion}", "Template conclusion.",
             r"\clearpage", r"\bibliography{references}", r"\bibliographystyle{paper}", r"\clearpage", r"\appendix",
             r"\section{Supplementary Information}", "Template supplementary information.", r"\end{document}"]
    claims = {"claims": [{"claim": "search improvement", "source_ids": ["search.baseline_score", "search.best_score"],
                          "values": [{"source_id": "search.baseline_score", "printed": v("search.baseline_score")},
                                     {"source_id": "search.best_score", "printed": v("search.best_score")}]}]}
    return "\n".join(lines) + "\n", claims


def run(ctx: Context) -> dict:
    root = ctx.run_dir / PAPER
    fig_dir = root / "figures"
    root.mkdir(parents=True, exist_ok=True)
    data = build_paper_data(ctx)
    write_json(root / "paper_data.json", data)
    figs = make_figures(ctx, fig_dir)
    refs = get_references(ctx, root)
    (root / "references.bib").write_text(references.bibtex(refs) if refs else "% no references retrieved\n", encoding="utf-8")
    (root / "paper_authors.tex").write_text(AUTHOR_BLOCK, encoding="utf-8")
    bib_keys = {r["key"] for r in refs}
    fig_paths = {f["path"] for f in figs}
    sources = data["grounding_sources"]
    numbers = _numbers_of(sources)
    ref_list = [{"key": r["key"], "title": r["title"], "authors": r["authors"][:4], "year": r["year"],
                 "venue": r.get("venue"), "abstract": (r.get("abstract") or "")[:300]} for r in refs]
    best_src = program_source_text(ctx.run_dir / "investigation" / "best_program", 30000)
    posthoc_text = "\n\n".join(f"## {a['title']} (`{a['id']}`)\nClaim: {a.get('claim')}\n{(a.get('summary_md') or '')[:2500]}"
                               for a in (read_json(ctx.run_dir / "posthoc" / "summary.json", {}) or {}).get("valid", [])) \
        or "(no validated post-hoc analyses)"
    history = []

    def save(tex: str, claims, tag: str):
        (root / "paper.tex").write_text(tex, encoding="utf-8")
        write_json(root / "claims_grounding.json", claims if isinstance(claims, dict) else {"claims": []})
        report = validate(tex, claims, bib_keys, fig_paths, numbers, sources)
        report["stage"] = tag
        history.append({"stage": tag, "errors": len(report["errors"]), "warnings": len(report["warnings"])})
        write_json(root / "validation_report.json", report)
        return report

    if ctx.mock:
        tex, claims = _mock_paper(data, figs, refs)
        report = save(tex, claims, "draft")
        reviews = []
    else:
        try:
            text = ctx.model.ask(render(
                "paper_write", TASK_MD=ctx.task.md, PAPER_DATA=_compact_data(data), BEST_SOURCE=best_src,
                POSTHOC_SUMMARY=posthoc_text, FIGURES=_figures_text(figs), REFERENCES=ref_list,
                MIN_REFS=min(int(ctx.cfg["min_refs"]), len(refs)), PAPER_INSTRUCTIONS=ctx.cfg.get("paper_instructions") or "(none)",
                WRITING_STYLE=read_text(PROMPTS_DIR / "writing_style.md")), role="paper_write", timeout=3600)
        except UsageLimitError:
            raise
        except LLMError as exc:
            raise PhaseDegraded(f"paper writing failed: {exc}") from None
        blocks = extract_blocks(text)
        if "paper.tex" not in blocks:
            raise PhaseDegraded("the writer returned no paper.tex block")
        if blocks.get("paper_strategy.json"):
            write_json(root / "paper_strategy.json", extract_json(blocks["paper_strategy.json"]) or {})
        report = save(blocks["paper.tex"], extract_json(blocks.get("claims_grounding.json", "")) or {}, "draft")
        report = _repair_loop(ctx, root, data, figs, bib_keys, report, save)
        reviews = []
        for rnd in range(1, int(ctx.cfg["paper_review_rounds"]) + 1):
            if not ctx.deadline.has(900):
                log("paper: skipping further review rounds (time budget)")
                break
            review = _review(ctx, root, data, report)
            if review is None:
                break
            reviews.append(review)
            write_json(root / f"paper_review_round{rnd}.json", review)
            if review.get("status") == "pass" and not report["errors"]:
                break
            report = _revise(ctx, root, data, figs, bib_keys, report, review, save, f"revision{rnd}")
            report = _repair_loop(ctx, root, data, figs, bib_keys, report, save)
        if reviews:
            write_json(root / "paper_review.json", reviews[-1])
    write_json(root / "validation_history.json", history)
    package(root, figs)
    info = {"status": "completed", "validation_errors": len(report["errors"]), "validation_warnings": len(report["warnings"]),
            "validated": not report["errors"], "n_references": len(refs), "n_figures": len(figs),
            "review_rounds": len(reviews), "final_review_status": reviews[-1].get("status") if reviews else None,
            "review_score": (reviews[-1].get("score") or {}) if reviews else None, "stats": report.get("stats")}
    write_json(root / "summary.json", info)
    return info


def _repair_loop(ctx, root, data, figs, bib_keys, report, save):
    for i in range(int(ctx.cfg["paper_max_repair_rounds"])):
        if not report["errors"] or not ctx.deadline.has(600):
            break
        log(f"paper: repairing {len(report['errors'])} validation error(s) (round {i + 1})")
        report = _revise(ctx, root, data, figs, bib_keys, report, {"note": "validation repair only"}, save, f"repair{i + 1}")
    return report


def _revise(ctx, root, data, figs, bib_keys, report, review, save, tag):
    try:
        text = ctx.model.ask(render("paper_revise", VALIDATION_ERRORS=report["errors"], REVIEW=review,
                                    PAPER_DATA=_compact_data(data), REFERENCE_KEYS=", ".join(sorted(bib_keys)) or "(none)",
                                    FIGURES=_figures_text(figs), PAPER_TEX=read_text(root / "paper.tex"),
                                    CLAIMS=read_json(root / "claims_grounding.json", {})), role="paper_revise", timeout=3600)
    except UsageLimitError:
        raise
    except LLMError as exc:
        log(f"paper revision failed: {exc}")
        return report
    blocks = extract_blocks(text)
    if "paper.tex" not in blocks:
        log("paper revision returned no paper.tex block; keeping the previous draft")
        return report
    claims = extract_json(blocks.get("claims_grounding.json", "")) or read_json(root / "claims_grounding.json", {})
    new = validate(blocks["paper.tex"], claims, bib_keys, {f["path"] for f in figs},
                   _numbers_of(data["grounding_sources"]), data["grounding_sources"])
    if len(new["errors"]) > len(report["errors"]) and review.get("note"):
        log("paper repair increased validation errors; keeping the previous draft")
        return report
    return save(blocks["paper.tex"], claims, tag)


def _numbers_of(sources: dict) -> list[float]:
    reg = Registry()
    reg.sources = sources
    return reg.numbers()



def _review(ctx, root, data, report) -> dict | None:
    try:
        review = extract_json(ctx.model.ask(render(
            "paper_review", PAPER_DATA=_compact_data(data), VALIDATION_REPORT=report,
            CLAIMS=read_json(root / "claims_grounding.json", {}), PAPER_TEX=read_text(root / "paper.tex")),
            role="paper_review", timeout=2400))
    except UsageLimitError:
        raise
    except LLMError as exc:
        log(f"paper review failed: {exc}")
        return None
    if not isinstance(review, dict) or review.get("status") not in ("pass", "revise"):
        log("paper review did not follow the output contract; skipping")
        return None
    return review


def package(root, figs: list[dict]) -> None:
    with zipfile.ZipFile(root / "paper_overleaf.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for name in ("paper.tex", "references.bib", "paper_authors.tex"):
            if (root / name).exists():
                z.write(root / name, name)
        for name in ("paper.sty", "paper.bst"):
            z.write(TEMPLATES_DIR / "iclr" / name, name)
        for f in figs:
            if (root / f["path"]).exists():
                z.write(root / f["path"], f["path"])
        z.writestr("README.txt", "Upload this zip to Overleaf (New project > Upload project) or run\n"
                                 "  pdflatex paper && bibtex paper && pdflatex paper && pdflatex paper\n"
                                 "The ICLR style files are included as paper.sty / paper.bst.\n")
