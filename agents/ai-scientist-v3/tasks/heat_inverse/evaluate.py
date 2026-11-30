"""Evaluator for the 1-D heat-equation inverse problem (initial-condition recovery).

Usage: python evaluate.py --program_path <candidate.py> --results_dir <dir>

The candidate module must define ``solve(problem: dict) -> array of shape (n_grid,)``.
Environment (optional): AGSCI_SEED (replication seed, default 0), AGSCI_EVAL_SPLIT
("search" -> validation instances, "final" -> disjoint held-out instances).

Writes metrics.json (combined_score = mean over instances of max(0, 1 - relative L2 error)),
correct.json, evaluation_evidence.json (per-instance records) and extra.npz (truth and estimates).
"""
import argparse
import importlib.util
import json
import multiprocessing as mp
import os
import sys
import time
import traceback
from queue import Empty

import numpy as np

PROGRAM_TIMEOUT_SECONDS = 300
N_GRID = 101
N_FINE = 2001
N_MODES = 400
N_INSTANCES = {"search": 24, "final": 48}
SEED_BASE = {"search": 1_000, "final": 900_000}
FAMILIES = ("bumps", "steps", "smooth")


def make_truth(rng, family):
    """Ground-truth initial condition as a vectorized function on [0, 1], zero near the boundary."""
    if family == "bumps":
        k = int(rng.integers(1, 4))
        c = rng.uniform(0.2, 0.8, k)
        w = rng.uniform(0.03, 0.12, k)
        a = rng.uniform(0.5, 1.5, k) * rng.choice([-1.0, 1.0], k)
        return lambda x: sum(a[i] * np.exp(-0.5 * ((x - c[i]) / w[i]) ** 2) for i in range(k)) * _window(x)
    if family == "steps":
        k = int(rng.integers(1, 4))
        edges = np.sort(rng.uniform(0.15, 0.85, 2 * k))
        a = rng.uniform(0.5, 1.5, k) * rng.choice([-1.0, 1.0], k)
        return lambda x: sum(a[i] * ((x >= edges[2 * i]) & (x < edges[2 * i + 1])) for i in range(k)).astype(float)
    coefs = rng.normal(0.0, 1.0, 6) / (1.0 + np.arange(6)) ** 1.5
    return lambda x: sum(coefs[j] * np.sin((j + 1) * np.pi * x) for j in range(6))


def _window(x):
    return np.clip(np.minimum(x, 1 - x) / 0.08, 0.0, 1.0) ** 2


def make_instance(split, replication, index):
    rng = np.random.default_rng(SEED_BASE[split] + 10_000 * int(replication) + index)
    family = FAMILIES[index % len(FAMILIES)]
    f = make_truth(rng, family)
    kappa = float(rng.uniform(0.005, 0.02))
    m, k = int(rng.integers(10, 17)), int(rng.integers(4, 8))
    sensor_x = np.sort(rng.uniform(0.03, 0.97, m))
    times = np.sort(rng.uniform(0.0015, 0.04, k))
    fine = np.linspace(0.0, 1.0, N_FINE)
    modes = np.arange(1, N_MODES + 1)
    basis = np.sin(np.pi * np.outer(modes, fine))
    coef = 2.0 * np.trapezoid(f(fine)[None, :] * basis, fine, axis=1)
    decay = np.exp(-kappa * (np.pi * modes) ** 2 * times[:, None])           # (k, modes)
    u = (decay * coef[None, :]) @ np.sin(np.pi * np.outer(modes, sensor_x))   # (k, m)
    sigma = float(rng.uniform(0.005, 0.02) * max(np.max(np.abs(u)), 1e-8))
    obs = u + sigma * rng.standard_normal(u.shape)
    grid = np.linspace(0.0, 1.0, N_GRID)
    problem = {"grid": grid, "sensor_x": sensor_x, "times": times, "observations": obs,
               "kappa": kappa, "noise_std": sigma}
    return problem, f(grid), family


def load_function(program_path, name):
    program_dir = os.path.dirname(os.path.abspath(program_path))
    if program_dir not in sys.path:
        sys.path.insert(0, program_dir)
    spec = importlib.util.spec_from_file_location("program_module", program_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {program_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["program_module"] = module
    spec.loader.exec_module(module)
    return getattr(module, name)


def _worker(program_path, problems, queue):
    try:
        solve = load_function(program_path, "solve")
        out = []
        for problem in problems:
            t0 = time.time()
            est = solve({k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in problem.items()})
            out.append((np.asarray(est, dtype=float).tolist(), time.time() - t0))
        queue.put({"ok": True, "result": out})
    except Exception as exc:  # noqa: BLE001 - report any candidate failure
        queue.put({"ok": False, "error": str(exc), "traceback": traceback.format_exc()})


def run_candidate(program_path, problems):
    ctx = mp.get_context("fork" if "fork" in mp.get_all_start_methods() else "spawn")
    queue = ctx.Queue(maxsize=1)
    proc = ctx.Process(target=_worker, args=(program_path, problems, queue))
    proc.start()
    deadline = time.time() + PROGRAM_TIMEOUT_SECONDS
    payload = None
    while time.time() < deadline:
        try:
            payload = queue.get(timeout=0.5)
            break
        except Empty:
            if not proc.is_alive():
                try:
                    payload = queue.get(timeout=1.0)
                except Empty:
                    payload = None
                break
    proc.join(5)
    if proc.is_alive():
        proc.kill()
        proc.join(1)
    if payload is None:
        raise RuntimeError(f"candidate timed out after {PROGRAM_TIMEOUT_SECONDS} s or exited without a result")
    if not payload.get("ok"):
        raise RuntimeError(f"{payload.get('error')}\n{payload.get('traceback', '')}".strip())
    return payload["result"]


def main(program_path, results_dir):
    os.makedirs(results_dir, exist_ok=True)
    split = os.environ.get("AGSCI_EVAL_SPLIT", "search")
    split = split if split in N_INSTANCES else "search"
    replication = int(os.environ.get("AGSCI_SEED", "0") or 0)
    instances = [make_instance(split, replication, i) for i in range(N_INSTANCES[split])]
    problems = [p for p, _, _ in instances]
    correct, message, metrics, episodes = False, None, {"combined_score": 0.0}, []
    try:
        outputs = run_candidate(program_path, problems)
        scores, errors, truths, ests = [], [], [], []
        for i, ((problem, truth, family), (est, seconds)) in enumerate(zip(instances, outputs)):
            est = np.asarray(est, dtype=float)
            if est.shape != (N_GRID,) or not np.all(np.isfinite(est)):
                raise ValueError(f"instance {i}: estimate must be a finite array of shape ({N_GRID},), got {est.shape}")
            err = float(np.linalg.norm(est - truth) / max(np.linalg.norm(truth), 1e-12))
            score = max(0.0, 1.0 - err)
            scores.append(score)
            errors.append(err)
            truths.append(truth)
            ests.append(est)
            episodes.append({"seed": SEED_BASE[split] + 10_000 * replication + i, "score": score, "correct": True,
                             "duration_seconds": round(float(seconds), 4), "family": family,
                             "relative_error": err, "kappa": problem["kappa"], "noise_std": problem["noise_std"],
                             "n_sensors": int(len(problem["sensor_x"])), "n_times": int(len(problem["times"]))})
        fam = {f: float(np.mean([s for s, e in zip(scores, episodes) if e["family"] == f])) for f in FAMILIES}
        metrics = {"combined_score": float(np.mean(scores)),
                   "public": {"mean_relative_error": float(np.mean(errors)),
                              "median_relative_error": float(np.median(errors)),
                              "score_by_family": fam, "n_instances": len(scores), "split": split},
                   "private": {"replication": replication}}
        np.savez_compressed(os.path.join(results_dir, "extra.npz"), truth=np.array(truths), estimate=np.array(ests),
                            grid=problems[0]["grid"], families=np.array([e["family"] for e in episodes]))
        correct, message = True, "all estimates finite with the required shape"
    except Exception as exc:  # noqa: BLE001
        message = f"Execution error: {exc}"
        print(message, file=sys.stderr)
    with open(os.path.join(results_dir, "metrics.json"), "w") as fh:
        json.dump(metrics, fh, indent=2)
    with open(os.path.join(results_dir, "correct.json"), "w") as fh:
        json.dump({"correct": correct, "message": message}, fh, indent=2)
    if episodes:
        with open(os.path.join(results_dir, "evaluation_evidence.json"), "w") as fh:
            json.dump({"schema_version": 1, "episodes": episodes}, fh, indent=2)
    print(f"split={split} replication={replication} correct={correct} combined_score={metrics['combined_score']:.6f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Heat-equation inverse problem evaluator")
    parser.add_argument("--program_path", required=True)
    parser.add_argument("--results_dir", required=True)
    args = parser.parse_args()
    main(args.program_path, args.results_dir)
