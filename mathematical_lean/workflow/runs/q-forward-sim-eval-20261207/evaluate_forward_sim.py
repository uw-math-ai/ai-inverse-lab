"""Evaluate the zero-forcing hidden-q recovery on forward-simulation data.

Independent float re-implementation of workflow.q_zero_forcing.recover, generalised to a
reversible kernel (mu_x K_xy = mu_y K_yx) so the paper9 degree-normalised grid can be tested,
with no exact-equality consistency checks so Monte Carlo data are accepted.
"""
import sys, json, time, math
from fractions import Fraction as F
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[2]          # .../mathematical_lean
sys.path.insert(0, str(PROJ / 'forwardSimulation'))
sys.path.insert(0, str(PROJ))
OUT = str(HERE)

from forward_sim.model import parse_config, build_kernel
from forward_sim.engine import simulate, exact_first_passage
from forward_sim.graphs import GRAPHS
from workflow.q_zero_forcing import recover, first_passage

RESULTS = {}
DATA = {}


def forcing(W, B):
    n = len(W); known = set(B); seq = []
    while len(known) < n:
        for u in sorted(known):
            outside = [v for v in range(n) if v not in known and W[u][v] > 0]
            if len(outside) == 1:
                seq.append((u, outside[0])); known.add(outside[0]); break
        else:
            return seq, sorted(set(range(n)) - known)
    return seq, []


def recover_float(K, mu, B, kill_known, r, T):
    """r[(x,y)] = [r(1,x,y), ..., r(2T-1,x,y)]. Returns (kill estimates, recovered list, seq)."""
    n = len(K); H = 2 * T - 1
    W = np.array(K, dtype=float).copy(); np.fill_diagonal(W, 0.0)
    cap = 1.0 - W.sum(axis=1)
    seq, stuck = forcing(W, B)
    if stuck:
        raise ValueError(f'not zero forcing: {stuck}')
    M = {}
    for x in B:
        for y in B:
            M[0, x, y] = 1.0 if x == y else 0.0
    for m in range(1, H + 1):
        for x in B:
            for y in B:
                M[m, x, y] = sum(r[x, y][k - 1] * M[m - k, y, y] for k in range(1, m + 1))
    kill = {x: float(kill_known[x]) for x in B}
    C = list(B)
    for u, v in seq:
        if H < 3:
            break
        a = W[u][v]
        row = {z: (cap[u] - kill[u] if z == u else W[u][z]) for z in C}
        cross = {(m, z): (M[m + 1, u, z] - sum(row[t] * M[m, t, z] for t in C)) / a
                 for m in range(H) for z in C}
        diag = {m: (cross[m + 1, u] * mu[v] / mu[u]
                    - sum(row[t] * cross[m, t] * mu[v] / mu[t] for t in C)) / a
                for m in range(H - 1)}
        kill[v] = cap[v] - diag[1]
        for m in range(H - 1):
            for z in C:
                M[m, v, z] = cross[m, z]
                M[m, z, v] = cross[m, z] * mu[v] / mu[z]
            M[m, v, v] = diag[m]
        C.append(v); H -= 2
    return kill, C, seq


def rdict(rt, observed):
    return {(x, y): [float(v) for v in rt[:, i, j]]
            for i, x in enumerate(observed) for j, y in enumerate(observed)}


def jacobian(K, mu, B, kill_known, rt, T, hidden, h=1e-6):
    observed = list(B)
    def f(arr):
        kill, _, _ = recover_float(K, mu, B, kill_known, rdict(arr, observed), T)
        return np.array([kill[v] for v in hidden])
    flat = rt.reshape(-1).astype(float)
    J = np.zeros((len(hidden), flat.size))
    for k in range(flat.size):
        p = flat.copy(); p[k] += h
        m = flat.copy(); m[k] -= h
        J[:, k] = (f(p.reshape(rt.shape)) - f(m.reshape(rt.shape))) / (2 * h)
    return J


def multinomial_cov_unit(rt):
    """Covariance of the empirical r for N=1: block per (x,y) pair over times."""
    H, b, _ = rt.shape
    S = np.zeros((H * b * b, H * b * b))
    for i in range(b):
        for j in range(b):
            idx = [t * b * b + i * b + j for t in range(H)]
            p = rt[:, i, j]
            S[np.ix_(idx, idx)] = np.diag(p) - np.outer(p, p)
    return S


def predicted_rms(J, rt):
    cov = J @ multinomial_cov_unit(rt) @ J.T
    return math.sqrt(np.trace(cov)), np.sqrt(np.diag(cov))


# ---------------------------------------------------------------- paper8 ladder
def run_graph(gid, qrates, Tprime, N_list, seeds, label):
    g = GRAPHS[gid]
    H = 2 * Tprime - 1
    cfg = parse_config({'graph': gid, 'T': H, 'N': 1, 'q': qrates, 'seed': 1})
    K, kill, P = build_kernel(cfg)
    mu = list(g.mu); B = list(g.observed)
    hidden = [x for x in range(g.size) if x not in B]
    kill_known = {x: kill[x] for x in B}
    seq, stuck = forcing(np.where(np.eye(g.size) == 1, 0, K), B)
    out = {'graph': gid, 'name': g.name, 'observed': B, 'hidden': hidden, 'dt': cfg.dt,
           'q_rates': list(qrates), 'kill_probabilities': kill.tolist(), 'kernel_symmetric': bool(np.allclose(K, K.T)),
           'forcing_sequence': seq, 'stuck': stuck, 'm': len(hidden), 'T_prime': Tprime, 'H': H}
    print(f'\n### {label}: {g.name}, B={B}, hidden={hidden}, dt={cfg.dt}, forcing={seq}, stuck={stuck}')

    # exact data from the forward simulator
    rt = exact_first_passage(K, H, tuple(B))
    t0 = time.perf_counter()
    kill_hat, C, _ = recover_float(K, mu, B, kill_known, rdict(rt, B), Tprime)
    el = time.perf_counter() - t0
    err = {v: kill_hat[v] - kill[v] for v in hidden}
    out['exact_float'] = {'kill_hat': {v: kill_hat[v] for v in hidden}, 'abs_err': err,
                          'max_abs_err': max(abs(e) for e in err.values()), 'seconds': el}
    print('exact forward data -> max |kill_hat - kill| =', out['exact_float']['max_abs_err'], f'({el*1e3:.1f} ms)')

    # partial horizons on exact data (the PDF's decay-in-T question)
    cap = 1 - np.where(np.eye(g.size) == 1, 0, K).sum(axis=1)
    hor = []
    for Tp in range(1, Tprime + 1):
        rt_p = exact_first_passage(K, 2 * Tp - 1, tuple(B))
        kh, Cp, _ = recover_float(K, mu, B, kill_known, rdict(rt_p, B), Tp)
        est = {v: (kh[v] if v in kh else cap[v] / 2) for v in hidden}
        sq = sum((est[v] - kill[v]) ** 2 for v in hidden)
        bound = sum((cap[v] / 2) ** 2 for v in hidden if v not in kh)
        hor.append({'T': Tp, 'times': 2 * Tp - 1, 'recovered': [v for v in hidden if v in kh],
                    'squared_error': sq, 'bound': bound})
        print(f'  T={Tp} (times 1..{2*Tp-1}): recovered {[v for v in hidden if v in kh]}, '
              f'sq.err={sq:.3e}, bound={bound:.3e}')
    out['horizons'] = hor

    # linear noise amplification
    J = jacobian(K, mu, B, kill_known, rt, Tprime, hidden)
    rms1, per1 = predicted_rms(J, rt)
    out['sensitivity'] = {'jacobian_fro': float(np.linalg.norm(J)), 'jacobian_max_abs': float(np.abs(J).max()),
                          'predicted_rms_times_sqrtN': rms1,
                          'predicted_per_vertex_times_sqrtN': {v: float(per1[i]) for i, v in enumerate(hidden)}}
    print(f'  noise amplification: predicted l2 error ~ {rms1:.3g}/sqrt(N); per vertex ' +
          ', '.join(f'{v}:{per1[i]:.3g}' for i, v in enumerate(hidden)))
    for tol in (0.1, 0.01, 0.001):
        print(f'    N for l2 error {tol}: ~{(rms1/tol)**2:.3g} trajectories per pair')

    # Raw forward-simulation data: exact tensor plus Monte Carlo counts per run.
    # Axes are [time 1..H, source index in observed, target index in observed].
    DATA[label] = {'graph': gid, 'observed': B, 'hidden': hidden, 'times': list(range(1, H + 1)),
                   'dt': cfg.dt, 'q_rates': list(qrates), 'kill_probabilities': kill.tolist(),
                   'kernel': K.tolist(), 'r_exact': rt.tolist(), 'monte_carlo': []}

    # Monte Carlo data
    mc = []
    for N in N_list:
        errs = []
        for seed in (seeds if N < 5_000_000 else seeds[:1]):
            cfg = parse_config({'graph': gid, 'T': H, 'N': N, 'q': qrates, 'seed': seed})
            t0 = time.perf_counter()
            res = simulate(cfg)
            el = time.perf_counter() - t0
            remp = np.array(res['r_empirical'])
            DATA[label]['monte_carlo'].append({'N': N, 'seed': seed, 'counts': res['counts'],
                                               'killed': [[p['killed_count'] for p in res['pairs'][i*len(B):(i+1)*len(B)]] for i in range(len(B))],
                                               'censored': [[p['censored_count'] for p in res['pairs'][i*len(B):(i+1)*len(B)]] for i in range(len(B))],
                                               'data_frne_percent': res['metrics']['frne_percent']})
            kh, _, _ = recover_float(K, mu, B, kill_known, rdict(remp, B), Tprime)
            e = np.array([kh[v] - kill[v] for v in hidden])
            errs.append(e)
            mc.append({'N': N, 'seed': seed, 'kill_hat': {v: kh[v] for v in hidden},
                       'err': e.tolist(), 'l2': float(np.linalg.norm(e)), 'linf': float(np.abs(e).max()),
                       'data_frne_percent': res['metrics']['frne_percent'], 'sim_seconds': el})
        E = np.array(errs)
        obs_rms = math.sqrt(np.mean(np.sum(E ** 2, axis=1)))
        print(f'  MC N={N:>9}: observed RMS l2 err over {len(errs)} seed(s) = {obs_rms:.3e} '
              f'(predicted {rms1/math.sqrt(N):.3e}); per-vertex RMS ' +
              ', '.join(f'{v}:{math.sqrt(np.mean(E[:, i]**2)):.2e}' for i, v in enumerate(hidden)) +
              f'; true kill ' + ', '.join(f'{v}:{kill[v]:.3f}' for v in hidden))
    out['monte_carlo'] = mc
    RESULTS[label] = out
    return out


# --------------------------------------------------------------- depth scaling
def depth_scaling(ns, w=0.25, qrate=0.1):
    print('\n### Depth scaling: endpoint-observed path, w=%g, hidden kill=%g' % (w, qrate))
    rows = []
    for n in ns:
        K = np.zeros((n, n))
        for i in range(n - 1):
            K[i, i + 1] = K[i + 1, i] = w
        kill = np.full(n, qrate); kill[0] = 0.05
        np.fill_diagonal(K, 1 - K.sum(axis=1) - kill)
        B = [0]; hidden = list(range(1, n)); Tp = n; H = 2 * Tp - 1
        rt = exact_first_passage(K, H, (0,))
        DATA.setdefault('depth_scaling', []).append({'n': n, 'observed': B, 'times': list(range(1, H + 1)),
                                                     'kill_probabilities': kill.tolist(), 'kernel': K.tolist(),
                                                     'r_exact': rt.tolist()})
        kh, _, _ = recover_float(K, [1.0] * n, B, {0: kill[0]}, rdict(rt, B), Tp)
        fl_err = max(abs(kh[v] - kill[v]) for v in hidden)
        J = jacobian(K, [1.0] * n, B, {0: kill[0]}, rt, Tp, hidden)
        rms1, per1 = predicted_rms(J, rt)
        # exact rational check with the project's own solver
        Wf = [[F(0)] * n for _ in range(n)]
        for i in range(n - 1):
            Wf[i][i + 1] = Wf[i + 1][i] = F(w)
        qf = [F(kill[i]) for i in range(n)]
        data = first_passage(Wf, qf, B, H)
        t0 = time.perf_counter()
        ans = recover(Wf, B, {0: qf[0]}, data, Tp)
        el = time.perf_counter() - t0
        exact_ok = ans['full_recovery'] and all(ans['estimate'][v] == qf[v] for v in hidden)
        rows.append({'n': n, 'm': n - 1, 'H': H, 'float_roundoff_max_err': fl_err,
                     'predicted_rms_times_sqrtN': rms1, 'deepest_vertex_times_sqrtN': float(per1[-1]),
                     'exact_rational_recovery': bool(exact_ok), 'rational_seconds': el})
        print(f'  n={n} m={n-1} times=1..{H}: exact rational recovery={exact_ok} ({el*1e3:.0f} ms); '
              f'float roundoff={fl_err:.1e}; noise amp l2={rms1:.3g}/sqrtN, deepest={per1[-1]:.3g}/sqrtN '
              f'-> N for 1% on deepest ~{(per1[-1]/0.01)**2:.2g}')
    RESULTS['depth_scaling'] = rows


if __name__ == '__main__':
    t0 = time.perf_counter()
    # paper8: weight 0.25, mu=1, max rate 0.75 so q<=0.25 keeps dt=1 (the PDF's unit time step)
    run_graph('paper8', [0.10, 0.05, 0.20, 0.00, 0.15, 0.25, 0.02, 0.08], 6,
              [10_000, 100_000, 1_000_000, 5_000_000], [1, 2, 3, 4, 5], 'paper8')
    # paper9: degree-normalised (mu = degree), non-symmetric kernel; generalised algorithm
    run_graph('paper9', [0.10, 0.05, 0.20, 0.00, 0.15, 0.25, 0.02, 0.08, 0.12], 7,
              [100_000, 1_000_000], [1, 2, 3], 'paper9')
    depth_scaling([3, 4, 5, 6, 7, 8, 9])
    RESULTS['total_seconds'] = time.perf_counter() - t0
    with open(OUT + '/results.json', 'w', encoding='utf-8') as f:
        json.dump(RESULTS, f, indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o))
    with open(OUT + '/forward-sim-data.json', 'w', encoding='utf-8') as f:
        json.dump(DATA, f, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o))
    print('\nTotal seconds:', RESULTS['total_seconds'])
