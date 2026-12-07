"""Runs one candidate method inside an isolated subagent (no network, no credentials).

The folder holds method.py, the kit, job.json and eval.json: instances WITHOUT their answers. Writes
/output/predictions.json and /output/status.json; the parent, which keeps the answers, does the scoring.
"""
from __future__ import annotations

import json
import multiprocessing as mp
import os
import subprocess
import sys
import tempfile
import time
import traceback
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"                              # parallelism comes from worker processes
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

import gym  # noqa: E402
import numpy as np  # noqa: E402


def encode(inst) -> dict:
    return {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in inst.items()}


def decode(d) -> dict:
    return {k: (np.array(v) if isinstance(v, list) else v) for k, v in d.items()}


def _make_many(regimes, weights, seeds, fn):
    out = []
    for s in seeds:
        rng = np.random.default_rng(s)
        inst = gym.make_instance(regimes[rng.choice(len(regimes), p=weights)], int(rng.integers(2 ** 62)))
        out.append(fn(inst) if fn else inst)
    return out


def _map_many(fn, items):
    return [fn(x) for x in items]


def _memory_limit() -> float:
    for path in ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
        try:
            return min(float(Path(path).read_text().strip()), 64e9)
        except (OSError, ValueError):
            pass
    return 8e9


class Context:
    """What a method gets: simulated training data, a process pool, the time left and the device."""

    def __init__(self, cfg):
        self.seed, self.budget = int(cfg["seed"]), float(cfg["seconds"])
        self.regimes, w = cfg["regimes"], np.array([float(x) for x in cfg["weights"]])
        self.weights, self._t0 = w / w.sum(), time.time()
        self._seq = np.random.SeedSequence(self.seed)
        self.device = "cpu"
        if cfg.get("torch"):
            import torch
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
            torch.manual_seed(self.seed % 2 ** 31)
            torch.set_num_threads(max(1, (os.cpu_count() or 2) // 2))
        base, each = (1.8e9, 1.7e8) if cfg.get("torch") else (2e8, 9e7)      # workers import method.py, so torch too
        self.workers = int(max(1, min(os.cpu_count() or 1, 16, (_memory_limit() - base) / each)))
        self._pool = None

    def log(self, text):
        print(f"[{time.time() - self._t0:6.0f}s] {text}", flush=True)

    def seconds_left(self) -> float:
        return self.budget - (time.time() - self._t0)

    def _run(self, fn, chunks):
        if self.workers > 1 and self._pool is None:
            try:
                self._pool = ProcessPoolExecutor(self.workers, mp_context=mp.get_context("spawn"))
                list(self._pool.map(len, [[]]))
            except (OSError, RuntimeError) as exc:    # no semaphores in this container: run serially
                self.log(f"process pool unavailable ({type(exc).__name__}); running serially")
                self.workers, self._pool = 1, None
        parts = self._pool.map(fn, chunks) if self._pool else map(fn, chunks)
        return [x for part in parts for x in part]

    def sample(self, n, fn=None):
        """n new labelled training instances (with mu_U), or fn(instance) for each. fn must be top-level."""
        seeds = [int(s.generate_state(1, np.uint64)[0]) for s in self._seq.spawn(n)]
        size = max(1, min(64, n // (4 * self.workers) + 1))
        return self._run(partial(_make_many, self.regimes, self.weights, fn=fn), [seeds[i:i + size] for i in range(0, n, size)])

    def map(self, fn, items):
        """fn over items in parallel. fn must be a top-level function (or functools.partial of one)."""
        size = max(1, min(32, len(items) // (4 * self.workers) + 1))
        return self._run(partial(_map_many, fn), [items[i:i + size] for i in range(0, len(items), size)])


def work(out: Path) -> int:
    cfg = json.loads((HERE / "job.json").read_text(encoding="utf-8"))
    sets = {k: [decode(d) for d in v] for k, v in json.loads((HERE / "eval.json").read_text(encoding="utf-8")).items()}
    status = {"ok": False, "error": None}
    ctx = Context(cfg)
    try:
        ctx.log(f"device {ctx.device}, {ctx.workers} worker(s), budget {ctx.budget:.0f}s")
        import method
        model = method.fit(ctx)
        status.update(fit_seconds=round(time.time() - ctx._t0, 1), device=ctx.device)
        ctx.log("fit done; predicting")
        ctx.map(len, [[]] * 4 * ctx.workers)          # start the worker processes before the clock
        preds, n, t = {}, 0, time.time()
        for name, insts in sets.items():
            p = method.predict(ctx, model, insts)
            if len(p) != len(insts):
                raise ValueError(f"predict returned {len(p)} results for {len(insts)} instances")
            preds[name] = [[float(v) if np.isfinite(v) else None for v in np.asarray(x).ravel()] for x in p]
            n += len(insts)
        status["ms_per_instance"] = round(1000 * (time.time() - t) / max(n, 1), 3)
        probe = [i for v in sets.values() for i in v][:64]
        t = time.time()
        ctx.map(gym.reference, probe)                 # the baseline's speed on this same machine
        status["reference_ms"] = round(1000 * (time.time() - t) / max(len(probe), 1), 3)
        (out / "predictions.json").write_text(json.dumps(preds), encoding="utf-8")
        status["ok"] = True
        if cfg.get("save_model"):
            try:
                import pickle
                blob = pickle.dumps(model)
                if len(blob) < 30e6:
                    (out / "model.pkl").write_bytes(blob)
            except Exception as exc:                  # saving is a convenience, never a failure
                ctx.log(f"model not saved: {type(exc).__name__}")
    except Exception as exc:
        status["error"] = f"{type(exc).__name__}: {exc}"[:500]
        status["trace"] = traceback.format_exc()[-2500:]
        print(status["trace"], flush=True)
    (out / "status.json").write_text(json.dumps(status), encoding="utf-8")
    if ctx._pool:
        ctx._pool.shutdown(wait=False, cancel_futures=True)
    return 0 if status["ok"] else 1


def main() -> int:
    out = Path(os.environ.get("AGENT_OUTPUT_DIR") or "/output")
    out.mkdir(parents=True, exist_ok=True)
    if "--work" in sys.argv:
        return work(out)
    limit = json.loads((HERE / "job.json").read_text(encoding="utf-8"))["hard_seconds"]
    cwd = "/work" if os.path.isdir("/work") and os.access("/work", os.W_OK) else tempfile.mkdtemp()
    try:
        return subprocess.run([sys.executable, str(HERE / "job.py"), "--work"], cwd=cwd, timeout=limit).returncode
    except subprocess.TimeoutExpired:
        (out / "status.json").write_text(json.dumps({"ok": False, "error": f"timeout: over {limit:.0f}s in total"}), encoding="utf-8")
        return 1


if __name__ == "__main__":
    sys.exit(main())
