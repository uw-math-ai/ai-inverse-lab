"""Orchestrator toolbox for V3: problem variants and analysis tools.

The orchestrator never edits harness code. It *uses* these tools through program actions:

* ``define_variant``  creates a new development problem instance by overriding simulator parameters
  (e.g. network size, noise, prior, partial data) inside an envelope the spec author declares in
  ``program.variants``. A variant has train and validation splits only: the final held-out split
  always belongs to the base problem, so variant evidence is development evidence.
* study arms may name ``variant: <id>`` (train and validate on that variant) and
  ``evaluate_on: [<variant id> | "base", ...]`` (also predict those variants' validation splits with
  the arm's fitted model, which measures noise / size transfer).
* ``analyze`` runs a registered analysis tool (stability profile, cost projection, modulus fit,
  depth profile, variant comparison) and records the result as program evidence.

Arms on different variants never pass matched-comparison checks: their row identity includes the
variant's dataset identity. Analysis results are measurements with stated caveats, not verdicts.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import time
from pathlib import Path

import numpy as np

FORBIDDEN_KEYS = ("path", "function")         # never let a variant load other code
VARIANT_DEFAULTS = {"enabled": True, "allowed": "all", "max_variants": 8, "max_samples": None}

TOOLS = {
    "cost_projection": {"args": {"overrides": "{dotted simulator key: value} (optional)", "n_train": "int",
                                 "n_val": "int"},
                        "does": "times a small simulator batch and extrapolates generation time and dataset size "
                                "for a variant before defining it, and estimates the training time of the "
                                "structured torch arms there (from this run's measured GPU runtimes once they "
                                "exist)"},
    "stability_profile": {"args": {"variant": "variant id or 'base' (default base)", "samples": "int <= 16",
                                   "seed": "int"},
                          "does": "linearised forward-map stability at prior draws: Jacobian singular values, "
                                  "condition number, Cramér–Rao std and sensitivity per target group, and the "
                                  "same restricted to the prior basis when the simulator has one; needs forward access"},
    "depth_profile": {"args": {"arm": "executed arm id"},
                      "does": "validation error per target group whose name ends in an integer (e.g. depth_0, "
                              "depth_1, ...) and the fitted geometric growth factor across groups"},
    "fit_modulus": {"args": {"arms": "list of executed arm ids (>= 3)", "axis": "dotted simulator key, e.g. "
                             "params.noise", "metric": "validation metric (default primary)"},
                    "does": "fits validation error vs the axis value of each arm's problem to Lipschitz, Hölder "
                            "and logarithmic laws and ranks them by AIC (indicative with < 5 levels)"},
    "compare_variants": {"args": {"arms": "list of executed arm ids", "axes": "dotted simulator keys to tabulate"},
                         "does": "one table of arm, method, problem settings, validation metrics, grouped "
                                 "validation error and transfer results"},
}


def _get(d, dotted, default=None):
    cur = d
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return default
        cur = cur[part]
    return cur


def _set(d, dotted, value):
    parts = dotted.split(".")
    cur = d
    for part in parts[:-1]:
        if not isinstance(cur.get(part), dict):
            cur[part] = {}
        cur = cur[part]
    cur[parts[-1]] = copy.deepcopy(value)


def _key(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()[:16]


class VariantManager:
    """Owns ``program['variants']`` records and their development datasets."""

    def __init__(self, spec, run_dir, base_sim_cfg, records: dict, cache_dir: Path | None = None):
        from .. import STATE_ROOT   # [agents/ml-research-v3] the source tree is read-only
        self.spec = spec
        self.cfg = {**VARIANT_DEFAULTS, **((spec.program or {}).get("variants") or {})}
        self.base = copy.deepcopy(base_sim_cfg)
        self.records = records
        self.dir = Path(run_dir) / "data" / "variants"
        self.cache = Path(cache_dir or STATE_ROOT / ".cache" / "variants")
        d = spec.data
        self.default_sizes = {"n_train": int(self.cfg.get("n_train") or d["n_train"]),
                              "n_val": int(self.cfg.get("n_val") or d["n_val"])}
        self.max_samples = int(self.cfg.get("max_samples") or (d["n_train"] + d["n_val"]))

    # -- envelope ----------------------------------------------------------------------------
    def envelope(self) -> dict:
        params = sorted((self.base.get("params") or {}).keys())
        return {"enabled": bool(self.cfg["enabled"]), "simulator": self.base.get("name"),
                "allowed_keys": self.cfg["allowed"] if self.cfg["allowed"] != "all" else
                [f"params.{p}" for p in params if p not in FORBIDDEN_KEYS] + ["params.<new key>"],
                "base_params": {k: v for k, v in (self.base.get("params") or {}).items() if k not in FORBIDDEN_KEYS},
                "max_variants": int(self.cfg["max_variants"]), "max_samples_per_variant": self.max_samples,
                "default_sizes": self.default_sizes, "defined": len(self.records)}

    def _check_overrides(self, overrides):
        if not self.cfg["enabled"]:
            raise ValueError("problem variants are disabled by the spec (program.variants.enabled)")
        if not isinstance(overrides, dict) or not overrides:
            raise ValueError("overrides must be a nonempty {dotted simulator key: value} mapping")
        allowed = self.cfg["allowed"]
        for key in overrides:
            key = key[len("simulator."):] if key.startswith("simulator.") else key
            if not key.startswith("params."):
                raise ValueError(f"override {key!r} must start with params.")
            if key.split(".")[1] in FORBIDDEN_KEYS:
                raise ValueError(f"override {key!r} is not allowed (code location)")
            if allowed != "all" and not any(key == a or key.startswith(a + ".") for a in allowed):
                raise ValueError(f"override {key!r} is outside the spec's variant envelope {allowed}")

    def config_for(self, overrides) -> dict:
        self._check_overrides(overrides)
        cfg = copy.deepcopy(self.base)
        for key, value in overrides.items():
            key = key[len("simulator."):] if key.startswith("simulator.") else key
            _set(cfg, key, value)
        return cfg

    def _sizes(self, n_train, n_val):
        sizes = {"n_train": int(n_train or self.default_sizes["n_train"]),
                 "n_val": int(n_val or self.default_sizes["n_val"])}
        if sizes["n_train"] < 10 or sizes["n_val"] < 10:
            raise ValueError("variant splits need at least 10 samples each")
        if sizes["n_train"] + sizes["n_val"] > self.max_samples:
            raise ValueError(f"variant size {sizes} exceeds max_samples_per_variant {self.max_samples}")
        return sizes

    # -- operations --------------------------------------------------------------------------
    def project(self, overrides=None, n_train=None, n_val=None) -> dict:
        from ..analysis.sweep import project_cost
        cfg = self.config_for(overrides) if overrides else copy.deepcopy(self.base)
        sizes = self._sizes(n_train, n_val)
        raw = {"simulator": cfg, "data": {**sizes, "n_test": 0}, "evaluation": {"shift_sets": []},
               "budget": self.spec.budget}
        out = project_cost(raw, probe_n=16)
        out["samples"] = sizes["n_train"] + sizes["n_val"]
        # training cost of the structured torch arms at their default 300 epochs on this problem size, from the
        # run's measured runtimes once a method has run (otherwise the CPU calibration / assumed GPU speedup)
        from .. import methods_v2 as M2
        cal = M2.runtime_calibration()
        out["training_seconds_est_300_epochs"] = {
            m: {"seconds": round(M2.estimate_seconds({"kind": "library", "method": m, "params": {"epochs": 300}},
                                                     sizes["n_val"], sizes["n_train"], out["target_dim"], None), 1),
                "basis": "measured in this run" if cal[m]["n_observed"] else
                         f"CPU calibration / assumed speedup {cal[m]['assumed_speedup']:g}x (not measured)"}
            for m in M2.STRUCTURED_SECONDS_PER_UNIT}
        out["experiment_timeout_seconds"] = self.spec.budget.get("experiment_timeout")
        return out

    def define(self, vid, overrides, n_train=None, n_val=None, rationale=None) -> dict:
        from ..simulators import get_simulator
        if not isinstance(vid, str) or not re.fullmatch(r"[A-Za-z0-9_.\-]{1,48}", vid) or vid == "base":
            raise ValueError("variant id must be 1-48 characters of [A-Za-z0-9_.-] and not 'base'")
        if vid in self.records:
            raise ValueError("variant ids are immutable; define a new id")
        if len(self.records) >= int(self.cfg["max_variants"]):
            raise ValueError(f"variant limit {self.cfg['max_variants']} reached")
        cfg = self.config_for(overrides)
        sizes = self._sizes(n_train, n_val)
        sim = get_simulator(cfg)
        seed = int(self.spec.data["seed"]) + 100003 + int(_key(vid), 16) % 100000
        data_key = _key({"sim": sim.config_hash(), "sizes": sizes, "seed": seed, "v": "variant-v3"})
        self.dir.mkdir(parents=True, exist_ok=True)
        path = self.dir / f"{vid}.npz"
        cached = self.cache / f"{data_key}.npz"
        t0 = time.time()
        if cached.exists():
            path.write_bytes(cached.read_bytes())
        else:
            X, y = sim.generate(sizes["n_train"] + sizes["n_val"], seed)
            perm = np.random.default_rng(seed + 1).permutation(len(X))
            a = sizes["n_train"]
            np.savez(path, X_train=X[perm[:a]], y_train=y[perm[:a]], X_val=X[perm[a:]], y_val=y[perm[a:]])
            self.cache.mkdir(parents=True, exist_ok=True)
            cached.write_bytes(path.read_bytes())
        with np.load(path) as z:
            n_features, target_dim = int(z["X_train"].shape[1]), int(np.prod(z["y_train"].shape[1:]) or 1)
            finite = bool(np.isfinite(z["X_train"]).all() and np.isfinite(z["X_val"]).all())
        if not finite:
            path.unlink(missing_ok=True)
            raise ValueError("variant data contain non-finite values")
        info = sim.problem_info() or {}
        record = {"id": vid, "overrides": copy.deepcopy(overrides), "simulator": cfg,
                  "simulator_hash": sim.config_hash(), "data_key": data_key, "data_path": str(path),
                  "splits": sizes, "seed": seed, "n_features": n_features, "target_dim": target_dim,
                  "feature_shape": sim.feature_shape, "generation_seconds": round(time.time() - t0, 3),
                  "facts": info.get("facts") or {}, "rationale": rationale,
                  "note": "development variant: train/validation only; the final held-out split is the base problem's"}
        self.records[vid] = record
        return record

    def resolve(self, name):
        """'base'/None -> None (base problem); otherwise the variant record."""
        if name in (None, "", "base"):
            return None
        if name not in self.records:
            raise ValueError(f"unknown variant {name!r}; define it first")
        return self.records[name]

    def sim_cfg(self, name):
        rec = self.resolve(name)
        return copy.deepcopy(self.base) if rec is None else copy.deepcopy(rec["simulator"])

    def public(self) -> dict:
        return {vid: {k: r[k] for k in ("id", "overrides", "splits", "n_features", "target_dim",
                                        "generation_seconds", "facts", "rationale")}
                for vid, r in self.records.items()}


# ---------------------------------------------------------------------------------------------
# analysis tools (run inside the scheduler process on development evidence only)
# ---------------------------------------------------------------------------------------------
def _arm_problem(sched, arm_id):
    result = sched.arm_results.get(arm_id)
    if not result or result.get("status") != "ok" or not result.get("val_pred_path"):
        raise ValueError(f"arm {arm_id!r} has no successful validation predictions")
    return result, result.get("variant")


def _numbered_groups(groups):
    out = []
    for name, idx in (groups or {}).items():
        m = re.search(r"(\d+)$", name)
        if m:
            out.append((int(m.group(1)), name, idx))
    return sorted(out)


def run_tool(sched, tool: str, args: dict) -> dict:
    from ..analysis import stability as ST
    args = dict(args or {})
    vm = sched.variants
    if tool == "cost_projection":
        return {"status": "complete", "tool": tool,
                "projection": vm.project(args.get("overrides"), args.get("n_train"), args.get("n_val"))}
    if tool == "stability_profile":
        if not sched.problem.get("forward_available"):
            return {"status": "unsupported", "tool": tool, "reason": "forward-model access is not authorised by the spec"}
        samples = max(1, min(16, int(args.get("samples", 8))))
        prof = ST.jacobian_profile(vm.sim_cfg(args.get("variant")), n_samples=samples, seed=int(args.get("seed", 0)))
        prof["singular_values_log10_median"] = _summarise(prof.get("singular_values_log10_median"))
        return {"status": "complete" if prof.get("available") else "unavailable", "tool": tool,
                "variant": args.get("variant") or "base", "profile": prof}
    if tool == "depth_profile":
        result, variant = _arm_problem(sched, args.get("arm"))
        y = sched._y_val_for(variant)
        idx = np.load(result["indices_path"]) if result.get("indices_path") and Path(result["indices_path"]).exists() \
            else np.arange(len(y))
        y = y[idx]
        p = np.load(result["val_pred_path"]).reshape(y.shape)
        groups = _numbered_groups(sched._target_groups_for(variant))
        if not groups:
            return {"status": "unsupported", "tool": tool, "reason": "problem defines no numbered target groups"}
        depth = np.zeros(int(np.prod(y.shape[1:])), int)
        for d, _, gidx in groups:
            depth[np.asarray(gidx, int)] = d
        return {"status": "complete", "tool": tool, "arm": args.get("arm"), "variant": variant or "base",
                "profile": ST.depth_profile(y, p, depth)}
    if tool == "fit_modulus":
        arms, axis = args.get("arms") or [], args.get("axis")
        metric = args.get("metric") or sched.spec.primary
        if not isinstance(arms, list) or len(arms) < 3 or not axis:
            raise ValueError("fit_modulus needs arms (>= 3 ids) and axis")
        xs, ys, rows = [], [], []
        for aid in arms:
            result, variant = _arm_problem(sched, aid)
            key = axis[len("simulator."):] if axis.startswith("simulator.") else axis
            x = _get(vm.sim_cfg(variant), key)
            yv = (result.get("val") or {}).get(metric)
            rows.append({"arm": aid, "variant": variant or "base", "axis_value": x, metric: yv})
            if isinstance(x, (int, float)) and yv is not None:
                xs.append(float(x))
                ys.append(float(yv))
        return {"status": "complete", "tool": tool, "axis": axis, "metric": metric, "points": rows,
                "fit": ST.fit_modulus(xs, ys),
                "caveat": "validation errors of separately fitted arms; differences in method or data size "
                          "between arms confound the fit"}
    if tool == "compare_variants":
        arms, axes = args.get("arms") or [], args.get("axes") or []
        rows = []
        for aid in arms:
            result = sched.arm_results.get(aid) or {}
            variant = result.get("variant")
            cfg = vm.sim_cfg(variant)
            rows.append({"arm": aid, "status": result.get("status"), "variant": variant or "base",
                         "method": (result.get("effective_method") or {}).get("method")
                         or (result.get("effective_method") or {}).get("kind"),
                         **{ax: _get(cfg, ax[len("simulator."):] if ax.startswith("simulator.") else ax) for ax in axes},
                         "val": result.get("val"), "val_group_rel_l2": result.get("val_group_rel_l2"),
                         "transfer": result.get("transfer")})
        return {"status": "complete", "tool": tool, "rows": rows}
    raise ValueError(f"unknown analysis tool {tool!r}; choose from {sorted(TOOLS)}")


def _summarise(values):
    if not values:
        return values
    v = list(values)
    return v if len(v) <= 24 else {"n": len(v), "largest": v[:8], "smallest": v[-8:]}
