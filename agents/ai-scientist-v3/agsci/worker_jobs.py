"""Worker-side jobs (plan tier sol): the hands-on coding work of AI-Scientist-v3.

A job folder (the parent's files, read-only in a subagent) holds ``job.json`` plus the folders the
job needs: ``task/`` (sealed task snapshot), ``base_program/`` (incumbent or best program),
``evidence/`` (post-hoc). Each mode writes into ``out_dir``:

    result_summary.json   status, evaluation records, rubric status, notes
    program.zip           the candidate program (attempt, variant)
    evals.zip             evaluator outputs per evaluation id (attempt, variant)
    workspace.zip         analysis workspace (posthoc) or drafted scaffold (draft)
    memory.md, agent_summary.md, diff.patch

Modes: ``attempt`` (investigation), ``variant`` (ablations), ``posthoc`` (analysis), ``draft`` (task drafting).
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

from . import evalcore, rubrics
from .llm import LLMError, Model, UsageLimitError
from .prompts import render
from .util import (AGENT_DIR, EVALUATOR_ARTIFACTS, copy_tree, finite, now_iso, program_diff, read_json, read_text,
                   tree_files, write_json, zip_dir)

AGENT_TIMEOUT_DEFAULT = 3000


def run_job(job_dir: Path, out_dir: Path, model: Model, work_root: Path) -> dict:
    job_dir, out_dir, work_root = Path(job_dir), Path(out_dir), Path(work_root)
    out_dir.mkdir(parents=True, exist_ok=True)
    job = read_json(job_dir / "job.json")
    if not isinstance(job, dict):
        raise RuntimeError("job.json missing: this worker is started by the ai-scientist-v3 orchestrator")
    ws = work_root / f"ws_{job['id']}"
    if ws.exists():
        shutil.rmtree(ws)
    ws.mkdir(parents=True)
    os.environ.setdefault("AGSCI_EVAL_SCRATCH", str(work_root / "evalscratch"))
    Path(os.environ["AGSCI_EVAL_SCRATCH"]).mkdir(parents=True, exist_ok=True)
    started = time.time()
    summary: dict = {"id": job["id"], "mode": job["mode"], "status": "failed", "started": now_iso(),
                     "model": model.describe()}
    try:
        handler = {"attempt": _attempt, "variant": _variant, "posthoc": _posthoc, "draft": _draft}[job["mode"]]
        summary.update(handler(job, job_dir, ws, out_dir, model))
    except UsageLimitError as exc:
        summary.update(status="usage_limit", error=str(exc))
    except LLMError as exc:
        summary.update(status="agent_failed", error=str(exc))
    except Exception as exc:  # noqa: BLE001 - recorded, the orchestrator decides
        summary.update(status="failed", error=f"{type(exc).__name__}: {exc}", traceback=traceback.format_exc()[-3000:])
    summary["seconds"] = round(time.time() - started, 1)
    summary["usage"] = model.usage.as_dict()
    write_json(out_dir / "result_summary.json", summary)
    shutil.rmtree(ws, ignore_errors=True)
    return summary


# ---------------------------------------------------------------------- helpers
def _strip_artifacts(program: Path) -> None:
    for name in EVALUATOR_ARTIFACTS:
        (program / name).unlink(missing_ok=True)
    shutil.rmtree(program / ".evaluation", ignore_errors=True)


def _entry_ok(program: Path) -> str | None:
    code_root, entry = evalcore.read_spec(program)
    if not (program / code_root / entry).is_file():
        return f"entrypoint {code_root}/{entry} missing"
    return None


def _evaluate(job: dict, task_dir: Path, program: Path, evals_root: Path, eval_id: str, seed: int = 0) -> dict:
    ev = job.get("eval", {})
    record = evalcore.evaluate(task_dir, program, evals_root / eval_id, seed=seed, split=ev.get("split", "search"),
                               timeout=float(ev.get("timeout", 900)))
    record["id"] = eval_id
    return record


def _agent_summary(out_dir: Path, text: str) -> None:
    (out_dir / "agent_summary.md").write_text((text or "").strip()[-20000:] + "\n", encoding="utf-8")


def _failure_context(record: dict, evals_root: Path) -> str:
    log = read_text(evals_root / record["id"] / "harness_stderr.log")[-3000:]
    out = read_text(evals_root / record["id"] / "harness_stdout.log")[-1500:]
    return (f"# Repair context\nThe previous version of this candidate failed the official evaluation: "
            f"failure=`{record.get('failure')}`, message=`{str(record.get('message') or '')[:600]}`.\n"
            f"Evaluator stderr tail:\n```\n{log}\n```\nEvaluator stdout tail:\n```\n{out}\n```\n"
            f"Fix the defect in place (same directory), keeping the idea and the candidate interface.")


def _mock_apply(program: Path, mock: dict | None, marker: str) -> list[str]:
    """Offline policy: apply a prepared program or find/replace edit, else add an inert marker line."""
    changed = []
    mock = mock or {}
    for rel, content in (mock.get("program_files") or {}).items():
        (program / rel).parent.mkdir(parents=True, exist_ok=True)
        (program / rel).write_text(content, encoding="utf-8")
        changed.append(rel)
    edit = mock.get("edit")
    if edit:
        path = program / edit["file"]
        text = read_text(path)
        if edit["find"] in text:
            path.write_text(text.replace(edit["find"], edit["replace"], 1), encoding="utf-8")
            changed.append(edit["file"])
    if not changed:
        code_root, entry = evalcore.read_spec(program)
        path = program / code_root / entry
        path.write_text(read_text(path).rstrip("\n") + f'\n\nAGSCI_MOCK_MARKER = "{marker}"\n', encoding="utf-8")
        changed.append(f"{code_root}/{entry}")
    return changed


def _write_program_outputs(out_dir: Path, program: Path, reference: Path, evals_root: Path) -> None:
    zip_dir(program, out_dir / "program.zip")
    if evals_root.exists():
        zip_dir(evals_root, out_dir / "evals.zip")
    (out_dir / "diff.patch").write_text(program_diff(reference, program), encoding="utf-8")


# ---------------------------------------------------------------------- attempt (investigation)
def _attempt(job: dict, job_dir: Path, ws: Path, out_dir: Path, model: Model) -> dict:
    task_dir = job_dir / "task"
    idea = job["idea"]
    rubric_set = job["harness_rubrics"]
    shutil.copyfile(task_dir / "task.md", ws / "task.md")
    copy_tree(job_dir / "base_program", ws / "program_0", exclude_artifacts=True)
    copy_tree(ws / "program_0", ws / "program_1")
    write_json(ws / "idea_bundle.json", idea)
    write_json(ws / "target_rubrics.json", idea.get("target_rubrics", []))
    (ws / "memory.md").write_text("# Memory Log\n## Context\n" f"- attempt {job['id']} idea {idea.get('idea_id')}\n"
                                  "## Idea Discoveries\n## Program Evaluations\n## Failures / Regressions\n"
                                  "## Next Hypotheses\n", encoding="utf-8")
    evals_root = ws / "_evals"
    mode = job.get("evaluation_mode", "harness")
    if mode == "agent" and (model.mock or not model.has_agent_cli):
        mode = "harness"  # file-protocol providers cannot run the evaluator themselves
    max_evals = max(1, int(job.get("max_evals", 1)))
    timeout = float(job.get("agent_timeout", AGENT_TIMEOUT_DEFAULT))
    common = dict(TASK_GOAL=read_text(task_dir / "task.md", 12000), ATTEMPT_ID=job["id"], IDEA_ID=idea.get("idea_id"),
                  IDEA_JSON=idea, RUBRICS_JSON=idea.get("target_rubrics", []),
                  EVAL_TIMEOUT=int(job.get("eval", {}).get("timeout", 900)), EXTRA_PACKAGES=job.get("extra_packages", ""))
    records: list[dict] = []
    notes: list[str] = []
    final_program = ws / "program_1"

    if mode == "agent":
        script = ws / "evaluate_candidate.sh"
        script.write_text(
            "#!/bin/sh\n# Official evaluation of program_<idx> (budgeted).\nset -e\n"
            f'exec "{sys.executable}" -s "{AGENT_DIR / "agsci" / "evalcore.py"}" single "{task_dir}" '
            f'"{ws}/program_$1" "{ws}/program_$1" --budget-file "{ws}/.eval_budget" --max {max_evals} '
            f'--timeout {int(job.get("eval", {}).get("timeout", 900))}\n', encoding="utf-8")
        prompt = render("attempt_agent", **common, MAX_EVALS=max_evals, INCUMBENT_SCORE=job.get("incumbent_score"))
        reply = model.run_agent(prompt, cwd=ws, role="attempt_agent", allow_shell=True,
                                write_roots=[ws], timeout=timeout)
        _agent_summary(out_dir, reply.text)
        choice = read_json(ws / "final_choice.json", {}) or {}
        candidates = sorted((p for p in ws.glob("program_*") if p.name != "program_0" and p.is_dir()),
                            key=lambda p: int(re.sub(r"\D", "", p.name) or 0))
        chosen = ws / str(choice.get("program_id", ""))
        if not (chosen.is_dir() and chosen.name.startswith("program_") and chosen.name != "program_0"):
            scored = [(read_json(p / "metrics.json", {}) or {}, p) for p in candidates]
            scored = [(m.get("combined_score"), p) for m, p in scored if finite(m.get("combined_score"))]
            chosen = max(scored, key=lambda x: x[0])[1] if scored else (candidates[-1] if candidates else ws / "program_1")
            notes.append("final_choice.json missing or invalid; harness chose the best agent-reported candidate")
        used = int(read_text(ws / ".eval_budget", default="0").strip() or 0)
        notes.append(f"agent used {used}/{max_evals} evaluations; harness confirms {chosen.name}")
        final_program = ws / "candidate_final"
        copy_tree(chosen, final_program, exclude_artifacts=True)
        _strip_artifacts(final_program)
        if job.get("evaluate", True):
            records.append(_evaluate(job, task_dir, final_program, evals_root, f"{job['id']}_confirm"))
    else:
        repair = ""
        for round_index in range(max_evals):
            if model.mock:
                changed = _mock_apply(final_program, job.get("mock"), idea.get("idea_id", "mock"))
                text = f"offline mock edit: {changed}"
            else:
                prompt = render("attempt_harness", **common, REPAIR_CONTEXT=repair)
                ctx = [ws / "task.md", ws / "idea_bundle.json", ws / "memory.md"] + tree_files(ws / "program_1")
                reply = model.run_agent(prompt, cwd=ws, role="attempt_edit", allow_shell=False,
                                        write_roots=[ws / "program_1", ws / "memory.md"], timeout=timeout,
                                        context_files=ctx)
                text = reply.text
            _agent_summary(out_dir, text)
            _strip_artifacts(final_program)
            for extra in ws.glob("program_*"):
                if extra.name not in ("program_0", "program_1"):
                    shutil.rmtree(extra, ignore_errors=True)
                    notes.append(f"removed unexpected {extra.name}")
            problem = _entry_ok(final_program)
            if problem:
                records.append({"id": f"{job['id']}_e{round_index + 1}", "ok": False, "correct": False,
                                "combined_score": None, "failure": "missing_entrypoint", "message": problem})
                break
            if not job.get("evaluate", True):
                break
            record = _evaluate(job, task_dir, final_program, evals_root, f"{job['id']}_e{round_index + 1}")
            records.append(record)
            if record.get("ok") and record.get("correct"):
                break
            if round_index + 1 < max_evals and not model.mock:
                repair = _failure_context(record, evals_root)
                notes.append(f"evaluation {round_index + 1} failed ({record.get('failure')}); repair round")
            else:
                break
    shutil.copyfile(ws / "memory.md", out_dir / "memory.md")
    _write_program_outputs(out_dir, final_program, ws / "program_0", evals_root)
    result = {"status": "completed", "evaluation_mode": mode, "records": records, "notes": notes,
              "evaluated": bool(records) and job.get("evaluate", True)}
    if records:
        status = rubrics.check(final_program, rubric_set, records[-1])
        result["rubric_status"] = {"attempt_id": job["id"], "idea_id": idea.get("idea_id"), **status}
        write_json(out_dir / "rubric_status.json", result["rubric_status"])
    return result


# ---------------------------------------------------------------------- variant (ablations)
def _variant(job: dict, job_dir: Path, ws: Path, out_dir: Path, model: Model) -> dict:
    task_dir = job_dir / "task"
    variant = job["variant"]
    shutil.copyfile(task_dir / "task.md", ws / "task.md")
    copy_tree(job_dir / "base_program", ws / "best_program", exclude_artifacts=True)
    copy_tree(ws / "best_program", ws / "variant")
    evals_root = ws / "_evals"
    seeds = [int(s) for s in job.get("seeds", [0])]
    repairs = int(job.get("repair_rounds", 1))
    records: list[dict] = []
    repair = ""
    text = ""
    for round_index in range(repairs + 1):
        if model.mock:
            changed = _mock_apply(ws / "variant", job.get("mock"), variant.get("variant_id", "variant"))
            text = f"offline mock variant edit: {changed}"
        else:
            prompt = render("variant_implement", TASK_GOAL=read_text(task_dir / "task.md", 12000), VARIANT_JSON=variant,
                            REPAIR_CONTEXT=repair, EXTRA_PACKAGES=job.get("extra_packages", ""))
            reply = model.run_agent(prompt, cwd=ws, role="variant_edit", allow_shell=False,
                                    write_roots=[ws / "variant"], timeout=float(job.get("agent_timeout", AGENT_TIMEOUT_DEFAULT)),
                                    context_files=[ws / "task.md"] + tree_files(ws / "variant"))
            text = reply.text
        _strip_artifacts(ws / "variant")
        if _entry_ok(ws / "variant") or not job.get("evaluate", True):
            break
        first = _evaluate(job, task_dir, ws / "variant", evals_root, f"{job['id']}_s{seeds[0]}_r{round_index}", seeds[0])
        if first.get("ok") and first.get("correct"):
            records = [first]
            break
        records = [first]
        if round_index < repairs and not model.mock:
            repair = _failure_context(first, evals_root)
        else:
            break
    _agent_summary(out_dir, text)
    if records and records[0].get("ok") and records[0].get("correct") and job.get("evaluate", True):
        for seed in seeds[1:]:
            records.append(_evaluate(job, task_dir, ws / "variant", evals_root, f"{job['id']}_s{seed}", seed))
    if not job.get("evaluate", True) or not records:
        records = records or []
    _write_program_outputs(out_dir, ws / "variant", ws / "best_program", evals_root)
    if (ws / "variant" / "VARIANT_NOTES.md").exists():
        shutil.copyfile(ws / "variant" / "VARIANT_NOTES.md", out_dir / "VARIANT_NOTES.md")
    return {"status": "completed", "records": records, "summary": evalcore.summarize(records) if records else None,
            "implemented": _entry_ok(ws / "variant") is None}


# ---------------------------------------------------------------------- posthoc (analysis)
def _run_analysis(ws: Path, timeout: float = 600) -> tuple[bool, str]:
    env = evalcore.clean_env(0, "posthoc")
    try:
        proc = subprocess.run([sys.executable, "-s", "-B", "analysis.py"], cwd=ws, env=env, text=True,
                              encoding="utf-8", errors="replace", capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, f"analysis.py exceeded {int(timeout)} s"
    ok = proc.returncode == 0
    return ok, (proc.stdout[-2000:] + "\n" + proc.stderr[-3000:]).strip()


def _flatten_numbers(obj, out: list[float]) -> None:
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        out.append(float(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            _flatten_numbers(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _flatten_numbers(v, out)


def validate_analysis(ws: Path, analysis_id: str) -> list[str]:
    errors = []
    manifest = read_json(ws / "analysis_manifest.json")
    if not isinstance(manifest, dict):
        return ["analysis_manifest.json missing or invalid JSON"]
    for key in ("analysis_id", "summary", "claim", "grounded", "reran_evaluator", "outputs", "evidence_paths"):
        if key not in manifest:
            errors.append(f"analysis_manifest.json lacks `{key}`")
    if manifest.get("reran_evaluator") is not False:
        errors.append("reran_evaluator must be false")
    if manifest.get("analysis_id") != analysis_id:
        errors.append(f"analysis_id must be {analysis_id!r}")
    for key in ("outputs", "evidence_paths"):
        for rel in manifest.get(key) or []:
            if not isinstance(rel, str) or ".." in rel or rel.startswith("/") or not (ws / rel).exists():
                errors.append(f"{key} entry does not exist: {rel!r}")
    if not (ws / "analysis.py").is_file():
        errors.append("analysis.py missing")
    if not (ws / "analysis_summary.md").is_file():
        errors.append("analysis_summary.md missing")
    numbers: list[float] = []
    for rel in manifest.get("outputs") or []:
        path = ws / str(rel)
        if path.is_file() and path.suffix == ".json":
            _flatten_numbers(read_json(path), numbers)
        elif path.is_file() and path.suffix in (".csv", ".txt", ".md"):
            numbers.extend(float(x) for x in re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", read_text(path, 200000))[:20000])
    for name, value in (manifest.get("key_numbers") or {}).items():
        if not finite(value):
            errors.append(f"key_numbers.{name} is not a finite number")
        elif not any(abs(float(value) - n) <= 1e-9 + 1e-6 * abs(n) for n in numbers):
            errors.append(f"key_numbers.{name}={value} does not appear in the output files")
    return errors


def _mock_analysis(ws: Path, analysis_id: str) -> None:
    (ws / "analysis.py").write_text(
        "import json, glob, os\nimport numpy as np\n"
        "rows = []\n"
        "for path in sorted(glob.glob('evidence/final_evaluation/**/evaluation_evidence.json', recursive=True)):\n"
        "    for ep in json.load(open(path)).get('episodes', []):\n"
        "        rows.append((path.split(os.sep)[-3] if os.sep in path else path, ep.get('family', 'all'), ep['score']))\n"
        "out = {}\n"
        "for prog in sorted({r[0] for r in rows}):\n"
        "    fams = sorted({r[1] for r in rows if r[0] == prog})\n"
        "    out[prog] = {f: float(np.mean([r[2] for r in rows if r[0] == prog and r[1] == f])) for f in fams}\n"
        "os.makedirs('results', exist_ok=True)\n"
        "json.dump({'score_by_family': out, 'n_rows': len(rows)}, open('results/family_scores.json', 'w'), indent=2)\n",
        encoding="utf-8")
    ok, log = _run_analysis(ws)
    data = read_json(ws / "results" / "family_scores.json", {}) or {}
    write_json(ws / "analysis_manifest.json", {
        "analysis_id": analysis_id, "attempt_id": "attempt_1", "summary": "offline mock: per-family mean scores",
        "claim": "Per-family mean final scores are tabulated.", "grounded": bool(ok and data.get("n_rows")),
        "reran_evaluator": False, "key_numbers": {"n_rows": data.get("n_rows", 0)},
        "outputs": ["results/family_scores.json"] if ok else [], "evidence_paths": ["evidence/manifest.json"]})
    (ws / "analysis_summary.md").write_text(f"# {analysis_id}\n\nOffline mock analysis.\n\n```\n{log[-800:]}\n```\n",
                                            encoding="utf-8")


def _posthoc(job: dict, job_dir: Path, ws: Path, out_dir: Path, model: Model) -> dict:
    spec = job["analysis"]
    aid = spec["id"]
    copy_tree(job_dir / "evidence", ws / "evidence")
    write_json(ws / "analysis_spec.json", spec)
    attempts = int(job.get("max_attempts", 2))
    error_context: dict = {}
    errors: list[str] = []
    for attempt in range(1, attempts + 1):
        if attempt > 1:
            for rel in ("results", "analysis_manifest.json"):
                target = ws / rel
                shutil.rmtree(target, ignore_errors=True) if target.is_dir() else target.unlink(missing_ok=True)
        if model.mock:
            _mock_analysis(ws, aid)
        else:
            shell = model.has_agent_cli
            prompt = render("posthoc_agent", ANALYSIS_ID=aid, ATTEMPT_NUMBER=attempt, ANALYSIS_SPEC=spec,
                            ERROR_CONTEXT=error_context or {"note": "first attempt"},
                            SHELL_NOTE="" if shell else " (you cannot run it here: the harness runs it after you "
                            "and records any error; write analysis_manifest.json with the outputs the script will write)")
            ctx = [ws / "analysis_spec.json", ws / "evidence" / "manifest.json"] + \
                [p for p in tree_files(ws / "evidence") if p.suffix in (".json", ".md", ".py", ".csv") and p.stat().st_size < 40000][:30]
            reply = model.run_agent(prompt, cwd=ws, role="posthoc_agent", allow_shell=shell,
                                    write_roots=[ws / "results", ws / "analysis.py", ws / "analysis_summary.md",
                                                 ws / "analysis_manifest.json"],
                                    timeout=float(job.get("agent_timeout", AGENT_TIMEOUT_DEFAULT)), context_files=ctx)
            _agent_summary(out_dir, reply.text)
            if not shell and (ws / "analysis.py").exists():
                ok, log = _run_analysis(ws)
                if not ok:
                    errors = [f"analysis.py failed: {log[-1500:]}"]
                    error_context = {"attempt": attempt, "errors": errors}
                    continue
        # The harness re-runs the script on a clean copy: results must reproduce.
        errors = validate_analysis(ws, aid)
        if not errors:
            check = ws.parent / f"{ws.name}_rerun"
            shutil.rmtree(check, ignore_errors=True)
            copy_tree(ws, check)
            shutil.rmtree(check / "results", ignore_errors=True)
            ok, log = _run_analysis(check)
            errors = [] if ok else [f"harness re-run of analysis.py failed: {log[-1500:]}"]
            if ok:
                errors = validate_analysis(check, aid)
                errors = [f"re-run: {e}" for e in errors]
            shutil.rmtree(check, ignore_errors=True)
        if not errors:
            break
        error_context = {"attempt": attempt, "errors": errors}
    shutil.rmtree(ws / "evidence", ignore_errors=True)
    zip_dir(ws, out_dir / "workspace.zip")
    manifest = read_json(ws / "analysis_manifest.json", {}) or {}
    valid = not errors and bool(manifest.get("grounded"))
    return {"status": "completed", "valid": valid, "errors": errors, "manifest": manifest,
            "summary_md": read_text(ws / "analysis_summary.md", 6000)}


# ---------------------------------------------------------------------- draft (task drafting)
def qualify_scaffold(task_dir: Path, timeout: float, work: Path) -> tuple[list[str], dict]:
    """Harness qualification: baseline accepted, a broken candidate rejected, both files always written."""
    problems = []
    for rel in ("evaluate.py", "task.md", "program_0/program_spec.toml"):
        if not (task_dir / rel).is_file():
            problems.append(f"{rel} missing")
    if problems:
        return problems, {}
    base = evalcore.evaluate(task_dir, task_dir / "program_0", work / "qual_baseline", timeout=timeout)
    if not base.get("ok"):
        problems.append(f"baseline evaluation failed: {base.get('failure')} {base.get('message')} "
                        f"{read_text(work / 'qual_baseline' / 'harness_stderr.log')[-1200:]}")
    elif not base.get("correct"):
        problems.append(f"baseline rejected (correct=false): {base.get('message')}")
    broken = work / "qual_broken_program"
    copy_tree(task_dir / "program_0", broken, exclude_artifacts=True)
    code_root, entry = evalcore.read_spec(broken)
    (broken / code_root / entry).write_text("raise RuntimeError('deliberately broken candidate')\n", encoding="utf-8")
    bad = evalcore.evaluate(task_dir, broken, work / "qual_broken", timeout=timeout)
    if bad.get("failure") in ("no_metrics", "nonfinite_score", "timeout"):
        problems.append(f"broken candidate did not produce metrics.json/correct.json ({bad.get('failure')})")
    elif bad.get("correct"):
        problems.append("a deliberately broken candidate was accepted (correct=true)")
    return problems, {"baseline": base, "broken": bad}


def _draft(job: dict, job_dir: Path, ws: Path, out_dir: Path, model: Model) -> dict:
    shutil.copyfile(job_dir / "task" / "task.md", ws / "task.md")
    brief = read_text(ws / "task.md")
    timeout = float(job.get("eval", {}).get("timeout", 900))
    problems: list[str] = []
    qual: dict = {}
    for attempt in range(1, int(job.get("max_attempts", 3)) + 1):
        if model.mock:
            mock_src = Path(job.get("mock_scaffold") or "")
            if not mock_src.is_dir():
                raise RuntimeError("offline mock cannot draft a task without a bundled scaffold")
            for name in ("evaluate.py", "capture.py", "task_contract.json"):
                if (mock_src / name).exists():
                    shutil.copyfile(mock_src / name, ws / name)
            copy_tree(mock_src / "program_0", ws / "program_0")
        else:
            repair = "" if not problems else ("# Repair context\nThe harness rejected the previous draft:\n- " +
                                              "\n- ".join(problems) + "\nFix these problems in place.")
            prompt = render("draft_task", TASK_MD=brief, REPAIR_CONTEXT=repair, EVAL_TIMEOUT=int(timeout))
            reply = model.run_agent(prompt, cwd=ws, role="task_draft", allow_shell=model.has_agent_cli,
                                    write_roots=[ws], timeout=float(job.get("agent_timeout", AGENT_TIMEOUT_DEFAULT)),
                                    context_files=[ws / "task.md"] + [p for p in tree_files(ws) if p.suffix in (".py", ".toml", ".json")])
            _agent_summary(out_dir, reply.text)
        qual_dir = ws.parent / f"{ws.name}_qual"
        shutil.rmtree(qual_dir, ignore_errors=True)
        problems, qual = qualify_scaffold(ws, timeout, qual_dir)
        shutil.rmtree(qual_dir, ignore_errors=True)
        if not problems:
            break
    for path in list(ws.iterdir()):
        if path.name not in ("evaluate.py", "task.md", "program_0", "task_contract.json", "capture.py") and \
                not path.suffix == ".py":
            shutil.rmtree(path, ignore_errors=True) if path.is_dir() else path.unlink(missing_ok=True)
    zip_dir(ws, out_dir / "workspace.zip")
    return {"status": "completed", "qualified": not problems, "problems": problems,
            "qualification": {k: {kk: v.get(kk) for kk in ("ok", "correct", "combined_score", "failure", "message")}
                              for k, v in qual.items()}}
