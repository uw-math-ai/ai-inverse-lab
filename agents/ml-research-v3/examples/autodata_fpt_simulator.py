"""Simulator plug-in for an instance accepted by the autodata agents (agents/autodata-inverse[-llm]).

Use it with ``simulator: {name: python, params: {path: examples/autodata_fpt_simulator.py, ...}}``. run.py fills
in the params from one dataset.jsonl item (see autodata_link.py), so a V3 run can research the exact
configuration that autodata verified: hard for the weak solver, solvable for the strong one.

Inverse problem (Gao, Li & Yang, arXiv:2603.20710; conventions of agents/shared/autodata_core/forward.py):
a random walk on a fixed weighted graph W with kernel
    K[x, y] = dt W[x, y] / mu[x],   K[x, x] = 1 - dt (wdeg[x] / mu[x] + q[x]),
is observed only on the vertex set B. Features are the first-passage probabilities r(t, i, j) of reaching
B_j from B_i at step t = 1..T, estimated from N walks per ordered pair (multinomial counts / N), flattened in
(t, i, j) order. Targets are the vertex centralities mu on the unobserved vertices U = X minus B. mu on B, W, q,
dt, T and N stay fixed at the instance's values. Each sample draws mu_U uniformly in a box around the
instance's mu: [max(mu / spread, mu_floor * floor_margin), mu * spread], where mu_floor keeps K[x, x] >= 0.
"""
import numpy as np

TASK = "regression"
DESCRIPTION = ("Vertex-centrality inverse problem on a fixed weighted graph (an instance accepted by the autodata "
               "agent): recover mu on the unobserved vertices from empirical first-passage probabilities "
               "r'(t, i, j) between observed vertices, t = 1..T, from N random walks per ordered pair.")


def _setup(n, edges, B, q, dt, mu):
    n = int(n)
    W = np.zeros((n, n))
    for u, v, w in edges:
        W[int(u), int(v)] = W[int(v), int(u)] = float(w)
    B = [int(b) for b in B]
    U = [x for x in range(n) if x not in set(B)]
    wdeg = W.sum(axis=1)
    q = np.asarray(q, dtype=float)
    mu = np.asarray(mu, dtype=float)
    return W, np.array(B), np.array(U, dtype=int), wdeg, q, float(dt), mu


def _bounds(wdeg, q, dt, mu, U, spread, floor_margin):
    floor = dt * wdeg[U] / np.maximum(1.0 - dt * q[U], 1e-12)
    lo = np.maximum(mu[U] / spread, floor * floor_margin)
    hi = np.maximum(mu[U] * spread, lo * 1.5)
    return lo, hi


def _first_passage(mu_U, W, B, U, wdeg, q, dt, mu, T):
    """Exact r for a batch mu_U (S, m) -> (S, T * k * k) in (t, i, j) order.

    The product K @ R is written as fixed-order multiply-adds over the nonzero columns of K rather than a
    batched BLAS matmul, so every row is bit-identical whatever batch it is computed in. The V3 export
    certificate checks exactly that (predictions on a partition of the rows equal predictions on all rows).
    """
    S, n, k = mu_U.shape[0], W.shape[0], len(B)
    full = np.repeat(mu[None, :], S, axis=0)
    full[:, U] = mu_U
    K = (dt / full)[:, :, None] * W[None, :, :]
    K[:, np.arange(n), np.arange(n)] = 1.0 - dt * (wdeg[None, :] / full + q[None, :])
    KB = K[:, :, B]                                  # (S, n, k): K[x, B_j]
    rows = [np.flatnonzero((W[:, y] > 0) | (np.arange(n) == y)) for y in range(n)]   # x with K[x, y] != 0
    R = KB.copy()                                    # r(1, x, B_j)
    out = [R[:, B, :]]
    cols = np.arange(k)
    for _ in range(1, int(T)):
        through = R[:, B, cols]                      # r(t-1, B_j, B_j): mass that would pass through B_j
        new = -KB * through[:, None, :]              # the walk stops at its first visit to B_j
        for y in range(n):
            xs = rows[y]
            new[:, xs, :] += K[:, xs, y, None] * R[:, None, y, :]
        R = new
        out.append(R[:, B, :])
    return np.stack(out, axis=1).reshape(S, -1)


def _observe(r, T, k, N, rng):
    """Multinomial counts / N per ordered pair over (hit at t = 1..T, no hit by T)."""
    S = r.shape[0]
    p = np.clip(np.moveaxis(r.reshape(S, T, k, k), 1, -1), 0.0, 1.0)          # (S, k, k, T)
    rest = np.clip(1.0 - p.sum(axis=-1, keepdims=True), 0.0, 1.0)
    pv = np.concatenate([p, rest], axis=-1)
    pv = pv / pv.sum(axis=-1, keepdims=True)
    counts = rng.multinomial(int(N), pv)
    return np.moveaxis(counts[..., :T] / float(N), -1, 1).reshape(S, -1)


def simulate(n, seed, *, n_vertices, edges, B, q, dt, mu, T, N, noise="multinomial", spread=2.0,
             floor_margin=1.05, N_scale=1.0, chunk=256, **_info):
    W, Bv, U, wdeg, qv, dt, muv = _setup(n_vertices, edges, B, q, dt, mu)
    lo, hi = _bounds(wdeg, qv, dt, muv, U, float(spread), float(floor_margin))
    rng = np.random.default_rng(seed)
    y = rng.uniform(lo, hi, size=(int(n), len(U)))
    Nn = max(1, int(round(float(N) * float(N_scale))))
    X = []
    for s in range(0, int(n), int(chunk)):
        r = _first_passage(y[s:s + int(chunk)], W, Bv, U, wdeg, qv, dt, muv, T)
        X.append(r if noise == "exact" else _observe(r, int(T), len(Bv), Nn, rng))
    X = np.concatenate(X, axis=0) if X else np.zeros((0, int(T) * len(Bv) ** 2))
    return X.astype(np.float64), y.astype(np.float64)


def forward(theta, *, n_vertices, edges, B, q, dt, mu, T, **_rest):
    """Noise-free r'(t, i, j) for mu_U = theta (S, m), the operator that generated the data."""
    W, Bv, U, wdeg, qv, dt, muv = _setup(n_vertices, edges, B, q, dt, mu)
    theta = np.atleast_2d(np.asarray(theta, dtype=float))
    return _first_passage(theta, W, Bv, U, wdeg, qv, dt, muv, T)


def problem_info(*, n_vertices, edges, B, q, dt, mu, T, N, noise="multinomial", spread=2.0, floor_margin=1.05,
                 N_scale=1.0, source=None, **_rest):
    W, Bv, U, wdeg, qv, dt, muv = _setup(n_vertices, edges, B, q, dt, mu)
    lo, hi = _bounds(wdeg, qv, dt, muv, U, float(spread), float(floor_margin))
    k, Nn = len(Bv), max(1, int(round(float(N) * float(N_scale))))
    return {
        "param_names": [f"mu_{x}" for x in U.tolist()],
        "lower": lo.tolist(),
        "upper": hi.tolist(),
        "prior": f"independent uniform per unobserved vertex on [max(mu/{spread}, {floor_margin} x floor), mu x {spread}]",
        "noise_std": 0.0 if noise == "exact" else 0.5 / float(np.sqrt(Nn)),
        "noise_model": ("none (exact first-passage probabilities)" if noise == "exact" else
                        f"multinomial: N = {Nn} walks per ordered pair, features are counts / N "
                        "(noise_std is the binomial worst case 0.5 / sqrt(N))"),
        "obs_layout": f"{int(T)} steps x {k} sources x {k} targets, flattened (t, i, j)",
        "facts": {
            "graph": f"{int(n_vertices)} vertices, {len(edges)} weighted edges (fixed)",
            "observed_vertices": Bv.tolist(),
            "unobserved_vertices": U.tolist(),
            "kernel": "K[x,y] = dt W[x,y] / mu[x], K[x,x] = 1 - dt (wdeg[x]/mu[x] + q[x])",
            "dt": dt,
            "killing_q_max": float(qv.max()) if len(qv) else 0.0,
            "mu_on_B": "known and fixed at the instance's values",
            "parameter_count": len(U),
            "positivity": "mu > 0; mu >= dt wdeg / (1 - dt q) keeps the kernel stochastic",
            "source": source or "autodata accepted instance",
        },
    }
