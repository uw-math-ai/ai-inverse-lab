"""Cramér–Rao lower bound for hidden killing probabilities from first-passage data on B×B.

Per-trajectory Fisher information of the multinomial outcome (hit at t=1..H, or no hit by H)
for each ordered observed pair, summed over pairs; derivatives by complex step.
Run from the project directory with the project's Python:
    .venv\\Scripts\\python.exe workflow\\runs\\q-forward-sim-eval-20261207\\cramer_rao.py
"""
import sys, math
from pathlib import Path
import numpy as np

PROJ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJ / 'forwardSimulation'))
from forward_sim.model import parse_config, build_kernel
from forward_sim.graphs import GRAPHS


def fp_complex(K, H, observed):
    idx = list(observed); b = len(idx)
    ans = np.zeros((H, b, b), dtype=complex)
    for j, tgt in enumerate(idx):
        prev = K[:, tgt].astype(complex).copy()
        ans[0, :, j] = prev[idx]
        for t in range(1, H):
            prev[tgt] = 0
            prev = K @ prev
            ans[t, :, j] = prev[idx]
    return ans


def crb(K0, B, hidden, H, h=1e-30):
    r0 = fp_complex(K0, H, B).real
    p0 = 1 - r0.sum(axis=0)
    D = []
    for v in hidden:
        K = K0.astype(complex).copy(); K[v, v] -= 1j * h   # K_vv = capacity - kill
        r = fp_complex(K, H, B)
        D.append((r.imag / h, -(r.imag / h).sum(axis=0)))
    m = len(hidden); I = np.zeros((m, m))
    mask = r0 > 1e-300
    for a in range(m):
        for c in range(m):
            dr_a, dp_a = D[a]; dr_c, dp_c = D[c]
            I[a, c] = np.sum(dr_a[mask] * dr_c[mask] / r0[mask]) + \
                      np.sum(dp_a * dp_c / np.where(p0 > 1e-300, p0, np.inf))
    cov = np.linalg.pinv(I)
    return np.sqrt(np.diag(cov)), math.sqrt(np.trace(cov)), np.linalg.cond(I)


if __name__ == '__main__':
    print('CRB on RMS error x sqrt(N) for any unbiased estimator using r(1..H) on BxB')
    for gid, q, Tp in [('paper8', [0.10, 0.05, 0.20, 0.00, 0.15, 0.25, 0.02, 0.08], 6),
                       ('paper9', [0.10, 0.05, 0.20, 0.00, 0.15, 0.25, 0.02, 0.08, 0.12], 7)]:
        g = GRAPHS[gid]; Hmin = 2 * Tp - 1
        cfg = parse_config({'graph': gid, 'T': Hmin, 'N': 1, 'q': q, 'seed': 1}); K, kill, _ = build_kernel(cfg)
        B = list(g.observed); hidden = [x for x in range(g.size) if x not in B]
        for H in (Hmin, 2 * Hmin, 51, 201):
            per, tot, cnd = crb(K, B, hidden, H)
            print(f'  {gid} H={H:3d}: CRB l2={tot:8.3g}/sqrtN  per vertex '
                  + ', '.join(f'{v}:{per[i]:.3g}' for i, v in enumerate(hidden)) + f'   cond(I)={cnd:.2g}')
    print('\nEndpoint path w=0.25, hidden kill 0.1: CRB on deepest vertex')
    for n in range(3, 10):
        K = np.zeros((n, n))
        for i in range(n - 1):
            K[i, i + 1] = K[i + 1, i] = 0.25
        kill = np.full(n, 0.1); kill[0] = 0.05
        np.fill_diagonal(K, 1 - K.sum(axis=1) - kill)
        hidden = list(range(1, n)); Hmin = 2 * n - 1
        r1 = crb(K, [0], hidden, Hmin); r2 = crb(K, [0], hidden, 201)
        print(f'  m={n-1}: H={Hmin}: {r1[0][-1]:9.3g}/sqrtN (cond {r1[2]:.1g}); H=201: {r2[0][-1]:9.3g}/sqrtN')
