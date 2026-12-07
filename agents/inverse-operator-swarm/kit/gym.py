"""The graph inverse problem: simulator, exact-physics solvers and features (NumPy only).

A random walk on a weighted graph W with kernel
    K[x, y] = dt W[x, y] / mu[x],   K[x, x] = 1 - dt (wdeg[x] / mu[x] + q[x])
is seen only on the vertices B, as first-passage counts: counts[t, i, j] of N walks from B[i] first reach B[j]
at step t + 1 (t = 0..T-1). Given W, B, q, dt, T, N, the counts and mu on B, recover mu on U = X minus B.

An instance is a dict: W (n,n), B (k,), U (m,), q (n,), dt, T, N, counts (T,k,k), mu_B (k,), and "regime".
Labelled instances also have mu_U (m,). This file is copied into every training job.
"""
from __future__ import annotations

import math

import numpy as np

try:
    import graphs                                   # inside a job: the copy next to this file
except ImportError:
    from autodata_core import graphs                # in the parent: agents/shared

LIMITS = {"n": 40, "k": 10, "T": 60, "N_min": 100, "N_max": 10_000_000}
SLACK = 2.0                                         # mu = wdeg * (1 + Uniform(0, SLACK)) in every regime
PRIOR_MEAN, PRIOR_STD = 0.648, 0.305                # mean and std of log(mu / wdeg) under that law
ERR_REF = 0.10                                      # score = exp(-relative_error / ERR_REF), as in Autodata


# ---------------------------------------------------------------- regimes and instances
def _regime(name, families, B, T, N, weights=None, q=None):
    g = {"families": families, "B": B, "mu": {"mode": "slack", "a": 0.0, "b": SLACK, "on_violation": "fix"},
         "weights": weights or {"dist": "uniform", "low": 0.3, "high": 1.0}}
    if q:
        g["q"] = q
    return {"name": name, "graphs": g, "T": T, "N": N}


REGIMES = [
    _regime("grid_boundary", {"grid": {"rows": [3, 5], "cols": [3, 5]}}, {"mode": "boundary", "max_k": 5}, [15, 40], [1e3, 1e5]),
    _regime("grid_holes", {"grid_holes": {"rows": [4, 5], "cols": [4, 5], "hole_frac": 0.2}}, {"mode": "random_k", "k": [3, 6]}, [15, 40], [1e3, 1e5]),
    _regime("tree_leaves", {"random_tree": {"n": [8, 18]}}, {"mode": "leaves", "max_k": 6}, [15, 40], [1e3, 1e5]),
    _regime("path_ends", {"path": {"n": [5, 9]}}, {"mode": "leaves"}, [15, 40], [1e4, 1e6]),
    _regime("cycle_sparse", {"cycle": {"n": [8, 14]}}, {"mode": "random_k", "k": [3, 5]}, [15, 40], [1e3, 1e5]),
    _regime("erdos_renyi", {"erdos_renyi": {"n": [8, 16], "p": [0.25, 0.4]}}, {"mode": "low_degree", "k": [3, 5]}, [15, 40], [1e3, 1e5]),
    _regime("scale_free", {"barabasi_albert": {"n": [10, 16], "m": 2}}, {"mode": "low_degree", "k": [3, 5]}, [15, 40], [1e3, 1e5]),
    _regime("geometric_killing", {"random_geometric": {"n": [10, 16], "radius": [0.4, 0.55]}}, {"mode": "random_k", "k": [3, 5]}, [15, 40], [1e3, 1e5],
            q={"mode": "localized", "center": "random", "decay": 1.0, "amplitude": 0.1}),
]
# Never used for training: an unseen graph family and larger graphs.
SHIFTED = {
    "unseen_family": [_regime("small_world", {"watts_strogatz": {"n": [10, 16], "k": 4, "beta": [0.1, 0.3]}}, {"mode": "random_k", "k": [3, 5]}, [15, 40], [1e3, 1e5])],
    "larger_graphs": [_regime("large_er", {"erdos_renyi": {"n": [20, 28], "p": [0.15, 0.25]}}, {"mode": "random_k", "k": [5, 8]}, [20, 40], [1e3, 1e5])],
}


def check_regime(r) -> dict:
    """Validated copy of a regime (raises ValueError): used for regimes proposed by a model."""
    if not isinstance(r, dict) or set(r) != {"name", "graphs", "T", "N"}:
        raise ValueError("a regime has exactly the keys name, graphs, T, N")
    (t0, t1), (n0, n1) = [int(v) for v in r["T"]], [float(v) for v in r["N"]]
    if not 1 <= t0 <= t1 <= LIMITS["T"] or not LIMITS["N_min"] <= n0 <= n1 <= LIMITS["N_max"]:
        raise ValueError("T or N range outside the limits")
    if graphs.vertex_bound(graphs.validate_graphs(r["graphs"])) > LIMITS["n"]:
        raise ValueError(f"graphs may not exceed {LIMITS['n']} vertices")
    return {"name": str(r["name"])[:60], "graphs": r["graphs"], "T": [t0, t1], "N": [n0, n1]}


def make_instance(regime, seed) -> dict:
    """One labelled instance. Retries until there is something to recover and the size limits hold."""
    rng = np.random.default_rng(seed)
    spec = graphs.validate_graphs(regime["graphs"])
    for _ in range(50):
        g = graphs.generate(spec, int(rng.integers(2 ** 62)))
        B = np.array(sorted(g["B"]), dtype=int)
        n = len(g["mu"])
        if len(B) > LIMITS["k"]:
            B = np.sort(rng.choice(B, LIMITS["k"], replace=False))
        if 2 <= len(B) < n:
            break
    else:
        raise ValueError(f"regime {regime['name']} produces no usable graph")
    mu = np.array(g["mu"], dtype=float)
    U = np.setdiff1d(np.arange(n), B)
    inst = {"W": np.array(g["W"], dtype=float), "B": B, "U": U, "q": np.array(g["q"], dtype=float), "dt": float(g["dt"]),
            "T": int(rng.integers(regime["T"][0], regime["T"][1] + 1)),
            "N": int(round(10 ** rng.uniform(*np.log10(regime["N"])))), "mu_B": mu[B], "regime": regime["name"], "mu_U": mu[U]}
    return observe(inst, rng)


def observe(inst, rng, N=None) -> dict:
    """The same graph and mu with a fresh noise draw (optionally with another number of walks)."""
    N = int(N or inst["N"])
    p = np.clip(np.moveaxis(first_passage(inst, inst["mu_U"]), 0, -1), 0.0, 1.0)       # (k, k, T)
    pv = np.concatenate([p, np.clip(1.0 - p.sum(-1, keepdims=True), 0.0, 1.0)], -1)
    counts = rng.multinomial(N, pv / pv.sum(-1, keepdims=True))[..., :-1]
    return {**inst, "N": N, "counts": np.moveaxis(counts, -1, 0)}


def unlabelled(inst) -> dict:
    return {k: v for k, v in inst.items() if k != "mu_U"}


# ---------------------------------------------------------------- exact physics
def mu_floor(inst) -> np.ndarray:
    """Smallest mu_U for which K is a valid kernel."""
    U, dt = inst["U"], inst["dt"]
    return dt * inst["W"][U].sum(1) / np.maximum(1.0 - dt * inst["q"][U], 1e-9)


def full_mu(inst, mu_U) -> np.ndarray:
    mu = np.empty(np.shape(mu_U)[:-1] + (len(inst["W"]),))
    mu[..., inst["B"]], mu[..., inst["U"]] = inst["mu_B"], mu_U
    return mu


def kernel(inst, mu_U) -> np.ndarray:
    """K for one mu_U (m,) or a batch (S, m)."""
    mu, W, dt = full_mu(inst, np.asarray(mu_U, dtype=float)), inst["W"], inst["dt"]
    K = dt * W / mu[..., :, None]
    d = np.arange(len(W))
    K[..., d, d] = 1.0 - dt * (W.sum(1) / mu + inst["q"])
    return K


def first_passage(inst, mu_U) -> np.ndarray:
    """Exact probabilities r[t, i, j] (or r[t, s, i, j] for a batch of mu_U)."""
    K, B, j = kernel(inst, mu_U), inst["B"], np.arange(len(inst["B"]))
    R = K[..., B]
    out = []
    for _ in range(inst["T"]):
        out.append(R[..., B, :].copy())
        R[..., B, j] = 0.0
        R = K @ R
    return np.stack(out)


def first_passage_jac(inst, mu_U):
    """(r (T,k,k), J (T,k,k,m)) with J the derivative with respect to log mu_U."""
    K, B, U, W, dt = kernel(inst, mu_U), inst["B"], inst["U"], inst["W"], inst["dt"]
    n, k, m, j, p = len(W), len(B), len(U), np.arange(len(B)), np.arange(len(U))
    dK = -dt * W[U] / mu_U[:, None]
    dK[p, U] = dt * W[U].sum(1) / mu_U                                  # row U[p] of dK / dlog mu_p
    R, D = K[:, B], np.zeros((n, m, k))
    D[U, p] = dK[:, B]
    rs, Js = [], []
    for _ in range(inst["T"]):
        rs.append(R[B].copy())
        Js.append(D[B].transpose(0, 2, 1).copy())
        R[B, j] = 0.0
        D[B, :, j] = 0.0
        G = dK @ R
        R, D = K @ R, (K @ D.reshape(n, m * k)).reshape(n, m, k)
        D[U, p] += G
    return np.stack(rs), np.stack(Js)


def prior_mean(inst) -> np.ndarray:
    """Population mean of log mu_U given the graph. A network learns this law from training data, so the
    exact-model baseline gets it too; otherwise a lab could win just by knowing the prior."""
    return np.maximum(np.log(inst["W"][inst["U"]].sum(1)) + PRIOR_MEAN, np.log(mu_floor(inst)))


def neg_log_posterior(inst, r, z, mean, std):
    """Multinomial negative log-likelihood of the counts plus the Gaussian prior on z = log mu_U. Batched in z."""
    c, N = inst["counts"], inst["N"]
    ax = (0, -2, -1)
    cb = c if r.ndim == 3 else c[:, None]
    rest = np.maximum(1.0 - r.sum(0), 1e-12)
    ll = (cb * np.log(np.maximum(r, 1e-12))).sum(ax) + ((N - c.sum(0)) * np.log(rest)).sum((-2, -1))
    return -ll + 0.5 * (((z - mean) / std) ** 2).sum(-1)


def derivatives(inst, z, mean, std):
    """(cost, gradient, Fisher curvature) of neg_log_posterior at one z = log mu_U."""
    r, J = first_passage_jac(inst, np.exp(z))
    std = np.broadcast_to(np.asarray(std, dtype=float), z.shape)
    rest, dr = np.maximum(1.0 - r.sum(0), 1e-12), -J.sum(0)
    inv = np.where(r > 1e-12, 1.0 / np.maximum(r, 1e-12), 0.0)
    grad = -((inst["counts"] * inv)[..., None] * J).sum((0, 1, 2)) - (((inst["N"] - inst["counts"].sum(0)) / rest)[..., None] * dr).sum((0, 1))
    Js, Ds = (J * np.sqrt(inv)[..., None]).reshape(-1, len(z)), (dr / np.sqrt(rest)[..., None]).reshape(-1, len(z))
    H = inst["N"] * (Js.T @ Js + Ds.T @ Ds) + np.diag(1.0 / std ** 2)
    return neg_log_posterior(inst, r, z, mean, std), grad + (z - mean) / std ** 2, H


def quick_fit(inst, steps=2):
    """A few undamped Fisher steps from the prior mean: (z, posterior covariance). About 1 ms per step."""
    lo, mean = np.log(mu_floor(inst)), prior_mean(inst)
    z = mean
    for _ in range(steps):
        _, g, H = derivatives(inst, z, mean, PRIOR_STD)
        z = np.clip(z - np.clip(np.linalg.solve(H, g), -0.7, 0.7), lo, lo + 2.0)
    return z, np.linalg.inv(derivatives(inst, z, mean, PRIOR_STD)[2])


def map_fit(inst, *, init=None, mean=None, std=PRIOR_STD, restarts=0, seed=0, iters=40):
    """Exact-model fit: posterior mode of log mu_U by damped Fisher scoring.

    init   starting log mu_U (default: the prior mean); restarts adds random starts and keeps the best.
    mean, std  Gaussian prior on log mu_U, scalars or arrays (m,).
    Returns {"z": log mu_U, "H": posterior precision (m,m), "cost": negative log posterior}.
    """
    lo = np.log(mu_floor(inst))
    hi = lo + math.log(50.0)
    mean = prior_mean(inst) if mean is None else np.asarray(mean, dtype=float)
    std = np.broadcast_to(np.asarray(std, dtype=float), lo.shape)
    rng = np.random.default_rng(seed)
    starts = [mean if init is None else np.asarray(init, dtype=float)]
    starts += [lo + rng.uniform(0.0, 1.5, len(lo)) for _ in range(restarts)]
    best = None
    for z in starts:
        z = np.clip(z, lo, hi)
        lam, fresh = 1e-3, True
        for _ in range(iters):
            if fresh:
                cost, grad, H = derivatives(inst, z, mean, std)
            step = np.linalg.solve(H + lam * np.diag(np.diag(H)), -grad)
            new = np.clip(z + np.clip(step, -1.0, 1.0), lo, hi)
            new_cost = neg_log_posterior(inst, first_passage(inst, np.exp(new)), new, mean, std)
            if new_cost < cost:
                done = cost - new_cost < 1e-6 * max(1.0, abs(len(z))) or np.abs(new - z).max() < 1e-6
                z, lam, fresh = new, max(lam / 5, 1e-9), True
                if done:
                    break
            else:
                lam, fresh = lam * 8, False
                if lam > 1e8 or np.abs(new - z).max() < 1e-9:
                    break
        r = first_passage(inst, np.exp(z))
        cost = float(neg_log_posterior(inst, r, z, mean, std))
        if best is None or cost < best["cost"]:
            best = {"z": z, "H": H, "cost": cost}
    return best


def posterior_mean(inst, fit, *, mean=None, std=PRIOR_STD, samples=512, seed=0) -> np.ndarray:
    """Posterior mean of mu_U by importance sampling around a map_fit result.

    Falls back to the fit itself when too few samples carry the weight, which is where sampling makes it worse.
    """
    lo = np.log(mu_floor(inst))
    mean = prior_mean(inst) if mean is None else np.asarray(mean, dtype=float)
    L = 1.1 * np.linalg.cholesky(np.linalg.inv(fit["H"]) + 1e-12 * np.eye(len(lo)))
    e = np.random.default_rng(seed).standard_normal((samples, len(lo)))
    z = fit["z"] + e @ L.T
    ok = (z >= lo).all(1)
    if ok.sum() < 8:
        return np.exp(fit["z"])
    z, e = z[ok], e[ok]
    logw = -neg_log_posterior(inst, first_passage(inst, np.exp(z)), z, mean, std) + 0.5 * (e ** 2).sum(1)
    w = np.exp(logw - logw.max())
    w /= w.sum()
    return w @ np.exp(z) if 1.0 / (w ** 2).sum() >= 0.05 * samples else np.exp(fit["z"])


def reference(inst, std=PRIOR_STD) -> np.ndarray:
    """The baseline every lab must beat: exact-model fit with restarts, then the posterior mean."""
    return posterior_mean(inst, map_fit(inst, std=std, restarts=1), std=std)


def transition_from_passage(r) -> np.ndarray:
    """P[t, i, j] = (K^(t+1))[B_i, B_j] from first-passage probabilities r (renewal identity)."""
    T, k = r.shape[0], r.shape[1]
    P = np.zeros((T + 1, k, k))
    P[0] = np.eye(k)
    for t in range(1, T + 1):
        diag = np.array([np.diag(P[t - s]) for s in range(1, t + 1)])       # (t, k)
        P[t] = (r[:t] * diag[:, None, :]).sum(0)
    return P[1:]


# ---------------------------------------------------------------- scoring
def relative_error(mu_hat, mu_true) -> float:
    mu_hat = np.asarray(mu_hat, dtype=float)
    if mu_hat.shape != mu_true.shape or not np.isfinite(mu_hat).all():
        return math.inf
    return float(np.linalg.norm(mu_hat - mu_true) / np.linalg.norm(mu_true))


def score(err) -> float:
    return math.exp(-err / ERR_REF)
