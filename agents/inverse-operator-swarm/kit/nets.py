"""A graph neural operator for the inverse map (counts on B x B, graph) -> mu on U. PyTorch; one model for all graphs."""
from __future__ import annotations

import time

import gym
import numpy as np
import torch
from torch import nn

BINS = 12                                             # time is pooled into log-spaced bins, so any horizon T fits
PAIR = 2 * BINS
NODE = 12
EST = 9                                               # node column holding the quick physics estimate


def _bins(T):
    edges = np.unique(np.round(np.geomspace(1, T + 1, BINS + 1)).astype(int))
    return np.searchsorted(edges, np.arange(1, T + 1), side="right") - 1


def features(inst, extra=None, channels="both", fit=None):
    """NumPy features of one instance. extra: (n, c) more node columns. channels: passage | renewal | both.

    Raw counts alone are too hard to learn from: the effect of a hidden vertex is tiny next to the graph's own.
    So the data are first pulled back to the vertices by the physics. fit: (z, covariance), default gym.quick_fit.
    """
    z, cov = fit or gym.quick_fit(inst)
    W, B, U, q, dt, T, N = (inst[k] for k in ("W", "B", "U", "q", "dt", "T", "N"))
    n, k, wdeg = len(W), len(B), W.sum(1)
    r, b = inst["counts"] / N, _bins(T)
    pair = np.zeros((k, k, PAIR), np.float32)
    P = np.clip(gym.transition_from_passage(r), 0.0, 1.0) if channels != "passage" else None
    for c in range(b.max() + 1):
        sel = b == c
        if channels != "renewal":
            pair[..., c] = np.sqrt(r[sel].sum(0))     # sqrt: multinomial noise has constant variance
        if channels != "passage":
            pair[..., BINS + c] = np.sqrt(P[sel].mean(0))
    inB = np.zeros(n)
    inB[B] = 1.0
    ratio = np.zeros(n)
    ratio[B] = np.log(inst["mu_B"] / wdeg[B]) - gym.PRIOR_MEAN
    node = np.stack([np.log(wdeg), inB, ratio, q * 10, (W > 0).sum(1) / 5, np.full(n, dt), np.full(n, np.log10(N) / 6),
                     np.full(n, T / 40), np.full(n, k / n), np.zeros(n), np.zeros(n), np.zeros(n)], 1)
    sd = np.sqrt(np.diag(cov))
    node[U, EST], node[U, EST + 1] = z - np.log(wdeg[U]) - gym.PRIOR_MEAN, sd / gym.PRIOR_STD
    node[U, EST + 2] = np.log(sd + 1e-4) / 3
    C = np.zeros((n, n), np.float32)
    C[np.ix_(U, U)] = cov / np.outer(sd, sd)          # which vertices the data cannot tell apart
    if extra is not None:
        node = np.concatenate([node, extra], 1)
    out = {"W": (dt * W / np.sqrt(np.outer(wdeg, wdeg))).astype(np.float32), "B": B, "U": U, "pair": pair, "C": C, "node": node.astype(np.float32)}
    if "mu_U" in inst:
        out["y"] = (np.log(inst["mu_U"] / wdeg[U]) - gym.PRIOR_MEAN).astype(np.float32)
    return out


def collate(items, device):
    n, S, d = max(len(f["W"]) for f in items), len(items), items[0]["node"].shape[1]
    pair = np.zeros((S, n, n, PAIR + 3), np.float32)
    node, mask, um, y = np.zeros((S, n, d), np.float32), np.zeros((S, n), bool), np.zeros((S, n), bool), np.zeros((S, n), np.float32)
    for s, f in enumerate(items):
        m = len(f["W"])
        node[s, :m], mask[s, :m], um[s, f["U"]] = f["node"], True, True
        pair[s, f["B"][:, None], f["B"][None], :PAIR] = f["pair"]
        pair[s, :m, :m, PAIR], pair[s, :m, :m, PAIR + 1], pair[s, :m, :m, PAIR + 2] = f["W"], f["W"] > 0, f["C"]
        if "y" in f:
            y[s, f["U"]] = f["y"]
    return [torch.from_numpy(a).to(device, non_blocking=True) for a in (pair, node, mask, um, y)]


class Layer(nn.Module):
    def __init__(self, d, heads):
        super().__init__()
        self.h = heads
        self.norm1, self.norm2 = nn.LayerNorm(d), nn.LayerNorm(d)
        self.qkv, self.out = nn.Linear(d, 3 * d), nn.Linear(d, d)
        self.bias, self.msg = nn.Linear(d // 2, heads), nn.Linear(d // 2, d)
        self.ff = nn.Sequential(nn.Linear(d, 2 * d), nn.GELU(), nn.Linear(2 * d, d))

    def forward(self, x, e, mask):
        S, n, d = x.shape
        q, k, v = self.qkv(self.norm1(x)).view(S, n, 3, self.h, d // self.h).permute(2, 0, 3, 1, 4)
        a = (q @ k.transpose(-1, -2)) / (d // self.h) ** 0.5 + self.bias(e).permute(0, 3, 1, 2)
        a = a.masked_fill(~mask[:, None, None, :], -1e4).softmax(-1)
        msg = self.msg(e).view(S, n, n, self.h, d // self.h).permute(0, 3, 1, 2, 4)
        x = x + self.out((a @ v + (a[..., None] * msg).sum(3)).transpose(1, 2).reshape(S, n, d))
        return x + self.ff(self.norm2(x))


class GraphOperator(nn.Module):
    def __init__(self, node_dim=NODE, d=96, layers=5, heads=6):
        super().__init__()
        self.node = nn.Linear(node_dim, d)
        self.edge = nn.Sequential(nn.Linear(PAIR + 3, d), nn.GELU(), nn.Linear(d, d // 2), nn.GELU())
        self.layers = nn.ModuleList([Layer(d, heads) for _ in range(layers)])
        self.head = nn.Sequential(nn.LayerNorm(d), nn.Linear(d, d), nn.GELU(), nn.Linear(d, 1))
        nn.init.zeros_(self.head[-1].weight)
        nn.init.zeros_(self.head[-1].bias)

    def forward(self, pair, node, mask):
        x, e = self.node(node), self.edge(pair)
        for layer in self.layers:
            x = layer(x, e, mask)
        return self.head(x)[..., 0]                   # log(mu / wdeg) minus its population mean


def train(ctx, seconds, *, make=None, model=None, pool=12000, refresh=0.34, batch=128, lr=1e-3, residual=EST, **model_args):
    """Train on fresh simulated instances for `seconds`. make: instance -> features dict (a top-level function).

    residual: node column that already estimates the target; the network learns a correction to it (None: no such start).
    """
    make, dev, t0 = make or features, ctx.device, time.time()
    pool = pool if dev == "cuda" else min(pool, 1500)
    data = ctx.sample(pool, make)
    model = model or GraphOperator(node_dim=data[0]["node"].shape[1], **model_args)
    model = model.to(dev)
    model.residual = residual
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    rng, step, last, seen = np.random.default_rng(ctx.seed), 0, 0.0, 0
    while (frac := (time.time() - t0) / seconds) < 1.0:
        order = rng.permutation(len(data))
        for i in range(0, len(order) - batch + 1, batch):
            frac = (time.time() - t0) / seconds
            if frac >= 1.0:
                break
            for g in opt.param_groups:
                g["lr"] = lr * min(1.0, step / 200) * max(0.02, 0.5 * (1 + np.cos(np.pi * frac)))
            pair, node, mask, um, y = collate([data[j] for j in order[i:i + batch]], dev)
            p = _out(model, pair, node, mask)
            loss = nn.functional.smooth_l1_loss(p[um], y[um], beta=0.1)
            opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            step, seen = step + 1, seen + batch
            if time.time() - last > 20:
                last = time.time()
                ctx.log(f"train {frac:.0%} step {step} loss {loss.item():.4f}")
        if frac < 0.9 and refresh:                    # new graphs keep the network from memorising the pool
            m = int(refresh * len(data))
            data[:m] = ctx.sample(m, make)
            rng.shuffle(data)
    ctx.log(f"trained {step} steps on {seen} samples")
    return model.eval()


def _out(model, pair, node, mask):
    p = model(pair, node, mask)
    return p + node[..., model.residual] if getattr(model, "residual", None) is not None else p


@torch.no_grad()
def predict(ctx, model, instances, make=None, batch=256):
    """mu_U for each instance, clipped to the valid range."""
    make, out = make or features, []
    feats = ctx.map(make, instances)
    for i in range(0, len(feats), batch):
        chunk = feats[i:i + batch]
        pair, node, mask, _, _ = collate(chunk, ctx.device)
        p = _out(model, pair, node, mask).float().cpu().numpy()
        for s, inst in enumerate(instances[i:i + batch]):
            mu = np.exp(p[s, inst["U"]] + gym.PRIOR_MEAN) * inst["W"][inst["U"]].sum(1)
            out.append(np.maximum(mu, gym.mu_floor(inst)))
    return out
