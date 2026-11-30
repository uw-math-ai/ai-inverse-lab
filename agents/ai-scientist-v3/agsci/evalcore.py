"""Harness-owned evaluation of candidate programs (standard library only).

This file is also copied verbatim into GPU job folders and run there as a script
(``python evalcore.py batch.json``), so it must not import anything from ``agsci``.

Evaluator contract (the one AI-Scientist-v3 tasks use):

    python evaluate.py --program_path <program>/<code_root>/<entrypoint> --results_dir <dir>

writes ``<dir>/metrics.json`` (with a finite ``combined_score``, higher is better) and
``<dir>/correct.json`` (``{"correct": bool, "message": ...}``). Optional extras:
``evaluation_evidence.json`` and small files such as ``extra.npz``.

Harness additions, all optional for an evaluator to honor:
    AGSCI_SEED        integer replication seed (0 for search evaluations)
    AGSCI_EVAL_SPLIT  "search" during investigation and ablations, "final" for the sealed final evaluation

Each evaluation runs from a fresh copy of the task directory and a fresh copy of the program,
with provider credentials and proxies removed from the environment, so a candidate cannot change
the evaluator or reach the network through the platform gateway.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SECRET_ENV = re.compile(r"(KEY|TOKEN|SECRET|PASSWORD|AUTH|CREDENTIAL|PROXY|COOKIE)", re.I)
KEEP_ENV = {"PATH", "HOME", "LANG", "LC_ALL", "TZ", "PYTHONHASHSEED", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS",
            "MKL_NUM_THREADS", "AGENT_GPUS", "CUDA_VISIBLE_DEVICES", "NVIDIA_VISIBLE_DEVICES", "TMPDIR",
            "SYSTEMROOT", "COMSPEC", "PATHEXT", "TEMP", "TMP", "USERPROFILE", "APPDATA", "LOCALAPPDATA"}
MAX_KEEP_FILE = 2 * 1024 * 1024
MAX_LOG = 200_000
EXCLUDE_DIRS = {"__pycache__", ".git", ".venv", "node_modules", ".mypy_cache", ".pytest_cache"}


def clean_env(seed: int, split: str, extra: dict | None = None) -> dict:
    env = {k: v for k, v in os.environ.items() if k in KEEP_ENV and not SECRET_ENV.search(k)}
    env.update({"AGSCI_SEED": str(int(seed)), "AGSCI_EVAL_SPLIT": split, "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONUNBUFFERED": "1", "MPLBACKEND": "Agg"})
    env.setdefault("PATH", "/usr/local/bin:/usr/bin:/bin")
    for key, value in (extra or {}).items():
        if not SECRET_ENV.search(key):
            env[str(key)] = str(value)
    return env


def read_spec(program_dir: Path) -> tuple[str, str]:
    """(code_root, entrypoint path) from program_spec.toml, defaulting to src/program.py."""
    code_root, entry = "src", "program.py"
    spec = Path(program_dir) / "program_spec.toml"
    try:
        import tomllib
        data = tomllib.loads(spec.read_text(encoding="utf-8"))
        code_root = str(data.get("code_root") or code_root)
        entry = str((data.get("entrypoint") or {}).get("path") or entry)
    except Exception:
        pass
    return code_root, entry


def _copy(src: Path, dst: Path) -> None:
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and not Path(root, d).is_symlink()]
        rel = Path(root).relative_to(src)
        (dst / rel).mkdir(parents=True, exist_ok=True)
        for name in files:
            path = Path(root, name)
            if path.is_file() and not path.is_symlink() and not name.endswith(".pyc"):
                shutil.copyfile(path, dst / rel / name)


def _finite(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def _tail(path: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    return text if len(text) <= MAX_LOG else text[-MAX_LOG:]


def evaluate(task_dir: str | Path, program_dir: str | Path, out_dir: str | Path, *, seed: int = 0,
             split: str = "search", timeout: float = 900, python: str | None = None,
             extra_env: dict | None = None) -> dict:
    """Run the task evaluator once on a program. Returns a record and fills ``out_dir`` with
    metrics.json, correct.json, logs and small evaluator extras."""
    task_dir, program_dir, out_dir = Path(task_dir), Path(program_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    record = {"seed": int(seed), "split": split, "ok": False, "correct": False, "combined_score": None,
              "failure": None, "message": None, "seconds": 0.0}
    code_root, entry = read_spec(program_dir)
    if not (program_dir / code_root / entry).is_file():
        record.update(failure="missing_entrypoint", message=f"{code_root}/{entry} not found")
        _write(out_dir, record, {}, {"correct": False, "message": record["message"]})
        return record
    scratch = Path(tempfile.mkdtemp(prefix="agsci_eval_", dir=os.environ.get("AGSCI_EVAL_SCRATCH") or None))
    try:
        task_copy, prog_copy, results = scratch / "task", scratch / "program", scratch / "results"
        _copy(task_dir, task_copy)
        _copy(program_dir, prog_copy)
        results.mkdir()
        argv = [python or sys.executable, "-s", "-B", str(task_copy / "evaluate.py"),
                "--program_path", str(prog_copy / code_root / entry), "--results_dir", str(results)]
        t0 = time.time()
        try:
            proc = subprocess.run(argv, cwd=task_copy, env=clean_env(seed, split, extra_env), text=True,
                                  encoding="utf-8", errors="replace", capture_output=True, timeout=timeout)
            returncode, stdout, stderr = proc.returncode, proc.stdout, proc.stderr
        except subprocess.TimeoutExpired as exc:
            returncode = None
            stdout = exc.stdout.decode(errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
            stderr = exc.stderr.decode(errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        record["seconds"] = round(time.time() - t0, 2)
        (out_dir / "harness_stdout.log").write_text(stdout[-MAX_LOG:], encoding="utf-8")
        (out_dir / "harness_stderr.log").write_text(stderr[-MAX_LOG:], encoding="utf-8")
        metrics = _load(results / "metrics.json")
        correct = _load(results / "correct.json")
        for path in results.rglob("*"):
            if path.is_file() and not path.is_symlink() and path.name not in ("metrics.json", "correct.json"):
                rel = path.relative_to(results)
                if path.stat().st_size <= MAX_KEEP_FILE and len(rel.parts) <= 3:
                    (out_dir / rel).parent.mkdir(parents=True, exist_ok=True)
                    if path.suffix == ".log":
                        (out_dir / rel).write_text(_tail(path), encoding="utf-8")
                    else:
                        shutil.copyfile(path, out_dir / rel)
        if returncode is None:
            record.update(failure="timeout", message=f"evaluator exceeded {int(timeout)} s")
        elif not isinstance(metrics, dict):
            record.update(failure="no_metrics", message=f"evaluator exit {returncode}; metrics.json missing or invalid")
        elif not _finite(metrics.get("combined_score")):
            record.update(failure="nonfinite_score", message="combined_score missing or not finite")
        else:
            is_correct = bool(isinstance(correct, dict) and correct.get("correct") is True)
            record.update(ok=True, correct=is_correct, combined_score=float(metrics["combined_score"]),
                          failure=None if is_correct else "incorrect",
                          message=(correct or {}).get("message") if isinstance(correct, dict) else None)
        record["returncode"] = returncode
        if record["failure"] in ("no_metrics", "timeout") and not record.get("message_detail"):
            record["stderr_tail"] = stderr[-1500:]
        _write(out_dir, record, metrics if isinstance(metrics, dict) else {"combined_score": 0.0, "error": record["message"]},
               correct if isinstance(correct, dict) else {"correct": False, "message": record["message"]})
        return record
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def _load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _write(out_dir: Path, record: dict, metrics: dict, correct: dict) -> None:
    (out_dir / "metrics.json").write_text(json.dumps(metrics, indent=2, default=str), encoding="utf-8")
    (out_dir / "correct.json").write_text(json.dumps(correct, indent=2, default=str), encoding="utf-8")
    (out_dir / "evaluation_record.json").write_text(json.dumps(record, indent=2, default=str), encoding="utf-8")


def summarize(records: list[dict]) -> dict:
    """Mean/std/n over replications. A replication that is not correct counts as a failure."""
    scores = [r["combined_score"] for r in records if r.get("ok") and r.get("correct") and _finite(r.get("combined_score"))]
    n = len(scores)
    mean = sum(scores) / n if n else None
    std = math.sqrt(sum((s - mean) ** 2 for s in scores) / (n - 1)) if n > 1 else (0.0 if n == 1 else None)
    return {"n": n, "n_total": len(records), "n_failed": len(records) - n, "mean": mean, "std": std,
            "scores": scores, "all_correct": bool(records) and n == len(records),
            "min": min(scores) if scores else None, "max": max(scores) if scores else None}


def run_batch(batch_file: str | Path, output_root: str | Path, work_root: str | Path | None = None) -> list[dict]:
    """GPU job entry: evaluate every (program, seed) listed in batch.json. Per-evaluation folders are
    packed into ``output_root/batch_outputs.zip`` (job outputs are limited to 100 files)."""
    import zipfile
    batch_file = Path(batch_file)
    base = batch_file.parent
    spec = json.loads(batch_file.read_text(encoding="utf-8"))
    work = Path(work_root or tempfile.mkdtemp(prefix="agsci_batch_"))
    out = []
    jobs = spec["jobs"]
    for index, job in enumerate(jobs):
        record = evaluate(base / spec["task_dir"], base / job["program_dir"], work / job["id"], seed=job.get("seed", 0),
                          split=job.get("split", "search"), timeout=float(spec.get("timeout", 900)))
        record["id"] = job["id"]
        out.append(record)
        print(f"{job['id']}: ok={record['ok']} correct={record['correct']} score={record['combined_score']}", flush=True)
        print(json.dumps({"progress": round((index + 1) / len(jobs), 3)}), flush=True)
    output_root = Path(output_root)
    output_root.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_root / "batch_outputs.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(work.rglob("*")):
            if path.is_file() and path.stat().st_size <= MAX_KEEP_FILE:
                archive.write(path, path.relative_to(work).as_posix())
    (output_root / "batch_results.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


def _single_cli(argv: list[str]) -> int:
    """``evalcore.py single <task_dir> <program_dir> <out_dir> [--budget-file F --max N] [--timeout S]``:
    one budgeted evaluation, used by the agent-evaluated attempt mode's evaluate_candidate.sh."""
    import argparse
    parser = argparse.ArgumentParser(prog="evaluate_candidate")
    parser.add_argument("task_dir")
    parser.add_argument("program_dir")
    parser.add_argument("out_dir")
    parser.add_argument("--budget-file")
    parser.add_argument("--max", type=int, default=1)
    parser.add_argument("--timeout", type=float, default=900)
    args = parser.parse_args(argv)
    if args.budget_file:
        budget = Path(args.budget_file)
        used = int(budget.read_text().strip() or 0) if budget.exists() else 0
        if used >= args.max:
            print(f"EVALUATION BUDGET EXHAUSTED: {used}/{args.max} evaluations already used. Do not evaluate again.")
            return 3
        budget.write_text(str(used + 1))
    record = evaluate(args.task_dir, args.program_dir, Path(args.out_dir) / ".evaluation", timeout=args.timeout)
    for name in ("metrics.json", "correct.json"):
        shutil.copyfile(Path(args.out_dir) / ".evaluation" / name, Path(args.out_dir) / name)
    print(json.dumps({k: record.get(k) for k in ("ok", "correct", "combined_score", "failure", "message", "seconds")}, indent=2))
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "single":
        sys.exit(_single_cli(sys.argv[2:]))
    # GPU job: python /run/parent-files/evalcore.py /run/parent-files/batch.json
    os.environ.setdefault("AGSCI_EVAL_SCRATCH", "/work")
    results = run_batch(sys.argv[1], os.environ.get("AGENT_OUTPUT_DIR", "/output"), "/work/batch")
    sys.exit(0 if results else 1)
