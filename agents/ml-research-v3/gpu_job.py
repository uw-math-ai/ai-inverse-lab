"""One V3 harness experiment on a GPU subagent (started by gpu_swarm.py through platform_swarm.gpu_run).

The parent stages this folder (read-only here, at /run/parent-files): a copy of the mlharness package,
job.json with @@IN@@ / @@WORK@@ placeholders, dispatch.json and the files the job references. This
script fills in the paths, runs the harness's isolated runner on CUDA device 0 (CPU if no GPU is visible,
so it can be tested locally) and copies the results to /output:

    job__result.json, job__val_pred.npy, job__val_idx.npy    experiment result and predictions
    final__*                                                 exported model files (final export only)
    gpu_status.json                                          device, timing, runner exit code

Exit 0 when the runner wrote a result (including an experiment that failed scientifically, which the
result records), nonzero when it produced none or timed out.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

IN = Path(__file__).resolve().parent


def main() -> int:
    work = Path("/work") if os.path.isdir("/work") and os.access("/work", os.W_OK) else Path(tempfile.mkdtemp())
    out = Path(os.environ.get("AGENT_OUTPUT_DIR") or "/output")
    out.mkdir(parents=True, exist_ok=True)
    job_dir, final_dir, state = work / "job", work / "final", work / "state"
    for d in (job_dir, final_dir, state):
        d.mkdir(parents=True, exist_ok=True)
    timeout = float(json.loads((IN / "dispatch.json").read_text(encoding="utf-8"))["timeout"])
    text = (IN / "job.json").read_text(encoding="utf-8")
    text = text.replace("@@IN@@", json.dumps(IN.as_posix())[1:-1]).replace("@@WORK@@", json.dumps(work.as_posix())[1:-1])
    job = json.loads(text)
    job["job_dir"], job["final_dir"] = str(job_dir), str(final_dir)
    info = {"job_dir": str(job_dir), "final_dir": str(final_dir), "exp_id": job.get("exp_id"), "mode": job.get("mode"),
            "agent_gpus": os.environ.get("AGENT_GPUS"), "device": "cpu", "gpu": None, "timed_out": False}
    try:
        import torch
        info["torch"] = torch.__version__
        if torch.cuda.is_available():
            info["device"], info["gpu"] = "cuda:0", torch.cuda.get_device_name(0)
    except ImportError:
        info["torch"] = None
    job["device"] = info["device"]
    job_path = job_dir / "job.json"
    job_path.write_text(json.dumps(job), encoding="utf-8")
    threads = str(max(1, int(job.get("threads") or 1)))
    env = dict(os.environ, PYTHONPATH=str(IN), MLH_STATE_DIR=str(state), PYTHONDONTWRITEBYTECODE="1",
               PYTHONWARNINGS="ignore", OMP_NUM_THREADS=threads, MKL_NUM_THREADS=threads, OPENBLAS_NUM_THREADS=threads)
    print(f"V3 experiment {job.get('exp_id')} ({job.get('mode')}) on {info['gpu'] or info['device']}, "
          f"timeout {timeout:.0f}s", flush=True)
    print(json.dumps({"progress": 0.05}), flush=True)
    t0 = time.time()
    try:
        proc = subprocess.run([sys.executable, "-m", "mlharness.runner", str(job_path)], cwd=str(work), env=env,
                              capture_output=True, text=True, timeout=timeout)
        info["runner_exit"] = proc.returncode
        if proc.stderr:
            print(proc.stderr[-3000:], flush=True)
    except subprocess.TimeoutExpired:
        info["timed_out"] = True
    info["seconds"] = round(time.time() - t0, 3)
    for name in ("result.json", "val_pred.npy", "val_idx.npy"):
        if (job_dir / name).is_file():
            shutil.copyfile(job_dir / name, out / f"job__{name}")
    for path in sorted(final_dir.iterdir()):
        if path.is_file():
            shutil.copyfile(path, out / f"final__{path.name}")
    (out / "gpu_status.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    print(json.dumps({"progress": 1.0}), flush=True)
    ok = (job_dir / "result.json").is_file() and not info["timed_out"]
    print(f"runner {'finished' if ok else 'produced no result'} in {info['seconds']}s", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
