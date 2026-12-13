"""Discrete Calderón problem: resistor-network Dirichlet-to-Neumann (DtN) data -> edge conductivities.

Network.  A connected graph with node set V = B ∪ I (boundary nodes B, interior nodes I), edges E
and positive conductivities gamma_e. With the signed incidence matrix D (|E| x |V|) the weighted
Laplacian is L = D^T diag(gamma) D and the DtN (response) matrix is the Schur complement

    Lambda = L_BB - L_BI L_II^{-1} L_IB        (|B| x |B|, symmetric, Lambda 1 = 0, off-diagonal <= 0).

Families (``graph.family``):
  square    Curtis–Morrow square network of size n: n x n interior nodes, 4n boundary nodes (one per
            boundary row/column, no corners), 2n(n+1) edges. n=20 -> 840 edges, 80 x 80 DtN.
  grid      rows x cols node grid whose outer ring is the boundary (same topology as graph_fpt).
  custom    {n, edges, boundary, coords?}.

Boundary nodes are ordered once around the boundary (top left->right, right top->bottom, bottom
right->left, left bottom->top) so "contiguous" partial-data sets are arcs.

Priors (``prior.kind``) with an explicit nominal dimension (``problem_info()['facts']['prior_dimension']``):
  uniform     i.i.d. U[low, high] per edge (dimension |E|).
  grf         gamma = low + (high-low) * sigmoid(sum_{m<k} a_m phi_m(x_e)), phi_m the k lowest cosine
              modes on [0,1]^2 evaluated at edge midpoints, a_m ~ N(0, sigma^2 (1+|w_m|^2)^-decay).
              Dimension k (smooth k-manifold); ``prior_basis()`` returns the (|E|, k) mode matrix.
  inclusions  background U[bg_low, bg_high] plus 1..max_inclusions disks of conductivity
              U[in_low, in_high]; edges whose midpoints fall inside a disk take its value.

Noise (flat params so evaluation shift sets can change it): ``noise`` level and ``noise_model``:
  relative_fro (default)  Lambda + noise * ||Lambda||_F * G / ||G||_F, G symmetric Gaussian.
  entrywise               Lambda_ij (1 + noise * g_ij), g symmetric standard Gaussian.
  absolute                Lambda + noise * g (g symmetric standard Gaussian).

Partial data: ``sources`` / ``receivers`` select boundary indices ("all", "half" = first contiguous
half of the boundary, "alternate", a fraction in (0,1) = contiguous arc, or an explicit index list).
Features are Lambda[receivers][:, sources]; with ``layout: triu`` and sources == receivers only the
upper triangle (incl. diagonal) is stored, halving the dataset. ``dtype: float32`` halves it again.

The forward map, its exact Jacobian dLambda_ij/dgamma_e = (D u_i)_e (D u_j)_e (u_i the harmonic
extension of the i-th boundary indicator), edge depths (graph distance of an edge from B) and the
network structure needed by graph / operator models are exposed through the simulator hooks. The
structure carries only what is known in the inverse problem (topology, geometry, measurement
layout), never conductivities.
"""
from __future__ import annotations

import math

import numpy as np

from . import Simulator

# --------------------------------------------------------------------------------------------
# topology
# --------------------------------------------------------------------------------------------


def square_network(n: int):
    """Curtis–Morrow square network. Returns (n_nodes, edges, boundary, coords)."""
    n = int(n)
    if n < 1:
        raise ValueError("square network size n must be >= 1")
    idx = {}
    coords = []

    def node(key, xy):
        idx[key] = len(coords)
        coords.append(xy)

    h = 1.0 / (n + 1)
    for i in range(n):
        for j in range(n):
            node(("I", i, j), ((j + 1) * h, 1.0 - (i + 1) * h))
    boundary_keys = ([("T", j) for j in range(n)] + [("R", i) for i in range(n)]
                     + [("Bo", j) for j in reversed(range(n))] + [("L", i) for i in reversed(range(n))])
    pos = {"T": lambda j: ((j + 1) * h, 1.0), "R": lambda i: (1.0, 1.0 - (i + 1) * h),
           "Bo": lambda j: ((j + 1) * h, 0.0), "L": lambda i: (0.0, 1.0 - (i + 1) * h)}
    for key in boundary_keys:
        node(key, pos[key[0]](key[1]))

    def at(i, j):
        if i == -1:
            return idx[("T", j)]
        if i == n:
            return idx[("Bo", j)]
        if j == -1:
            return idx[("L", i)]
        if j == n:
            return idx[("R", i)]
        return idx[("I", i, j)]

    edges = []
    for i in range(n):                 # horizontal edges, including the left/right boundary pendants
        for j in range(-1, n):
            edges.append((at(i, j), at(i, j + 1)))
    for j in range(n):                 # vertical edges, including the top/bottom boundary pendants
        for i in range(-1, n):
            edges.append((at(i, j), at(i + 1, j)))
    boundary = [idx[k] for k in boundary_keys]
    return len(coords), edges, boundary, np.asarray(coords, dtype=float)


def grid_network(rows: int, cols: int):
    from .graph_fpt import _grid
    n_nodes, edges, boundary = _grid(int(rows), int(cols))
    coords = np.array([((c) / max(1, cols - 1), 1.0 - r / max(1, rows - 1))
                       for r in range(rows) for c in range(cols)], dtype=float)
    # order the ring once around (top, right, bottom reversed, left reversed)
    ring = ([c for c in range(cols)] + [r * cols + cols - 1 for r in range(1, rows)]
            + [(rows - 1) * cols + c for c in reversed(range(cols - 1))]
            + [r * cols for r in reversed(range(1, rows - 1))])
    ring = [v for k, v in enumerate(ring) if v not in ring[:k]]
    assert sorted(ring) == sorted(boundary)
    return n_nodes, edges, ring, coords


def build_network(graph: dict):
    fam = graph.get("family", "square")
    if fam == "square":
        return square_network(int(graph.get("n", 6)))
    if fam == "grid":
        return grid_network(int(graph.get("rows", 5)), int(graph.get("cols", 5)))
    if fam == "custom":
        n = int(graph["n"])
        edges = [tuple(map(int, e)) for e in graph["edges"]]
        boundary = [int(b) for b in graph["boundary"]]
        coords = np.asarray(graph["coords"], dtype=float) if graph.get("coords") is not None else \
            np.stack([np.cos(2 * np.pi * np.arange(n) / n), np.sin(2 * np.pi * np.arange(n) / n)], 1) * 0.5 + 0.5
        return n, edges, boundary, coords
    raise ValueError(f"unknown resistor network family {fam!r}; choose square | grid | custom")


def node_depths(n_nodes: int, edges, boundary) -> np.ndarray:
    """Hop distance of every node from the boundary set (BFS)."""
    adj = [[] for _ in range(n_nodes)]
    for u, v in edges:
        adj[u].append(v)
        adj[v].append(u)
    depth = np.full(n_nodes, -1, dtype=int)
    frontier = list(boundary)
    for b in frontier:
        depth[b] = 0
    while frontier:
        nxt = []
        for u in frontier:
            for v in adj[u]:
                if depth[v] < 0:
                    depth[v] = depth[u] + 1
                    nxt.append(v)
        frontier = nxt
    if (depth < 0).any():
        raise ValueError("network is not connected to the boundary")
    return depth


def _select(spec, b: int) -> np.ndarray:
    if spec is None or spec == "all":
        return np.arange(b)
    if spec == "half":
        return np.arange((b + 1) // 2)
    if spec == "alternate":
        return np.arange(0, b, 2)
    if isinstance(spec, (int, float)) and not isinstance(spec, bool) and 0 < float(spec) < 1:
        return np.arange(max(1, int(round(float(spec) * b))))
    arr = np.array(sorted({int(i) for i in spec}), dtype=int)
    if arr.size == 0 or arr.min() < 0 or arr.max() >= b:
        raise ValueError(f"boundary index selection {spec!r} out of range for {b} boundary nodes")
    return arr


def unpack_dtn(X, structure: dict) -> np.ndarray:
    """Flat feature rows -> (S, n_receivers, n_sources) DtN blocks (inverts ``layout``)."""
    X = np.asarray(X)
    r, s = structure["dtn_shape"]
    if structure.get("layout") == "triu":
        iu = np.triu_indices(r)
        out = np.zeros((len(X), r, r), dtype=X.dtype)
        out[:, iu[0], iu[1]] = X
        out[:, iu[1], iu[0]] = X
        return out
    return X.reshape(len(X), r, s)


# --------------------------------------------------------------------------------------------
# simulator
# --------------------------------------------------------------------------------------------


class ResistorDtNSimulator(Simulator):
    name = "resistor_dtn"
    task = "regression"
    capabilities = frozenset({"dtn_structure", "exact_jacobian", "target_groups"})

    def __init__(self, graph: dict | None = None, prior: dict | None = None, noise: float = 0.0,
                 noise_model: str = "relative_fro", sources="all", receivers="all", layout: str = "full",
                 dtype: str = "float64", solver: str = "auto"):
        graph = dict(graph or {"family": "square", "n": 6})
        prior = dict(prior or {"kind": "uniform", "low": 0.5, "high": 2.0})
        super().__init__(graph=graph, prior=prior, noise=noise, noise_model=noise_model, sources=sources,
                         receivers=receivers, layout=layout, dtype=dtype, solver=solver)
        if noise_model not in ("relative_fro", "entrywise", "absolute"):
            raise ValueError("noise_model must be relative_fro | entrywise | absolute")
        if layout not in ("full", "triu"):
            raise ValueError("layout must be full | triu")
        if dtype not in ("float64", "float32"):
            raise ValueError("dtype must be float64 | float32")
        if prior.get("kind", "uniform") not in ("uniform", "grf", "inclusions"):
            raise ValueError("prior.kind must be uniform | grf | inclusions")
        self.n_nodes, self.edges, boundary, self.coords = build_network(graph)
        self.boundary = np.asarray(boundary, dtype=int)
        bset = set(self.boundary.tolist())
        self.interior = np.array([v for v in range(self.n_nodes) if v not in bset], dtype=int)
        self.E = len(self.edges)
        self.b = len(self.boundary)
        D = np.zeros((self.E, self.n_nodes))
        for e, (u, v) in enumerate(self.edges):
            D[e, u], D[e, v] = 1.0, -1.0
        self.D = D
        self.src = _select(sources, self.b)
        self.rcv = _select(receivers, self.b)
        if layout == "triu" and not np.array_equal(self.src, self.rcv):
            raise ValueError("layout 'triu' needs sources == receivers")
        self.nd = node_depths(self.n_nodes, self.edges, self.boundary)
        u, v = np.array(self.edges).T
        self.edge_depth = np.minimum(self.nd[u], self.nd[v])
        self.midpoints = 0.5 * (self.coords[u] + self.coords[v])
        self._basis = None
        self._scatter = None

    # -- structure / metadata ------------------------------------------------------------------
    @property
    def feature_shape(self):
        return (len(self.rcv), len(self.src)) if self.params["layout"] == "full" else None

    @property
    def n_features(self) -> int:
        r, s = len(self.rcv), len(self.src)
        return r * (r + 1) // 2 if self.params["layout"] == "triu" else r * s

    @property
    def target_dim(self):
        return self.E

    def structure(self) -> dict:
        """Known geometry / layout for graph and operator models (no conductivities)."""
        bpos = np.arange(self.b) / self.b
        return {"family": self.params["graph"].get("family"), "n_nodes": int(self.n_nodes),
                "edges": [list(map(int, e)) for e in self.edges], "boundary": self.boundary.tolist(),
                "coords": self.coords.round(6).tolist(), "edge_depth": self.edge_depth.tolist(),
                "node_depth": self.nd.tolist(), "boundary_position": bpos.round(6).tolist(),
                "sources": self.src.tolist(), "receivers": self.rcv.tolist(),
                "dtn_shape": [len(self.rcv), len(self.src)], "layout": self.params["layout"]}

    def target_groups(self) -> dict:
        """Edge index groups by depth from the boundary: {'depth_0': [...], 'depth_1': [...], ...}."""
        return {f"depth_{d}": np.where(self.edge_depth == d)[0].tolist() for d in np.unique(self.edge_depth)}

    def prior_dimension(self) -> int:
        p = self.params["prior"]
        kind = p.get("kind", "uniform")
        if kind == "grf":
            return int(p.get("k", 8))
        if kind == "inclusions":
            return 1 + 4 * int(p.get("max_inclusions", 2))
        return self.E

    def prior_bounds(self) -> tuple[float, float]:
        p = self.params["prior"]
        if p.get("kind") == "inclusions":
            lo = min(p.get("bg_low", 0.8), p.get("in_low", 2.0))
            hi = max(p.get("bg_high", 1.2), p.get("in_high", 4.0))
            return float(lo), float(hi)
        return float(p.get("low", 0.5)), float(p.get("high", 2.0))

    def prior_basis(self) -> np.ndarray | None:
        """(|E|, k) cosine-mode matrix of the grf prior at edge midpoints (None for other priors)."""
        p = self.params["prior"]
        if p.get("kind") != "grf":
            return None
        if self._basis is None:
            k = int(p.get("k", 8))
            K = int(math.ceil(math.sqrt(k))) + 2
            waves = sorted(((a * a + c * c, a, c) for a in range(K) for c in range(K)))[:k]
            x, y = self.midpoints[:, 0], self.midpoints[:, 1]
            phi = np.stack([np.cos(np.pi * a * x) * np.cos(np.pi * c * y) for _, a, c in waves], axis=1)
            decay = float(p.get("decay", 1.0))
            scale = np.array([(1.0 + w) ** (-decay / 2) for w, _, _ in waves])
            self._basis = phi * scale[None, :]
        return self._basis

    def describe(self):
        p = self.params
        g = p["graph"]
        depths = np.bincount(self.edge_depth)
        return (f"Discrete Calderón problem on a resistor network ({g}): {self.n_nodes} nodes, {self.b} boundary "
                f"nodes, {self.E} edges (edges per depth from boundary: {depths.tolist()}). Unknown: the {self.E} "
                f"positive edge conductivities, prior {p['prior']} (nominal dimension {self.prior_dimension()}). "
                f"Features: DtN matrix Lambda = L_BB - L_BI L_II^-1 L_IB restricted to {len(self.rcv)} receivers x "
                f"{len(self.src)} sources, layout {p['layout']} ({self.n_features} values per sample), noise "
                f"{p['noise']} ({p['noise_model']}). Target: edge conductivities in fixed edge order.")

    # -- sampling ------------------------------------------------------------------------------
    def sample_parameters(self, S: int, rng) -> np.ndarray:
        p = self.params["prior"]
        kind = p.get("kind", "uniform")
        if kind == "uniform":
            return rng.uniform(p.get("low", 0.5), p.get("high", 2.0), size=(S, self.E))
        if kind == "grf":
            basis = self.prior_basis()
            a = rng.normal(0.0, float(p.get("sigma", 1.5)), size=(S, basis.shape[1]))
            field = a @ basis.T
            lo, hi = float(p.get("low", 0.5)), float(p.get("high", 2.0))
            return lo + (hi - lo) / (1.0 + np.exp(-field))
        lo_b, hi_b = float(p.get("bg_low", 0.8)), float(p.get("bg_high", 1.2))
        lo_i, hi_i = float(p.get("in_low", 2.0)), float(p.get("in_high", 4.0))
        rmin, rmax = float(p.get("r_min", 0.08)), float(p.get("r_max", 0.25))
        m_max = int(p.get("max_inclusions", 2))
        gam = np.repeat(rng.uniform(lo_b, hi_b, size=(S, 1)), self.E, axis=1)
        for s in range(S):
            for _ in range(int(rng.integers(1, m_max + 1))):
                c = rng.uniform(0.15, 0.85, size=2)
                r = rng.uniform(rmin, rmax)
                inside = np.linalg.norm(self.midpoints - c, axis=1) < r
                gam[s, inside] = rng.uniform(lo_i, hi_i)
        return gam

    # -- forward map ---------------------------------------------------------------------------
    def _laplacians(self, gamma):
        """Batched dense Laplacians (S, n, n), assembled through a sparse (n*n, E) scatter matrix."""
        if getattr(self, "_scatter", None) is None:
            import scipy.sparse as sp
            N = self.n_nodes
            u, v = np.array(self.edges, dtype=int).T
            e = np.arange(self.E)
            rows = np.concatenate([u * N + u, v * N + v, u * N + v, v * N + u])
            vals = np.concatenate([np.ones(self.E), np.ones(self.E), -np.ones(self.E), -np.ones(self.E)])
            self._scatter = sp.csr_matrix((vals, (rows, np.tile(e, 4))), shape=(N * N, self.E))
        flat = np.asarray((self._scatter @ np.asarray(gamma, dtype=float).T).T)
        return flat.reshape(len(gamma), self.n_nodes, self.n_nodes)

    def _solve(self, gamma, want_potentials=False):
        """Return (Lambda (S,b,b), U_I (S,|I|,b) or None). U_I = -L_II^{-1} L_IB."""
        gamma = np.atleast_2d(np.asarray(gamma, dtype=float))
        if np.any(gamma <= 0) or not np.all(np.isfinite(gamma)):
            raise ValueError("conductivities must be finite and positive")
        S = len(gamma)
        B, I = self.boundary, self.interior
        out = np.empty((S, self.b, self.b))
        U = np.empty((S, len(I), self.b)) if want_potentials else None
        solver = self.params["solver"]
        dense = solver == "dense" or (solver == "auto" and len(I) <= 200)
        chunk = max(1, int(1.5e7 // max(1, self.n_nodes ** 2)))
        if dense:
            for a in range(0, S, chunk):
                L = self._laplacians(gamma[a:a + chunk])
                LII, LIB, LBB = L[:, I][:, :, I], L[:, I][:, :, B], L[:, B][:, :, B]
                Z = -np.linalg.solve(LII, LIB) if len(I) else np.zeros((len(L), 0, self.b))
                out[a:a + chunk] = LBB + np.einsum("sbi,sij->sbj", LIB.transpose(0, 2, 1), Z)
                if want_potentials:
                    U[a:a + chunk] = Z
            return out, U
        import scipy.sparse as sp
        import scipy.sparse.linalg as spla
        Dsp = sp.csr_matrix(self.D)
        DI, DB = Dsp[:, I], Dsp[:, B]
        for s in range(S):
            W = sp.diags(gamma[s])
            LII = (DI.T @ W @ DI).tocsc()
            LIB = (DI.T @ W @ DB).toarray()
            LBB = (DB.T @ W @ DB).toarray()
            Z = -spla.splu(LII).solve(LIB)
            out[s] = LBB + LIB.T @ Z
            if want_potentials:
                U[s] = Z
        return out, U

    def _layout(self, Lam):
        blk = Lam[:, self.rcv][:, :, self.src]
        if self.params["layout"] == "triu":
            iu = np.triu_indices(len(self.rcv))
            return blk[:, iu[0], iu[1]]
        return blk.reshape(len(Lam), -1)

    def dtn(self, gamma) -> np.ndarray:
        """Full noise-free DtN matrices (S, b, b)."""
        return self._solve(gamma)[0]

    def forward_model(self):
        return lambda theta: self._layout(self.dtn(theta))

    def jacobian_model(self):
        """Exact Jacobian of the (layout-restricted) forward map: theta (S, E) -> (S, m, E)."""
        return self.jacobian

    def jacobian(self, gamma) -> np.ndarray:
        gamma = np.atleast_2d(np.asarray(gamma, dtype=float))
        _, Z = self._solve(gamma, want_potentials=True)
        S = len(gamma)
        out = []
        for s in range(S):
            Ufull = np.zeros((self.n_nodes, self.b))
            Ufull[self.boundary] = np.eye(self.b)
            Ufull[self.interior] = Z[s]
            G = self.D @ Ufull                               # (E, b): edge voltage drops per boundary source
            J = G[:, self.rcv][:, :, None] * G[:, self.src][:, None, :]   # (E, r, s)
            if self.params["layout"] == "triu":
                iu = np.triu_indices(len(self.rcv))
                J = J[:, iu[0], iu[1]]
            else:
                J = J.reshape(self.E, -1)
            out.append(J.T)
        return np.stack(out)

    def _add_noise(self, Lam, rng):
        level = float(self.params["noise"] or 0.0)
        if level <= 0:
            return Lam
        G = rng.standard_normal(Lam.shape)
        G = (G + G.transpose(0, 2, 1)) / math.sqrt(2.0)
        model = self.params["noise_model"]
        if model == "relative_fro":
            scale = np.linalg.norm(Lam, axis=(1, 2)) / np.maximum(np.linalg.norm(G, axis=(1, 2)), 1e-300)
            return Lam + level * scale[:, None, None] * G
        if model == "entrywise":
            return Lam * (1.0 + level * G)
        return Lam + level * G

    def generate(self, n, seed):
        rng = np.random.default_rng(seed)
        gamma = self.sample_parameters(int(n), rng)
        Lam = self._add_noise(self.dtn(gamma), rng)
        dt = np.float32 if self.params["dtype"] == "float32" else np.float64
        return self._layout(Lam).astype(dt), gamma.astype(np.float64)

    def problem_info(self):
        lo, hi = self.prior_bounds()
        level = float(self.params["noise"] or 0.0)
        noise_std = None
        if level > 0:
            ref = self._layout(self.dtn(np.full((1, self.E), math.sqrt(lo * hi))))
            if self.params["noise_model"] == "relative_fro":
                full = self.dtn(np.full((1, self.E), math.sqrt(lo * hi)))[0]
                noise_std = level * float(np.linalg.norm(full)) / self.b
            elif self.params["noise_model"] == "entrywise":
                noise_std = level * float(np.sqrt(np.mean(ref ** 2)))
            else:
                noise_std = level
        groups = self.target_groups()
        return {
            "param_names": [f"g{e}" for e in range(self.E)],
            "lower": [lo] * self.E, "upper": [hi] * self.E,
            "prior": f"{self.params['prior']} (nominal dimension {self.prior_dimension()})",
            "noise_std": noise_std,
            "noise_model": (f"{self.params['noise_model']} symmetric Gaussian, level {level}; noise_std is a "
                            "typical per-entry value at the prior centre"),
            "obs_layout": (f"DtN block {len(self.rcv)} receivers x {len(self.src)} sources, "
                           f"layout {self.params['layout']}"),
            "facts": {
                "problem": "discrete Calderón / inverse conductivity problem on a resistor network",
                "network": str(self.params["graph"]),
                "n_edges": self.E, "n_boundary_nodes": self.b, "n_interior_nodes": int(len(self.interior)),
                "max_edge_depth": int(self.edge_depth.max()),
                "edges_per_depth": {k: len(v) for k, v in groups.items()},
                "prior_dimension": self.prior_dimension(),
                "partial_data": bool(len(self.src) < self.b or len(self.rcv) < self.b),
                "forward_map": "Schur complement of the weighted graph Laplacian onto the boundary",
                "jacobian": "exact: dLambda_ij/dgamma_e = (D u_i)_e (D u_j)_e, via context.jacobian(theta)",
                "known_ill_posedness": "conditioning degrades roughly exponentially with depth from the boundary",
                "positivity": "conductivities are strictly positive",
            },
            "structure": self.structure(),
            "target_groups": groups,
        }
