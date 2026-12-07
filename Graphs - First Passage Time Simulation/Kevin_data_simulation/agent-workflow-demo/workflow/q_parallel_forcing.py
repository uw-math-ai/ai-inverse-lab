"""EXPERIMENTAL (not proved in Lean). Conjecture: forcing in parallel rounds needs data only through 2R+1, R = number of rounds.

Round r starts from the known set C with moments M valid for orders <= H.
For every u in C with exactly one unknown neighbour v (a force (u, v)):
  cross:    P^n(v, z) for z in C            from row u, orders n <= H-1
  between:  P^n(v_i, v_j) for new v_i, v_j  from row u_i applied to cross_j, orders n <= H-2
            (i == j gives the diagonal, as in the sequential proof)
So a whole round costs 2 orders, whatever its size. Sequential forcing costs 2 per vertex.

Status: exact recovery from data through 2R+1 holds on every instance tested
(tests/test_q_parallel_forcing.py) but has no formal proof yet. The proved
theorem (HiddenQRecoveryGoal) covers sequential forcing with data through 2k+1.
"""
from . import hidden_q_reference as ref


def rounds(w, B):
    N = len(w); C = list(B); out = []
    while len(C) < N:
        step = {}
        for u in C:
            outside = [v for v in range(N) if v not in C and w[u][v] != 0]
            if len(outside) == 1 and outside[0] not in step:
                step[outside[0]] = u
        if not step:
            return None
        out.append([(u, v) for v, u in step.items()])
        C += list(step)
    return out


def parallel_recover(w, B, known_q, data, H, schedule):
    N = len(w)
    M = ref.boundary_moment(B, ref.truncate_data(B, H, data))
    table = {(n, x, y): M(n, x, y) for n in range(H + 1) for x in B for y in B}
    C = list(B); q = {x: known_q[x] for x in B}
    for forces in schedule:
        if H < 3:
            break
        row = lambda u, t: table[1, u, u] if u == t else w[u][t]
        cross = {}
        for u, v in forces:
            for n in range(H):
                for z in C:
                    cross[n, v, z] = (table[n + 1, u, z] - sum(row(u, t) * table[n, t, z] for t in C)) / w[u][v]
        new = {}
        for ui, vi in forces:
            for _, vj in forces:
                for n in range(H - 1):
                    new[n, vi, vj] = (cross[n + 1, vj, ui] - sum(row(ui, t) * cross[n, vj, t] for t in C)) / w[ui][vi]
        H -= 2
        for (n, v, z), val in cross.items():
            if n <= H:
                table[n, v, z] = table[n, z, v] = val
        for (n, a, b), val in new.items():
            if n <= H:
                table[n, a, b] = val
        C += [v for _, v in forces]
        for _, v in forces:
            q[v] = ref.capacity(w, v) - table[1, v, v]
    return C, table, q, H


def check(w, q, B, schedule, H):
    """Assert exact values and the moment invariant; return True on full recovery."""
    data = ref.observations(w, q, B, H)
    C, table, qhat, Hleft = parallel_recover(w, B, q, data, H, schedule)
    powers = ref.matrix_powers(ref.kernel(w, q), max(Hleft, 0))
    for n in range(Hleft + 1):
        for x in C:
            for y in C:
                assert table[n, x, y] == powers[n][x][y], ('invariant', n, x, y)
    for x in C:
        assert qhat[x] == q[x], ('value', x)
    return len(C) == len(w)

