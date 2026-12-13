"""Stability measurements for inverse problems with an exact (or finite-difference) Jacobian.

These produce *reference measurements* (linearised sensitivity, empirical error laws), not verdicts:
a fitted modulus from a handful of noise levels is weak evidence, and the linearised analysis holds
only near the sampled parameters. Every result carries the inputs needed to reproduce it.

  jacobian_profile   singular spectrum, conditioning, per-parameter sensitivity and linearised
                     Cramér–Rao standard deviations at prior draws, grouped (e.g. by edge depth),
                     plus the same restricted to a low-dimensional prior basis when one exists.
  fit_modulus        fit error(delta) to Lipschitz / Hölder / logarithmic laws; compare by AIC.
  depth_profile      error grouped by depth and the fitted per-layer growth factor.
"""
from __future__ import annotations

import math

import numpy as np


def _group_stats(values: np.ndarray, groups: dict | None) -> dict | None:
    if not groups:
        return None
    out = {}
    for name, idx in groups.items():
        idx = np.asarray(idx, int)
        if idx.size:
            v = values[idx]
            out[name] = {"median": float(np.median(v)), "min": float(np.min(v)), "max": float(np.max(v)),
                         "n": int(idx.size)}
    return out


def jacobian_profile(simulator_cfg: dict, n_samples: int = 8, seed: int = 0, rcond: float = 1e-13) -> dict:
    """Linearised stability of the simulator's forward map at ``n_samples`` prior draws."""
    from ..simulators import get_simulator
    sim = get_simulator(simulator_cfg)
    jac = sim.jacobian_model()
    fwd = sim.forward_model()
    if fwd is None:
        return {"available": False, "reason": "simulator has no forward model"}
    rng = np.random.default_rng(seed)
    if hasattr(sim, "sample_parameters"):
        theta = np.asarray(sim.sample_parameters(n_samples, rng), float)
    else:
        info = sim.problem_info() or {}
        if info.get("lower") is None:
            return {"available": False, "reason": "no prior sampler or parameter bounds"}
        theta = rng.uniform(info["lower"], info["upper"], size=(n_samples, len(info["lower"])))
    if jac is not None:
        J = np.asarray(jac(theta), float)
        method = "exact"
    else:
        from ..problem import fd_jacobian
        J = fd_jacobian(fwd, theta)
        method = "central_difference"
    info = sim.problem_info() or {}
    sigma = info.get("noise_std")
    groups = info.get("target_groups")
    p = J.shape[2]
    svals, crb, sens, ranks = [], [], [], []
    for s in range(len(J)):
        U, S, Vt = np.linalg.svd(J[s], full_matrices=False)
        svals.append(S)
        keep = S > rcond * S[0]
        ranks.append(int(keep.sum()))
        # linearised CRB std per parameter for unit-variance noise: sqrt(diag(V S^-2 V^T)) on the kept subspace
        crb.append(np.sqrt(np.einsum("ki,k->i", Vt[keep] ** 2, 1.0 / S[keep] ** 2)))
        sens.append(np.linalg.norm(J[s], axis=0))
    svals = np.array(svals)
    crb = np.median(np.array(crb), axis=0) * (float(sigma) if sigma else 1.0)
    sens = np.median(np.array(sens), axis=0)
    smax, smin = svals[:, 0], svals[:, -1]
    out = {"available": True, "jacobian": method, "n_samples": int(n_samples), "seed": int(seed),
           "n_params": int(p), "n_observations": int(J.shape[1]),
           "numerical_rank_median": float(np.median(ranks)),
           "singular_values_log10_median": np.log10(np.maximum(np.median(svals, axis=0), 1e-300)).round(4).tolist(),
           "condition_number_median": float(np.median(smax / np.maximum(smin, 1e-300))),
           "inverse_lipschitz_linearised_median": float(np.median(1.0 / np.maximum(smin, 1e-300))),
           "noise_std": sigma, "crb_scaled_by_noise_std": bool(sigma),
           "crb_std_by_group": _group_stats(crb, groups), "sensitivity_by_group": _group_stats(sens, groups),
           "crb_rel_l2_estimate": float(np.linalg.norm(crb) / np.linalg.norm(np.median(theta, axis=0)))}
    basis = sim.prior_basis() if hasattr(sim, "prior_basis") else None
    prior = (simulator_cfg.get("params") or {}).get("prior") or {}
    if basis is not None and prior.get("kind") == "grf":
        lo, hi = float(prior.get("low", 0.5)), float(prior.get("high", 2.0))
        u = (theta - lo) / (hi - lo)
        dtheta_dfield = (hi - lo) * u * (1.0 - u)                       # sigmoid'
        Jk = np.einsum("smp,sp,pk->smk", J, dtheta_dfield, basis)
        sk = np.array([np.linalg.svd(Jk[s], compute_uv=False) for s in range(len(Jk))])
        out["prior_restricted"] = {
            "prior_dimension": int(basis.shape[1]),
            "singular_values_log10_median": np.log10(np.maximum(np.median(sk, axis=0), 1e-300)).round(4).tolist(),
            "condition_number_median": float(np.median(sk[:, 0] / np.maximum(sk[:, -1], 1e-300))),
            "inverse_lipschitz_linearised_median": float(np.median(1.0 / np.maximum(sk[:, -1], 1e-300))),
            "note": "Jacobian w.r.t. the k prior coefficients (chain rule through the sigmoid link)"}
    return out


# ---------------------------------------------------------------------------------------------
# empirical moduli
# ---------------------------------------------------------------------------------------------
def _lsq(A, y):
    coef, *_ = np.linalg.lstsq(A, y, rcond=None)
    rss = float(np.sum((A @ coef - y) ** 2))
    return coef, rss


def fit_modulus(delta, error) -> dict:
    """Fit error = c0 + c1 * omega(delta) for omega in {delta, delta^alpha, 1/|log delta|^beta}.

    Nonlinear exponents are fitted by grid search; models are ranked by AIC (lower is better). With
    fewer than ~5 distinct noise levels the comparison is indicative only, and this is reported."""
    d = np.asarray(delta, float)
    e = np.asarray(error, float)
    m = np.isfinite(d) & np.isfinite(e) & (d > 0)
    d, e = d[m], e[m]
    n = len(d)
    if n < 3:
        return {"available": False, "reason": f"need >= 3 positive noise levels, got {n}"}

    def aic(rss, k):
        return float(n * math.log(max(rss, 1e-300) / n) + 2 * k)

    fits = {}
    coef, rss = _lsq(np.stack([np.ones(n), d], 1), e)
    fits["lipschitz"] = {"c0": float(coef[0]), "c1": float(coef[1]), "rss": rss, "aic": aic(rss, 2)}
    best = None
    for a in np.linspace(0.02, 1.0, 50):
        coef, rss = _lsq(np.stack([np.ones(n), d ** a], 1), e)
        if best is None or rss < best[2]:
            best = (a, coef, rss)
    fits["holder"] = {"alpha": float(best[0]), "c0": float(best[1][0]), "c1": float(best[1][1]),
                      "rss": best[2], "aic": aic(best[2], 3)}
    if np.all(d < 1):
        best = None
        for b in np.linspace(0.1, 4.0, 40):
            coef, rss = _lsq(np.stack([np.ones(n), 1.0 / np.abs(np.log(d)) ** b], 1), e)
            if best is None or rss < best[2]:
                best = (b, coef, rss)
        fits["logarithmic"] = {"beta": float(best[0]), "c0": float(best[1][0]), "c1": float(best[1][1]),
                               "rss": best[2], "aic": aic(best[2], 3)}
    ranking = sorted(fits, key=lambda k: fits[k]["aic"])
    return {"available": True, "n_points": int(n), "fits": fits, "ranking_by_aic": ranking,
            "caveat": ("indicative only: fewer than 5 noise levels" if len(np.unique(d)) < 5 else
                       "AIC ranks the supplied laws; it does not establish the true modulus")}


def depth_profile(y, p, edge_depth) -> dict:
    """rel_l2 per depth and the fitted geometric growth factor of error with depth."""
    y2 = np.asarray(y, float).reshape(len(y), -1)
    p2 = np.asarray(p, float).reshape(len(p), -1)
    depth = np.asarray(edge_depth, int)
    rows = []
    for d in np.unique(depth):
        idx = depth == d
        den = np.linalg.norm(y2[:, idx])
        rows.append({"depth": int(d), "n_targets": int(idx.sum()),
                     "rel_l2": float(np.linalg.norm(p2[:, idx] - y2[:, idx]) / (den if den > 0 else 1.0))})
    out = {"by_depth": rows}
    ds = np.array([r["depth"] for r in rows], float)
    es = np.array([r["rel_l2"] for r in rows], float)
    ok = es > 0
    if ok.sum() >= 2:
        slope, intercept = np.polyfit(ds[ok], np.log10(es[ok]), 1)
        out["log10_error_slope_per_layer"] = float(slope)
        out["error_growth_factor_per_layer"] = float(10 ** slope)
    return out
