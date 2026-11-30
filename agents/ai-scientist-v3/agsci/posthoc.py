"""Post-hoc analysis phase (AI-Scientist-v3 ``posthoc``): artifact-only analyses for the paper.

Stages a bounded evidence bundle (best/baseline source, sealed final-evaluation outputs, the search history
and the ablation table), lets the orchestrator propose and filter analyses, and runs each accepted one in a
worker. The harness re-runs every analysis script on a clean copy and keeps only analyses whose manifest
validates and whose key numbers reproduce.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from .llm import LLMError, UsageLimitError, extract_json
from .prompts import render
from .state import Context, PhaseDegraded
from .util import copy_tree, log, read_json, read_jsonl, slug, tree_files, write_json
from .workers import Job

POST = "posthoc"
EVIDENCE_FILES = ("metrics.json", "correct.json", "evaluation_evidence.json", "evaluation_record.json")
MAX_EVIDENCE_FILE = 2 * 1024 * 1024


def stage_evidence(ctx: Context, dest: Path) -> dict:
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    run = ctx.run_dir
    copy_tree(run / "investigation" / "best_program", dest / "best_program", exclude_artifacts=True)
    copy_tree(ctx.task.baseline_dir, dest / "baseline_program", exclude_artifacts=True)
    shutil.copyfile(ctx.task.dir / "task.md", dest / "task.md")
    final_root = run / "final_evaluation"
    for path in tree_files(final_root):
        rel = path.relative_to(final_root)
        if (path.name in EVIDENCE_FILES or path.suffix in (".npz", ".npy", ".csv")) and path.stat().st_size <= MAX_EVIDENCE_FILE:
            (dest / "final_evaluation" / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dest / "final_evaluation" / rel)
    keep = ("attempt_id", "round", "cycle", "title", "score", "correct", "failure", "overall_pass", "promoted",
            "incumbent_score_at_start")
    attempts = [{k: a.get(k) for k in keep} for a in read_jsonl(run / "investigation" / "attempts.jsonl")]
    write_json(dest / "search" / "attempts.json", attempts)
    for name in ("summary.json", "ablation_table.csv"):
        if (run / "ablations" / name).exists():
            (dest / "ablations").mkdir(parents=True, exist_ok=True)
            shutil.copyfile(run / "ablations" / name, dest / "ablations" / name)
    files = [{"path": "evidence/" + p.relative_to(dest).as_posix(), "bytes": p.stat().st_size} for p in tree_files(dest)]
    manifest = {"note": "paths are relative to the analysis workspace root", "files": files}
    write_json(dest / "manifest.json", manifest)
    return manifest


def run(ctx: Context) -> dict:
    root = ctx.run_dir / POST
    root.mkdir(parents=True, exist_ok=True)
    evidence = ctx.work / "posthoc_evidence"
    manifest = stage_evidence(ctx, evidence)
    final = read_json(ctx.run_dir / "final_evaluation" / "summary.json", {}) or {}
    results_json = {"investigation": read_json(ctx.run_dir / "investigation" / "summary.json", {}),
                    "final_evaluation": {k: final.get(k) for k in ("split", "seeds", "outcome", "qualified", "comparison")},
                    "final_means": {k: v.get("mean") for k, v in (final.get("programs") or {}).items()},
                    "ablations": [{k: r.get(k) for k in ("variant_id", "kind", "title", "mean", "std", "n")}
                                  for r in (read_json(ctx.run_dir / "ablations" / "summary.json", {}) or {}).get("rows", [])]}
    max_analyses = int(ctx.cfg["max_posthoc_analyses"])
    analyses = _propose(ctx, manifest, results_json, max_analyses)
    write_json(root / "selected_analyses.json", analyses)
    if not analyses:
        info = {"status": "completed", "valid": [], "note": "no analyses accepted"}
        write_json(root / "summary.json", info)
        shutil.rmtree(evidence, ignore_errors=True)
        return info
    jobs = [Job(f"posthoc_{slug(a['id'])}", "posthoc",
                {"analysis": a, "max_attempts": 2, "agent_timeout": ctx.agent_timeout, "mock_llm": ctx.mock},
                {"evidence": evidence}, root / "analyses" / slug(a["id"])) for a in analyses]
    log(f"posthoc: running {len(jobs)} analysis job(s)")
    results = ctx.dispatcher.run(jobs, timeout=ctx.agent_timeout * 2 + 1200)
    shutil.rmtree(evidence, ignore_errors=True)
    valid, rows = [], []
    for a, r in zip(analyses, results):
        s = r.summary
        row = {"id": a["id"], "title": a.get("title"), "family": a.get("family"), "valid": bool(s.get("valid")),
               "errors": s.get("errors"), "status": r.status, "worker": r.where}
        rows.append(row)
        if s.get("valid"):
            m = s.get("manifest") or {}
            valid.append({"id": a["id"], "title": a.get("title"), "family": a.get("family"), "claim": m.get("claim"),
                          "summary": m.get("summary"), "key_numbers": m.get("key_numbers") or {},
                          "summary_md": s.get("summary_md"), "outputs": m.get("outputs") or [],
                          "workspace": f"posthoc/analyses/{slug(a['id'])}/workspace"})
    info = {"status": "completed", "analyses": rows, "valid": valid}
    write_json(root / "summary.json", info)
    if not valid and analyses:
        log("posthoc: no analysis validated")
    return info


def _propose(ctx: Context, manifest: dict, results_json: dict, max_analyses: int) -> list[dict]:
    if ctx.mock:
        return [{"id": "score_by_family", "title": "Final score by instance family", "family": "error_decomposition",
                 "hypothesis": "Gains differ across problem families", "requires_retrain": False,
                 "implementation_plan": ["read evaluation_evidence.json", "average by family"],
                 "expected_outputs": ["results/family_scores.json"]}][:max_analyses]
    try:
        data = extract_json(ctx.model.ask(render("posthoc_generate", TASK_MD=ctx.task.md, EVIDENCE_MANIFEST=manifest,
                                                 RESULTS_JSON=results_json, MAX_ANALYSES=max_analyses),
                                          role="posthoc_generate"))
        cands = [a for a in ((data or {}).get("analyses") or []) if isinstance(a, dict) and a.get("id")
                 and not a.get("requires_retrain")]
        if not cands:
            return []
        sel = extract_json(ctx.model.ask(render("posthoc_select", TASK_MD=ctx.task.md, CANDIDATES_JSON=cands,
                                                MAX_ANALYSES=max_analyses), role="posthoc_select"))
    except UsageLimitError:
        raise
    except LLMError as exc:
        raise PhaseDegraded(f"posthoc proposal failed: {exc}") from None
    accepted = {d.get("id") for d in ((sel or {}).get("decisions") or []) if isinstance(d, dict) and d.get("accepted")}
    return [a for a in cands if a["id"] in accepted][:max_analyses]
