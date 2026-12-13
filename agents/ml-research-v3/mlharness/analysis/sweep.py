"""Parameter sweeps over specs (network size, noise, prior dimension, partial data, ...).

A sweep expands ``--grid dotted.key=v1,v2`` axes over a base spec, writes one derived spec per
point, projects its cost before anything runs, optionally launches each point as an ordinary
harness run (one run directory per point), and collects final metrics into one table. Each point is
a normal, independently resumable run; the sweep adds no new evaluation protocol.

Cost projection times a small simulator batch and extrapolates linearly (dataset generation time and
size). It is an estimate: it excludes training, which depends on the methods the research program
chooses, and reports the spec's own compute / wall budgets for that part.
"""
from __future__ import annotations

import copy
import csv
import itertools
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import yaml


def _parse_value(text: str):
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError:
        return text


def parse_grid(items: list[str]) -> dict:
    """['simulator.params.graph.n=4,6,8', 'simulator.params.noise=0,0.01'] -> {key: [values]}.

    Use ';' instead of ',' to separate values that themselves contain commas (e.g. lists)."""
    grid = {}
    for item in items or []:
        if "=" not in item:
            raise ValueError(f"grid axis {item!r} must look like dotted.key=v1,v2")
        key, vals = item.split("=", 1)
        sep = ";" if ";" in vals else ","
        grid[key.strip()] = [_parse_value(v.strip()) for v in vals.split(sep) if v.strip() != ""]
    return grid


def parse_set(items: list[str]) -> dict:
    """['params.graph.n=12', 'params.prior={kind: grf, k: 8}'] -> {key: value} (one YAML value each)."""
    out = {}
    for item in items or []:
        if "=" not in item:
            raise ValueError(f"override {item!r} must look like dotted.key=value")
        key, val = item.split("=", 1)
        out[key.strip()] = _parse_value(val.strip())
    return out


def set_dotted(d: dict, key: str, value):
    parts = key.split(".")
    cur = d
    for p in parts[:-1]:
        if not isinstance(cur.get(p), dict):
            cur[p] = {}
        cur = cur[p]
    cur[parts[-1]] = value


def get_dotted(d: dict, key: str, default=None):
    cur = d
    for p in key.split("."):
        if not isinstance(cur, dict) or p not in cur:
            return default
        cur = cur[p]
    return cur


def _tag(point: dict) -> str:
    bits = []
    for k, v in point.items():
        short = k.split(".")[-1]
        val = json.dumps(v) if isinstance(v, (list, dict)) else str(v)
        bits.append(f"{short}-{re.sub(r'[^A-Za-z0-9.]+', '_', val).strip('_')}")
    return "__".join(bits) or "base"


def expand(base_raw: dict, grid: dict) -> list[tuple[str, dict, dict]]:
    """Cartesian product -> [(tag, point, raw spec)]. Each point gets a distinct name."""
    keys = list(grid)
    out = []
    for combo in itertools.product(*(grid[k] for k in keys)) if keys else [()]:
        point = dict(zip(keys, combo))
        raw = copy.deepcopy(base_raw)
        for k, v in point.items():
            set_dotted(raw, k, v)
        tag = _tag(point)
        raw["name"] = f"{base_raw.get('name', 'sweep')}__{tag}"
        out.append((tag, point, raw))
    return out


def project_cost(raw: dict, probe_n: int = 32) -> dict:
    """Time a small simulator batch and extrapolate dataset generation time / size for one point."""
    from ..simulators import get_simulator
    sim = get_simulator(raw.get("simulator") or {})
    d = raw.get("data") or {}
    n_total = int(d.get("n_train", 2000)) + int(d.get("n_val", 500)) + int(d.get("n_test", 500))
    shift_n = int((raw.get("evaluation") or {}).get("shift_n", 300))
    shift_sets = (raw.get("evaluation") or {}).get("shift_sets") or []
    n_total += shift_n * (len(shift_sets) if isinstance(shift_sets, list) else 1)
    sim.generate(2, 54321)                      # warm-up: imports, cached operators
    t0 = time.perf_counter()
    X, y = sim.generate(probe_n, 12345)
    gen = (time.perf_counter() - t0) / probe_n
    jac_s = None
    jm = sim.jacobian_model()
    if jm is not None:
        t0 = time.perf_counter()
        jm(np.asarray(y[:2], float))
        jac_s = (time.perf_counter() - t0) / 2
    bytes_per = X.dtype.itemsize * X.shape[1] + y.dtype.itemsize * (y.shape[1] if y.ndim > 1 else 1)
    b = raw.get("budget") or {}
    return {"samples": n_total, "n_features": int(X.shape[1]), "target_dim": int(y.shape[1] if y.ndim > 1 else 1),
            "feature_dtype": str(X.dtype), "generation_seconds_est": round(gen * n_total, 2),
            "dataset_gb_est": round(bytes_per * n_total / 1e9, 4),
            "exact_jacobian_seconds_per_sample": None if jac_s is None else round(jac_s, 4),
            "training_budget_compute_seconds": b.get("compute_seconds"), "training_budget_wall_seconds": b.get("wall_seconds"),
            "note": "linear extrapolation from a small batch; training cost is bounded by the spec budget, not estimated"}


def plan(base_raw: dict, grid: dict, out_dir: Path, probe_n: int = 32, with_costs: bool = True) -> list[dict]:
    out_dir = Path(out_dir)
    (out_dir / "specs").mkdir(parents=True, exist_ok=True)
    rows = []
    for tag, point, raw in expand(base_raw, grid):
        path = out_dir / "specs" / f"{tag}.yaml"
        path.write_text(yaml.safe_dump(raw, sort_keys=False), encoding="utf-8")
        row = {"tag": tag, "point": point, "spec": str(path), "run_dir": str(out_dir / "runs" / tag)}
        if with_costs:
            try:
                row["cost"] = project_cost(raw, probe_n)
            except Exception as exc:          # a bad point is reported, not fatal for the sweep
                row["cost"] = {"error": f"{type(exc).__name__}: {exc}"}
        rows.append(row)
    total = {"points": len(rows),
             "generation_seconds_est": round(sum((r.get("cost") or {}).get("generation_seconds_est") or 0 for r in rows), 1),
             "dataset_gb_est": round(sum((r.get("cost") or {}).get("dataset_gb_est") or 0 for r in rows), 3),
             "training_budget_compute_seconds": sum((r.get("cost") or {}).get("training_budget_compute_seconds") or 0
                                                     for r in rows)}
    (out_dir / "sweep_plan.json").write_text(json.dumps({"grid": grid, "points": rows, "total": total}, indent=2,
                                                       default=str), encoding="utf-8")
    return rows


def run(rows: list[dict], backend: str | None = None, python_exe: str | None = None, resume: bool = False,
        extra_args: list[str] | None = None) -> list[dict]:
    """Launch each point as `python -m mlharness run` (sequential; each point uses the spec's own workers)."""
    from .. import HARNESS_ROOT
    results = []
    for row in rows:
        cmd = [python_exe or sys.executable, "-m", "mlharness", "run", "--spec", row["spec"], "--run-dir", row["run_dir"]]
        if backend:
            cmd += ["--backend", backend]
        if resume and Path(row["run_dir"]).exists():
            cmd += ["--resume"]
        cmd += list(extra_args or [])
        t0 = time.time()
        proc = subprocess.run(cmd, cwd=str(HARNESS_ROOT))
        results.append({"tag": row["tag"], "returncode": proc.returncode, "seconds": round(time.time() - t0, 1)})
    return results


def collect(out_dir: Path, modulus_axis: str | None = None, metric: str = "rel_l2") -> dict:
    """Gather final metrics of every point into sweep_summary.{json,csv}; optionally fit error moduli."""
    out_dir = Path(out_dir)
    plan_doc = json.loads((out_dir / "sweep_plan.json").read_text(encoding="utf-8"))
    rows = []
    for p in plan_doc["points"]:
        man_path = Path(p["run_dir"]) / "final" / "manifest.json"
        row = {"tag": p["tag"], **{k: v for k, v in p["point"].items()}}
        if man_path.exists():
            man = json.loads(man_path.read_text(encoding="utf-8"))
            for k, v in (man.get("test") or {}).items():
                row[f"test_{k}"] = v
            for k, v in (man.get("test_group_rel_l2") or {}).items():
                row[f"test_rel_l2_{k}"] = v
            for name, sh in (man.get("shift") or {}).items():
                if isinstance(sh, dict) and sh.get(metric) is not None:
                    row[f"shift_{name}_{metric}"] = sh[metric]
            row["members"] = ";".join(str(m.get("method") or m.get("kind")) for m in man.get("members") or [])
            row["status"] = "blocked" if man.get("final_evaluation_blocked") else "final"
        else:
            row["status"] = "missing"
        rows.append(row)
    summary = {"rows": rows}
    if modulus_axis:
        from .stability import fit_modulus
        others = [k for k in plan_doc["grid"] if k != modulus_axis]
        fits = {}
        for key, grp in itertools.groupby(sorted(rows, key=lambda r: json.dumps([r.get(k) for k in others], default=str)),
                                          key=lambda r: json.dumps([r.get(k) for k in others], default=str)):
            g = [r for r in grp if r.get(f"test_{metric}") is not None]
            fits[key] = fit_modulus([r.get(modulus_axis) for r in g], [r[f"test_{metric}"] for r in g])
        summary["modulus_fits"] = {"axis": modulus_axis, "group_by": others, "fits": fits}
    (out_dir / "sweep_summary.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    cols = sorted({k for r in rows for k in r}, key=lambda c: (c != "tag", c))
    with open(out_dir / "sweep_summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({k: (json.dumps(v) if isinstance(v, (list, dict)) else v) for k, v in r.items()})
    return summary
