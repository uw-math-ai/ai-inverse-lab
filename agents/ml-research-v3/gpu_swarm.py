"""Run the harness's GPU experiments on platform GPU subagents (agents/instructions.md, section 8).

The Research Agent Workplace runs whole agents on CPU servers only. Its GPU server (americano) runs GPU
subagents: a job that gets a folder of files, no network and no provider credential, and returns its
/output. ``SwarmGPURunner`` plugs into the harness's existing remote-execution hook
(``Executor.remote``: ``accepts(job)`` and ``run(job, timeout)``, the same interface as
``mlharness.remote.RemoteRunner``). Each experiment that needs PyTorch (a ``torch_mlp`` arm, a hybrid
with a ``torch_mlp`` initialiser, agent code that imports torch, or a final export whose members do)
is sent to a GPU subagent:

1. stage a folder under /tmp: a copy of the ``mlharness`` package, the files the job references
   (dataset .npz, simulator, agent code) and the job with those paths replaced by placeholders;
2. ``platform_swarm.gpu_run`` runs ``gpu_job.py`` there, which runs the harness's own isolated runner
   (``python -m mlharness.runner job.json``) on CUDA device 0;
3. the returned result.json / predictions / exported model files are placed where the local runner
   would have written them, so the harness records the result exactly as for a local experiment.

Only the harness's own runner is ever executed on the GPU server, as with the SSH remote runner. Model
calls stay in the parent agent. If a dispatch is rejected (for example americano was not ticked under
Subagents at launch) the runner disables itself and the harness falls back to local execution.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHILD_SCRIPT = "gpu_job.py"
STARTUP_SECONDS = 240          # container start, CUDA initialisation and the torch import on the GPU server
QUEUE_SECONDS = 1800           # longest wait for a free GPU before the experiment counts as timed out
RESULT_FILES = ("result.json", "val_pred.npy", "val_idx.npy")


def needs_torch(job: dict) -> bool:
    if job.get("wants_gpu"):
        return True
    blob = json.dumps([job.get("method"), job.get("members_v2"), job.get("idea")], default=str)
    return re.search(r"\btorch\b", blob) is not None


class SwarmGPURunner:
    host = "GPU subagents"

    def __init__(self, swarm, stage_root: Path, *, server: str | None = None, n_gpus: int = 1,
                 memory_mb: int | None = None, max_failures: int = 3):
        self.swarm = swarm
        self.stage_root = Path(stage_root)
        self.server = server
        self.memory_mb = memory_mb
        self.max_failures = max_failures
        self.slots = threading.BoundedSemaphore(max(1, int(n_gpus)))
        self._lock = threading.Lock()
        self._count = 0
        self._code: Path | None = None
        self.failures = 0
        self.disabled = False
        self.last_error: str | None = None
        self.dispatches: list[dict] = []

    # -- Executor.remote interface ---------------------------------------------------------------
    def accepts(self, job: dict) -> bool:
        if self.disabled or job.get("mode") not in ("method_eval", "train_eval", "final_v2", "final_v3"):
            return False
        return needs_torch(job)

    def run(self, job: dict, timeout: float) -> dict:
        with self._lock:
            self._count += 1
            child = re.sub(r"[^a-z0-9_-]", "-", f"gpu-{self._count:03d}-{job.get('exp_id', 'job')}".lower())[:64]
        folder = self.stage_root / child
        record = {"child_id": child, "exp_id": job.get("exp_id"), "mode": job.get("mode"), "status": None}
        self.dispatches.append(record)
        t0 = time.time()
        try:
            self._stage(job, folder, timeout)
        except Exception as exc:
            shutil.rmtree(folder, ignore_errors=True)
            return self._fail(record, f"staging failed: {type(exc).__name__}: {exc}")
        try:
            with self.slots:                    # never more GPU jobs than GPUs: the rest would only queue
                try:
                    final = self.swarm.gpu_run(child, folder, CHILD_SCRIPT, gpus=1, server=self.server,
                                               timeout_seconds=int(math.ceil(timeout)) + STARTUP_SECONDS,
                                               memory_mb=self.memory_mb, wait_timeout=timeout + QUEUE_SECONDS)
                except TimeoutError:
                    self.swarm.cancel(child)
                    record.update(status="timeout", seconds=round(time.time() - t0, 1))
                    return {"status": "timeout", "error": f"GPU subagent {child} did not finish in time",
                            "device": "gpu-subagent"}
        except Exception as exc:
            return self._fail(record, f"{type(exc).__name__}: {exc}")
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        status = final.get("status")
        record.update(status=status, seconds=round(time.time() - t0, 1), server=final.get("server"),
                      error=(final.get("error") or None))
        if status == "rejected":
            self.disabled = True                # a rejection is a launch-time setting; do not keep retrying
            return self._fail(record, f"GPU subagent rejected: {final.get('error')}")
        out = Path(final["output_dir"]) if final.get("output_dir") else None
        info = _read(out / "gpu_status.json") if out else None
        record["gpu"] = (info or {}).get("gpu")
        if info and info.get("timed_out"):
            return {"status": "timeout", "error": f"timeout after {timeout:.0f}s on a GPU subagent",
                    "device": self._device(final, info)}
        self._collect(job, out)
        self.failures = 0
        tail = final.get("log_tail") or ""
        return {"status": "done", "device": self._device(final, info),
                "stderr": (tail if isinstance(tail, str) else "\n".join(map(str, tail)))[-3000:]}

    def close(self):
        pass

    # -- internals -----------------------------------------------------------------------------------
    def _fail(self, record: dict, error: str) -> dict:
        self.failures += 1
        self.last_error = error[:300]
        record.update(status=record.get("status") or "unavailable", error=self.last_error)
        if self.failures >= self.max_failures:
            self.disabled = True
        return {"status": "remote_unavailable", "error": self.last_error}

    @staticmethod
    def _device(final: dict, info: dict | None) -> str:
        server = final.get("server") or "gpu"
        name = (info or {}).get("device") or "cuda"
        return f"{server}:{name}"

    def _code_dir(self) -> Path:
        with self._lock:
            if self._code is None:
                dst = self.stage_root / "_code"
                if dst.exists():
                    shutil.rmtree(dst)
                shutil.copytree(HERE / "mlharness", dst / "mlharness",
                                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
                shutil.copyfile(HERE / CHILD_SCRIPT, dst / CHILD_SCRIPT)
                self._code = dst
            return self._code

    @staticmethod
    def _link(src: Path, dst: Path):
        dst.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(src, dst)                   # same in-memory filesystem: no extra scratch space
        except OSError:
            shutil.copyfile(src, dst)

    def _stage(self, job: dict, folder: Path, timeout: float):
        code = self._code_dir()
        folder.mkdir(parents=True)
        for path in code.rglob("*"):
            if path.is_file():
                self._link(path, folder / path.relative_to(code))
        local_dirs = {"job_dir": job.get("job_dir"), "final_dir": job.get("final_dir")}
        staged: dict[str, str] = {}

        def remap(value):
            if isinstance(value, dict):
                return {k: remap(v) for k, v in value.items()}
            if isinstance(value, list):
                return [remap(v) for v in value]
            if not isinstance(value, str) or len(value) > 4096 or not os.path.isabs(value):
                return value
            for key, placeholder in (("job_dir", "@@WORK@@/job"), ("final_dir", "@@WORK@@/final")):
                base = local_dirs.get(key)
                if base and (value == base or value.startswith(base + os.sep) or value.startswith(base + "/")):
                    return placeholder + value[len(base):].replace("\\", "/")
            if os.path.isfile(value):
                if value not in staged:
                    name = f"files/{len(staged):03d}_{Path(value).name}"
                    self._link(Path(value), folder / name)
                    staged[value] = "@@IN@@/" + name
                return staged[value]
            return value

        remote_job = remap(json.loads(json.dumps(job, default=str)))
        remote_job["job_dir"], remote_job["final_dir"] = "@@WORK@@/job", "@@WORK@@/final"
        (folder / "job.json").write_text(json.dumps(remote_job), encoding="utf-8")
        (folder / "dispatch.json").write_text(json.dumps({"timeout": float(timeout)}), encoding="utf-8")

    @staticmethod
    def _collect(job: dict, out: Path | None):
        """Put the GPU job's files where the local runner would have written them."""
        if out is None or not out.is_dir():
            return
        job_dir = Path(job["job_dir"])
        final_dir = Path(job["final_dir"]) if job.get("final_dir") else None
        for path in sorted(out.iterdir()):
            if path.name.startswith("final__") and final_dir is not None:
                final_dir.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, final_dir / path.name[len("final__"):])
            elif path.name.startswith("job__") and path.name[len("job__"):] in RESULT_FILES:
                shutil.copyfile(path, job_dir / path.name[len("job__"):])
        result = job_dir / "result.json"
        if result.exists():               # paths inside the result point at the GPU job's scratch folders
            info = _read(out / "gpu_status.json") or {}
            text = result.read_text(encoding="utf-8")
            for remote, local in ((info.get("final_dir"), final_dir), (info.get("job_dir"), job_dir)):
                if remote and local is not None:
                    text = text.replace(json.dumps(remote)[1:-1], json.dumps(str(local))[1:-1])
            result.write_text(text, encoding="utf-8")


def _read(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def make_gpu_runner(swarm, stage_root: Path, log=print) -> tuple[SwarmGPURunner | None, str]:
    """A runner when this run may start GPU subagents, else (None, reason)."""
    if not swarm.available():
        return None, "GPU subagents unavailable: this run cannot start subagents"
    servers = swarm.gpu_servers()
    if not servers:
        errors = swarm.status().get("errors") or []
        return None, ("no GPU server was approved for subagents at launch (tick americano under Subagents)"
                      + (f"; platform errors: {errors[-1]}" if errors else ""))
    server = servers[0]
    label = server.get("label") or server.get("id")
    n = int(server.get("gpus") or 1)
    log(f"GPU subagents: {label} with {n} GPU(s); torch arms and torch exports run there")
    return SwarmGPURunner(swarm, stage_root, server=server.get("label") or server.get("id"), n_gpus=n), \
        f"torch experiments run on GPU subagents on {label} ({n} GPU(s))"
