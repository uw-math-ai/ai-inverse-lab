"""Torch modules behind ``operator_models`` (module-level so fitted models pickle; imports torch)."""
from __future__ import annotations

import torch
import torch.nn as nn


def mlp(d_in, width, d_out, depth=2):
    layers, d = [], d_in
    for _ in range(depth):
        layers += [nn.Linear(d, width), nn.GELU()]
        d = width
    layers.append(nn.Linear(d, d_out))
    return nn.Sequential(*layers)


class OperatorNet(nn.Module):
    """Branch: per-receiver encoder + mean/max pooling. Trunk: edge geometry. Decoder per edge."""

    def __init__(self, d_in, d_edge, width):
        super().__init__()
        self.enc = mlp(d_in, width, width)
        self.branch = mlp(2 * width, width, width)
        self.trunk = mlp(d_edge, width, width)
        self.dec = mlp(width, width, 1)
        self.edge_feat = None

    def bind(self, geo, dev):
        self.edge_feat = torch.from_numpy(geo["edge_feat"]).to(dev)

    def forward(self, F):                                              # F: (B, r, d_in)
        h = self.enc(F)
        z = self.branch(torch.cat([h.mean(1), h.amax(1)], dim=1))       # (B, W)
        t = self.trunk(self.edge_feat)                                  # (E, W)
        return self.dec(z[:, None, :] * t[None, :, :]).squeeze(-1)      # (B, E)


class GraphNet(nn.Module):
    """Residual mean-aggregation message passing on the network; receiver encodings at boundary nodes."""

    def __init__(self, d_in, d_node, d_edge, width, layers, global_context=True):
        super().__init__()
        self.global_context = bool(global_context)
        extra = width if self.global_context else 0
        self.enc = mlp(d_in, width, width)
        self.node0 = nn.Linear(d_node, width)
        self.upd = nn.ModuleList([mlp(2 * width + extra, width, width, 1) for _ in range(int(layers))])
        self.norm = nn.ModuleList([nn.LayerNorm(width) for _ in range(int(layers))])
        self.read = mlp(2 * width + d_edge, width, 1)

    def bind(self, geo, dev):
        e = torch.from_numpy(geo["edges"]).long().to(dev)
        self.e = e
        self.src_i = torch.cat([e[:, 0], e[:, 1]])
        self.dst_i = torch.cat([e[:, 1], e[:, 0]])
        deg = torch.zeros(geo["n_nodes"], device=dev).index_add_(
            0, self.dst_i, torch.ones(len(self.dst_i), device=dev))
        self.inv_deg = (1.0 / deg.clamp(min=1.0))[None, :, None]
        self.node_feat = torch.from_numpy(geo["node_feat"]).to(dev)
        self.edge_feat = torch.from_numpy(geo["edge_feat"]).to(dev)
        self.rcv_nodes = torch.from_numpy(geo["rcv_nodes"]).long().to(dev)
        self.n_nodes = int(geo["n_nodes"])

    def forward(self, F):                                              # F: (B, r, d_in)
        B = F.shape[0]
        h = self.node0(self.node_feat)[None].expand(B, -1, -1).clone()
        h[:, self.rcv_nodes] = h[:, self.rcv_nodes] + self.enc(F)
        for upd, norm in zip(self.upd, self.norm):
            agg = torch.zeros_like(h).index_add_(1, self.dst_i, h[:, self.src_i]) * self.inv_deg
            parts = [h, agg]
            if self.global_context:
                parts.append(h[:, self.rcv_nodes].mean(1, keepdim=True).expand(-1, self.n_nodes, -1))
            h = norm(h + upd(torch.cat(parts, dim=2)))
        hu, hv = h[:, self.e[:, 0]], h[:, self.e[:, 1]]
        ef = self.edge_feat[None].expand(B, -1, -1)
        return self.read(torch.cat([hu + hv, hu * hv, ef], dim=2)).squeeze(-1)
