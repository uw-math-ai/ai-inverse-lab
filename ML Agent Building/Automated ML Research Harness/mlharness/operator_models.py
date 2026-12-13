"""Structured (size-agnostic) torch models for DtN -> edge-conductivity inverse problems.

These are *baseline building blocks* for the discrete Calderón benchmark, not tuned solutions. Both
read the flat DtN features through the simulator's public ``structure`` (topology, coordinates, edge
depths, measurement layout; never conductivities), so every learned weight acts per boundary node,
per probe, per graph node or per edge. A model fitted on one network can therefore be re-pointed at
another network with ``with_structure(new_structure)`` for size-transfer evaluation (see
``mlharness.analysis.calderon.transfer_evaluate``). Whether that transfer *works* is a research
question, not a property of the code.

Shared input encoding: the DtN block A (receivers x sources) is applied to P boundary probe
functions (cos / sin of 2 pi m theta over the sources' boundary positions theta), giving a response
vector per receiver, concatenated with the receiver's positional encoding and its self-response.
Targets are optionally log-transformed and normalised by scalar statistics (size-agnostic).

  torch_dtn_operator  NIO / DeepONet-style: per-receiver encoder + mean/max pooling = branch latent;
                      edge-geometry trunk; decoder MLP(branch * trunk) per edge.
  torch_dtn_gnn       message passing on the resistor network itself: receiver encodings injected at
                      boundary nodes, `layers` residual mean-aggregation rounds (default: enough to
                      reach the deepest node) with optional pooled global context, edge readout.

Torch is imported lazily so the harness works without it.
"""
from __future__ import annotations

import copy

import numpy as np
from sklearn.base import BaseEstimator, RegressorMixin


def _fourier(t, m):
    """(len(t), 2m) features cos/sin(2 pi k t), k = 1..m."""
    k = np.arange(1, m + 1)[None, :]
    a = 2 * np.pi * np.asarray(t, float)[:, None] * k
    return np.concatenate([np.cos(a), np.sin(a)], axis=1)


def _geometry(structure):
    """Per-structure numpy arrays used by both models."""
    coords = np.asarray(structure["coords"], float)
    edges = np.asarray(structure["edges"], int)
    edepth = np.asarray(structure["edge_depth"], float)
    ndepth = np.asarray(structure["node_depth"], float)
    dmax = max(1.0, float(ndepth.max()))
    bpos = np.asarray(structure["boundary_position"], float)
    src, rcv = np.asarray(structure["sources"], int), np.asarray(structure["receivers"], int)
    boundary = np.asarray(structure["boundary"], int)
    mid = 0.5 * (coords[edges[:, 0]] + coords[edges[:, 1]])
    vec = np.abs(coords[edges[:, 0]] - coords[edges[:, 1]])
    vec = vec / np.maximum(np.linalg.norm(vec, axis=1, keepdims=True), 1e-12)
    mid_f = np.concatenate([np.sin(np.pi * mid[:, :1] * np.arange(1, 5)), np.cos(np.pi * mid[:, :1] * np.arange(1, 5)),
                            np.sin(np.pi * mid[:, 1:] * np.arange(1, 5)), np.cos(np.pi * mid[:, 1:] * np.arange(1, 5))], 1)
    edge_feat = np.concatenate([mid, vec, (edepth / dmax)[:, None], (edepth == 0)[:, None], mid_f], 1)
    node_f = np.concatenate([coords, (ndepth / dmax)[:, None], (ndepth == 0)[:, None],
                             np.sin(np.pi * coords[:, :1] * np.arange(1, 5)), np.sin(np.pi * coords[:, 1:] * np.arange(1, 5))], 1)
    return {"edges": edges, "edge_feat": edge_feat.astype(np.float32), "node_feat": node_f.astype(np.float32),
            "src_pos": bpos[src], "rcv_pos": bpos[rcv], "rcv_nodes": boundary[rcv], "src": src, "rcv": rcv,
            "n_nodes": int(structure["n_nodes"]), "max_depth": int(ndepth.max())}


class _StructuredBase(BaseEstimator, RegressorMixin):
    """Shared preprocessing, training loop and prediction for structured DtN models."""

    def __init__(self, structure=None, width=64, layers="auto", n_probes=16, lr=1e-3, weight_decay=1e-5,
                 epochs=200, batch_size=64, patience=25, log_target=True, global_context=True,
                 device="cpu", seed=0, n_threads=1):
        self.structure = structure
        self.width = width
        self.layers = layers
        self.n_probes = n_probes
        self.lr = lr
        self.weight_decay = weight_decay
        self.epochs = epochs
        self.batch_size = batch_size
        self.patience = patience
        self.log_target = log_target
        self.global_context = global_context
        self.device = device
        self.seed = seed
        self.n_threads = n_threads

    # -- inputs ------------------------------------------------------------------------------
    def _receiver_features(self, X, geo):
        from .simulators.resistor_dtn import unpack_dtn
        A = unpack_dtn(np.asarray(X, np.float64), self.structure) / self.x_scale_          # (S, r, s)
        m = max(1, int(self.n_probes) // 2)
        G = _fourier(geo["src_pos"], m)                                                    # (s, 2m)
        R = A @ G                                                                          # (S, r, 2m)
        same = np.array([np.where(geo["src"] == i)[0][0] if i in set(geo["src"].tolist()) else -1
                         for i in geo["rcv"]])
        selfresp = np.where(same[None, :] >= 0, A[:, np.arange(len(same)), np.maximum(same, 0)], 0.0)
        pos = np.broadcast_to(_fourier(geo["rcv_pos"], 4)[None], (len(A), len(same), 8))
        return np.concatenate([R, selfresp[..., None], pos], axis=2).astype(np.float32)   # (S, r, 2m+9)

    def _in_dim(self):
        return 2 * max(1, int(self.n_probes) // 2) + 9

    def _y_fwd(self, y):
        z = np.log(np.maximum(y, 1e-12)) if self.log_target else y
        return (z - self.y_mean_) / self.y_std_

    def _y_inv(self, z):
        z = z * self.y_std_ + self.y_mean_
        return np.exp(z) if self.log_target else z

    def _dev(self):
        import torch
        ok = self.device == "cpu" or torch.cuda.is_available() or self.device == "mps"
        return torch.device(self.device if ok else "cpu")

    # -- sklearn API -------------------------------------------------------------------------
    def fit(self, X, y):
        import torch
        if not self.structure:
            raise ValueError(f"{type(self).__name__} needs the simulator structure (use a simulator that "
                             "provides problem_info()['structure'], e.g. resistor_dtn, with pipeline v2/v3)")
        torch.set_num_threads(max(1, int(self.n_threads)))
        torch.manual_seed(int(self.seed))
        rng = np.random.default_rng(int(self.seed))
        geo = _geometry(self.structure)
        X = np.asarray(X, np.float64)
        y = np.asarray(y, np.float64).reshape(len(X), -1)
        if y.shape[1] != len(geo["edges"]):
            raise ValueError(f"target dim {y.shape[1]} != number of edges {len(geo['edges'])}")
        self.x_scale_ = float(np.sqrt(np.mean(X ** 2))) or 1.0
        z = np.log(np.maximum(y, 1e-12)) if self.log_target else y
        self.y_mean_, self.y_std_ = float(z.mean()), float(z.std()) or 1.0
        F = torch.from_numpy(self._receiver_features(X, geo))
        Y = torch.from_numpy(self._y_fwd(y).astype(np.float32))
        dev = self._dev()
        self.layers_ = int(geo["max_depth"] + 2 if self.layers in (None, "auto") else self.layers)
        net = self._build(geo).to(dev)
        self._bind(net, geo, dev)
        opt = torch.optim.AdamW(net.parameters(), lr=float(self.lr), weight_decay=float(self.weight_decay))
        sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(1, int(self.epochs)))
        n = len(X)
        perm = rng.permutation(n)
        n_val = max(1, int(0.1 * n)) if n >= 50 else 0
        vi, ti = perm[:n_val], perm[n_val:]
        best, best_state, bad, bs = np.inf, None, 0, max(4, int(self.batch_size))
        epoch = 0
        for epoch in range(int(self.epochs)):
            net.train()
            order = rng.permutation(ti)
            for i in range(0, len(order), bs):
                b = order[i:i + bs]
                opt.zero_grad()
                loss = torch.mean((net(F[b].to(dev)) - Y[b].to(dev)) ** 2)
                loss.backward()
                opt.step()
            sched.step()
            if n_val:
                net.eval()
                with torch.no_grad():
                    v = float(torch.mean((self._batched(net, F[vi], dev) - Y[vi]) ** 2))
                if v < best - 1e-7:
                    best, bad = v, 0
                    best_state = {k: t.detach().cpu().clone() for k, t in net.state_dict().items()}
                else:
                    bad += 1
                    if bad >= int(self.patience):
                        break
        if best_state is not None:
            net.load_state_dict(best_state)
        net = net.cpu().eval()
        self._bind(net, geo, torch.device("cpu"))
        self.model_ = net
        self.epochs_run_ = epoch + 1
        self.n_params_ = int(sum(p.numel() for p in net.parameters()))
        self.fit_report_ = {"epochs_run": self.epochs_run_, "best_internal_val_mse": float(best),
                            "n_params": self.n_params_, "layers": self.layers_}
        return self

    def _batched(self, net, F, dev, bs=256):
        import torch
        out = [net(F[i:i + bs].to(dev)).cpu() for i in range(0, len(F), bs)]
        return torch.cat(out) if out else torch.zeros((0,))

    def predict(self, X):
        import torch
        geo = _geometry(self.structure)
        self._bind(self.model_, geo, torch.device("cpu"))
        F = torch.from_numpy(self._receiver_features(X, geo))
        with torch.no_grad():
            z = self._batched(self.model_, F, torch.device("cpu")).numpy().astype(np.float64)
        return self._y_inv(z)

    def with_structure(self, structure):
        """Copy of the fitted model pointed at another network (size-transfer evaluation)."""
        other = copy.deepcopy(self)
        other.structure = structure
        return other

    # subclasses: _build(geo) -> nn.Module mapping (B, r, d_in) -> (B, E); _bind(net, geo, dev)
    def _bind(self, net, geo, dev):
        net.bind(geo, dev)


class DtNOperatorNet(_StructuredBase):
    """NIO/DeepONet-style operator-input network (see module docstring)."""

    def _build(self, geo):
        from .operator_nets import OperatorNet
        return OperatorNet(self._in_dim(), geo["edge_feat"].shape[1], int(self.width))


class DtNGraphNet(_StructuredBase):
    """Message-passing network on the resistor graph (see module docstring)."""

    def _build(self, geo):
        from .operator_nets import GraphNet
        return GraphNet(self._in_dim(), geo["node_feat"].shape[1], geo["edge_feat"].shape[1],
                        int(self.width), self.layers_, bool(self.global_context))


def find_structured(model):
    """Locate a structured estimator inside harness wrappers (pipelines, target/noise wrappers, FinalModel)."""
    seen = set()
    stack = [model]
    while stack:
        m = stack.pop()
        if id(m) in seen or m is None:
            continue
        seen.add(id(m))
        if isinstance(m, _StructuredBase):
            return m
        for attr in ("regressor_", "regressor", "steps", "named_steps", "members", "base", "estimator",
                     "model", "inner", "est"):
            v = getattr(m, attr, None)
            if v is None:
                continue
            if isinstance(v, dict):
                stack.extend(v.values())
            elif isinstance(v, (list, tuple)):
                stack.extend(x[1] if isinstance(x, tuple) and len(x) == 2 else x for x in v)
            else:
                stack.append(v)
    return None
