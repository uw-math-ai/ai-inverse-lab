"""Runs candidate code away from this process, which holds the credentials and the answers.

On the platform every job is a subagent with no network and no account: PyTorch code on a GPU server, NumPy code
on the worker agent. Elsewhere (local tests) it is a subprocess with a scrubbed environment.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "kit"
GRAPHS = ROOT.parent / "shared" / "autodata_core" / "graphs.py"
WORKER = "inverse-operator-swarm-worker"
sys.path[:0] = [str(KIT), str(ROOT.parent / "shared")]
from job import encode  # noqa: E402


def needs_torch(code) -> bool:
    return re.search(r"\b(torch|nets)\b", code) is not None


class Jobs:
    def __init__(self, swarm=None, cpu_slots=3, max_jobs=400, log=print):
        self.swarm, self.log, self.max_jobs = swarm, log, max_jobs
        self.server, gpus = None, 0
        if swarm:
            found = swarm.gpu_servers()
            if found:
                self.server, gpus = found[0].get("label") or found[0].get("id"), int(found[0].get("gpus") or 1)
        self.can_torch = bool(gpus) or not swarm
        self.slots = {True: threading.BoundedSemaphore(max(gpus, 1)), False: threading.BoundedSemaphore(cpu_slots)}
        self.parallel = gpus + cpu_slots if swarm else 1
        self.count, self._lock = 0, threading.Lock()

    def left(self) -> int:
        return self.max_jobs - self.count

    def run(self, code, sets, *, seconds, seed, regimes, weights, save_model=False) -> dict:
        """Train and predict. Returns {ok, error, predictions, ms_per_instance, model_path, infra}."""
        torch = needs_torch(code)
        if torch and not self.can_torch:
            return {"ok": False, "infra": True, "error": "this method needs PyTorch, but no GPU server was approved"}
        with self._lock:
            self.count += 1
            name = f"job-{self.count:04d}"
        hard = int(seconds * 1.5 + 420)
        folder = Path(tempfile.mkdtemp(prefix=f"ios_{name}_"))
        for path in [*KIT.glob("*.py"), GRAPHS]:
            shutil.copyfile(path, folder / path.name)
        (folder / "method.py").write_text(code, encoding="utf-8")
        (folder / "eval.json").write_text(json.dumps({k: [encode(i) for i in v] for k, v in sets.items()}), encoding="utf-8")
        (folder / "job.json").write_text(json.dumps({"seconds": seconds, "hard_seconds": hard, "seed": seed, "torch": torch,
                                                     "regimes": regimes, "weights": weights, "save_model": save_model}), encoding="utf-8")
        try:
            with self.slots[torch]:
                return (self._subagent if self.swarm else self._local)(name, folder, torch, hard)
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    def _subagent(self, name, folder, torch, hard):
        argv = ["python", "/run/parent-files/job.py"]
        where = {"gpus": 1, "server": self.server} if torch else {"agent": WORKER, "connection": "none"}
        self.swarm.spawn(name, command=argv, files=folder, timeout_seconds=hard + 240, datasets=[], **where)
        final = {"status": "unknown"}
        try:
            for final in self.swarm.wait([name], timeout=hard + 7200):      # includes waiting for a free GPU
                pass
        except TimeoutError:
            self.swarm.cancel(name)
            return {"ok": False, "infra": True, "error": "the job never started or finished"}
        if final.get("status") == "rejected":
            return {"ok": False, "infra": True, "error": f"rejected: {final.get('error')}"}
        out = self._collect(self.swarm.output_dir(name))
        if out["error"] == "no status written":       # killed from outside: memory or time
            out["error"] = f"{final.get('status')}: {str(final.get('error') or '')[:200]} {str(final.get('log_tail') or '')[-1200:]}"
        return out

    def _local(self, name, folder, torch, hard):
        out = folder / "out"
        out.mkdir()
        keep = ("PATH", "SYSTEMROOT", "TEMP", "TMP", "HOME", "USERPROFILE", "NUMBER_OF_PROCESSORS", "WINDIR")
        env = {k: v for k, v in os.environ.items() if k.upper() in keep} | {"AGENT_OUTPUT_DIR": str(out)}
        p = subprocess.run([sys.executable, str(folder / "job.py")], env=env, capture_output=True, text=True, errors="replace")
        result = self._collect(out)
        if result["error"] == "no status written":
            result["error"] = (p.stdout + p.stderr)[-1500:]
        return result

    @staticmethod
    def _collect(out) -> dict:
        res = {"ok": False, "error": "no status written", "predictions": {}, "infra": False}
        try:
            res.update(json.loads((out / "status.json").read_text(encoding="utf-8")))
            if res["ok"]:
                res["predictions"] = json.loads((out / "predictions.json").read_text(encoding="utf-8"))
            if (out / "model.pkl").is_file():          # bytes only: the parent never unpickles candidate output
                res["model_bytes"] = (out / "model.pkl").read_bytes()
        except (OSError, ValueError) as exc:
            if (out / "status.json").exists():
                res.update(ok=False, error=f"unreadable output: {type(exc).__name__}")
        return res
