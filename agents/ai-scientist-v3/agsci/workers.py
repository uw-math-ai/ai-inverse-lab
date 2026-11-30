"""Orchestrator-side dispatch of worker jobs and evaluations.

Worker jobs run as subagents of the ``ai-scientist-v3-worker`` agent (its manifest: plan tier sol,
provider-only network), spawned through ``agents/shared/platform_swarm.py`` with
``connection="auto", tier="sol"`` unless the researcher names a worker connection. Without a swarm (local
tests, a launch without subagent approval, or the offline mock) jobs run inline in this container.

Evaluations owned by the orchestrator (baseline, controls, final evaluation, GPU tasks) run as local
subprocesses through ``evalcore`` or, for ``evaluation_device="gpu"``, as GPU subagents via ``gpu_run``.
"""
from __future__ import annotations

import concurrent.futures as cf
import os
import shutil
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import evalcore, worker_jobs
from .llm import Model
from .util import AGENT_DIR, SHARED_DIR, child_slug, copy_tree, log, read_json, safe_extract, write_json

if str(SHARED_DIR) not in sys.path:
    sys.path.insert(0, str(SHARED_DIR))
import platform_swarm as swarm  # noqa: E402  (agents/shared/platform_swarm.py)

WORKER_AGENT = "ai-scientist-v3-worker"
WORKER_MAX_TIMEOUT = 14400          # the worker manifest's timeout_seconds (spawn may only lower it)


@dataclass
class Job:
    id: str
    mode: str
    spec: dict
    folders: dict = field(default_factory=dict)     # name in job folder -> source path
    dest: Path | None = None                        # where the worker's outputs are copied


@dataclass
class JobResult:
    id: str
    status: str
    summary: dict
    out_dir: Path
    usage: dict
    where: str
    error: str | None = None


class Dispatcher:
    def __init__(self, *, work: Path, model: Model, inputs: dict, mock: bool):
        self.work = Path(work)
        self.model = model
        self.mock = mock
        self.worker_connection = inputs.get("worker_connection") or "auto"
        self.worker_tier = inputs.get("worker_tier") or "sol"
        self.drafting_tier = inputs.get("drafting_tier") or "astra"
        self.worker_server = inputs.get("worker_server") or None
        self.max_parallel = int(inputs.get("workers", 2))
        self.inline_fallback = inputs.get("inline_fallback", True)
        self.gpu = inputs.get("evaluation_device") == "gpu"
        self.gpu_server = inputs.get("gpu_server") or None
        # Offline mock runs inline unless inline_workers=false is given explicitly (a no-cost swarm smoke test).
        self.use_swarm = swarm.available() and (inputs.get("inline_workers") is False if mock else not inputs.get("inline_workers"))
        self.child_usage = {"tokens": 0, "cost_usd": 0.0, "children": 0}
        self.events: list[dict] = []
        self._seq = 0
        self._lock = threading.Lock()
        reason = "swarm subagents" if self.use_swarm else ("inline (offline mock)" if mock else "inline (no swarm available)")
        log(f"worker execution: {reason}; worker tier {self.worker_tier}, connection {self.worker_connection}")
        if self.gpu and not swarm.available():
            raise RuntimeError("evaluation_device=gpu needs GPU subagents: approve americano under Subagents at launch")

    def describe(self) -> dict:
        return {"mode": "swarm" if self.use_swarm else "inline", "worker_tier": self.worker_tier,
                "worker_connection": self.worker_connection, "drafting_tier": self.drafting_tier,
                "worker_server": self.worker_server, "evaluation_device": "gpu" if self.gpu else "cpu",
                "max_parallel": self.max_parallel}

    # ------------------------------------------------------------------ worker jobs
    def _child_id(self, job_id: str) -> str:
        with self._lock:
            self._seq += 1
            return child_slug(f"{job_id}-{self._seq}")

    def _stage(self, job: Job) -> Path:
        folder = self.work / "jobs" / child_slug(job.id)
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
        for name, src in job.folders.items():
            copy_tree(Path(src), folder / name)
        write_json(folder / "job.json", {"id": job.id, "mode": job.mode, **job.spec})
        return folder

    def run(self, jobs: list[Job], *, tier: str | None = None, timeout: float = 3600) -> list[JobResult]:
        """Run jobs (in parallel up to max_parallel) and return their results in input order."""
        if not jobs:
            return []
        staged = {job.id: self._stage(job) for job in jobs}
        if self.use_swarm:
            results = self._run_swarm(jobs, staged, tier or self.worker_tier, timeout)
        else:
            results = self._run_inline(jobs, staged)
        for job in jobs:
            shutil.rmtree(staged[job.id], ignore_errors=True)
        order = {job.id: i for i, job in enumerate(jobs)}
        return sorted(results, key=lambda r: order[r.id])

    def _finish(self, job: Job, out_src: Path, where: str, usage: dict | None, error: str | None) -> JobResult:
        dest = Path(job.dest or (self.work / "job_outputs" / job.id))
        dest.mkdir(parents=True, exist_ok=True)
        if out_src.exists():
            for path in out_src.iterdir():
                if path.is_file():
                    shutil.copyfile(path, dest / path.name)
        summary = read_json(dest / "result_summary.json", {}) or {}
        for name in ("program.zip", "evals.zip", "workspace.zip"):
            if (dest / name).exists():
                target = dest / name.replace(".zip", "")
                shutil.rmtree(target, ignore_errors=True)
                safe_extract(dest / name, target)
                (dest / name).unlink()
        status = summary.get("status") or ("failed" if error else "unknown")
        usage = usage or summary.get("usage") or {}
        with self._lock:
            self.child_usage["children"] += 1
            self.child_usage["tokens"] += int(usage.get("tokens") or 0)
            self.child_usage["cost_usd"] += float(usage.get("cost_usd") or 0.0)
        self.events.append({"job": job.id, "mode": job.mode, "where": where, "status": status, "error": error})
        return JobResult(job.id, status, summary, dest, usage, where, error or summary.get("error"))

    def _run_inline(self, jobs: list[Job], staged: dict[str, Path]) -> list[JobResult]:
        def one(job: Job) -> JobResult:
            out = self.work / "inline_out" / child_slug(job.id)
            shutil.rmtree(out, ignore_errors=True)
            try:
                worker_jobs.run_job(staged[job.id], out, self.model, self.work / "inline_ws")
                return self._finish(job, out, "inline", None, None)
            except Exception as exc:  # noqa: BLE001
                return self._finish(job, out, "inline", None, f"{type(exc).__name__}: {exc}")
            finally:
                shutil.rmtree(out, ignore_errors=True)

        width = 1 if self.mock else max(1, min(self.max_parallel, len(jobs)))
        with cf.ThreadPoolExecutor(max_workers=width) as pool:
            return list(pool.map(one, jobs))

    def _run_swarm(self, jobs: list[Job], staged: dict[str, Path], tier: str, timeout: float) -> list[JobResult]:
        pending = list(jobs)
        running: dict[str, Job] = {}
        results: list[JobResult] = []
        limit = max(1, self.max_parallel)
        while pending or running:
            while pending and len(running) < limit:
                job = pending.pop(0)
                cid = self._child_id(job.id)
                kwargs = dict(agent=WORKER_AGENT, files=staged[job.id], timeout_seconds=min(int(timeout) + 600, WORKER_MAX_TIMEOUT),
                              inputs={"job_id": job.id})
                if self.worker_connection == "auto":
                    kwargs.update(connection="auto", tier=tier)
                else:
                    kwargs.update(connection=self.worker_connection)
                if self.worker_server:
                    kwargs["server"] = self.worker_server
                swarm.spawn(cid, **kwargs)
                log(f"spawned worker {cid} ({job.mode}, tier {tier})")
                running[cid] = job
            done = []
            for cid in list(running):
                info = swarm.child(cid)
                if info and info.get("delivered"):
                    done.append((cid, info))
                elif info is None and swarm.rejected(cid):
                    done.append((cid, {"status": "rejected", "error": swarm.rejected(cid)}))
            for cid, info in done:
                job = running.pop(cid)
                status = info.get("status")
                if status == "rejected" and self.inline_fallback:
                    log(f"worker {cid} rejected ({info.get('error')}); running it inline on the orchestrator's connection")
                    results.extend(self._run_inline([job], staged))
                    continue
                result_meta = swarm.result(cid) or {}
                error = None if status == "succeeded" else f"subagent {status}: {info.get('error') or result_meta.get('error')}"
                results.append(self._finish(job, swarm.output_dir(cid), f"swarm:{info.get('server') or '?'}",
                                            result_meta.get("usage") or info.get("usage"), error))
                log(f"worker {cid} finished: {status}")
            if running and not done:
                time.sleep(3)
        return results

    def cancel_all(self) -> None:
        if self.use_swarm or self.gpu:
            try:
                swarm.cancel("*")
            except Exception:  # noqa: BLE001
                pass

    # ------------------------------------------------------------------ evaluations
    def evaluate_many(self, task_dir: Path, items: list[dict], timeout: float) -> list[dict]:
        """items: {"id", "program_dir", "seed", "split", "out_dir"}. Returns records in order."""
        if not items:
            return []
        if self.gpu:
            return self._evaluate_gpu(task_dir, items, timeout)
        width = max(1, min(len(items), (os.cpu_count() or 2) // 2 or 1, 8))

        def one(item: dict) -> dict:
            rec = evalcore.evaluate(task_dir, item["program_dir"], item["out_dir"], seed=item.get("seed", 0),
                                    split=item.get("split", "search"), timeout=timeout)
            rec["id"] = item["id"]
            return rec

        with cf.ThreadPoolExecutor(max_workers=width) as pool:
            return list(pool.map(one, items))

    def _evaluate_gpu(self, task_dir: Path, items: list[dict], timeout: float) -> list[dict]:
        folder = self.work / "gpu" / f"batch_{int(time.time() * 1000)}"
        shutil.rmtree(folder, ignore_errors=True)
        copy_tree(task_dir, folder / "task")
        shutil.copyfile(AGENT_DIR / "agsci" / "evalcore.py", folder / "evalcore.py")
        jobs, seen = [], {}
        for item in items:
            key = str(Path(item["program_dir"]).resolve())
            if key not in seen:
                seen[key] = f"programs/p{len(seen)}"
                copy_tree(Path(item["program_dir"]), folder / seen[key], exclude_artifacts=True)
            jobs.append({"id": item["id"], "program_dir": seen[key], "seed": item.get("seed", 0),
                         "split": item.get("split", "search")})
        write_json(folder / "batch.json", {"task_dir": "task", "jobs": jobs, "timeout": timeout})
        cid = self._child_id(f"gpu-{items[0]['id']}")
        log(f"GPU evaluation batch {cid}: {len(jobs)} evaluation(s)")
        job = swarm.gpu_run(cid, folder, ["python", "/run/parent-files/evalcore.py", "/run/parent-files/batch.json"],
                            server=self.gpu_server, timeout_seconds=int(timeout * len(jobs) + 900))
        shutil.rmtree(folder, ignore_errors=True)
        records = {r["id"]: r for r in (read_json(job["output_dir"] / "batch_results.json", []) or [])}
        archive = job["output_dir"] / "batch_outputs.zip"
        unpack = self.work / "gpu" / f"{cid}_out"
        if archive.exists():
            safe_extract(archive, unpack)
        out = []
        for item in items:
            rec = records.get(item["id"]) or {"id": item["id"], "ok": False, "correct": False, "combined_score": None,
                                               "failure": "gpu_job_" + str(job.get("status")),
                                               "message": str(job.get("error") or job.get("log_tail") or "")[-500:]}
            src = unpack / item["id"]
            if src.exists():
                copy_tree(src, Path(item["out_dir"]))
            else:
                Path(item["out_dir"]).mkdir(parents=True, exist_ok=True)
                write_json(Path(item["out_dir"]) / "evaluation_record.json", rec)
            out.append(rec)
        shutil.rmtree(unpack, ignore_errors=True)
        return out
