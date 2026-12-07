"""Exact Python transliteration of the Lean hidden-q specification, plus ground truth.

Part 1 mirrors the definitions in lean/HiddenQSpec.lean one for one (sum, capacity,
kernel, firstHit, boundaryMoment, truncateData, knownRow, crossEntry,
extendMoments, propagate, validForcing, recoveredState, estimate, squaredError,
remainingBound). It exists so the Lean statement can be tested on concrete
instances and compared with the separate implementation in q_zero_forcing.py.

Part 2 computes the same quantities independently of the specification: matrix
powers P^n and first-hit masses by brute-force path enumeration.

Part 3 generates random admissible instances with valid zero-forcing sequences.

All arithmetic uses fractions.Fraction, so every comparison is exact.
"""
from __future__ import annotations

from fractions import Fraction as F
from functools import lru_cache
import itertools
import random

# ------------------------------------------------------------------ 1. Lean specification

def lsum(xs, f):
    """Lean `sum`: a right fold, f x0 + (f x1 + (... + 0))."""
    acc = F(0)
    for x in reversed(list(xs)):
        acc = f(x) + acc
    return acc


def capacity(w, x):
    return 1 - lsum(range(len(w)), lambda y: w[x][y])


def kernel(w, q):
    N = len(w)
    return [[capacity(w, x) - q[x] if x == y else w[x][y] for y in range(N)] for x in range(N)]


def first_hit_table(P, H):
    """[firstHit P n for n in 0..H], following the Lean recursion exactly."""
    N = len(P)
    table = [[[F(0)] * N for _ in range(N)]]
    for n in range(1, H + 1):
        if n == 1:
            table.append([row[:] for row in P])
        else:
            prev = table[n - 1]
            table.append([[lsum(range(N), lambda z: F(0) if z == y else P[x][z] * prev[z][y])
                           for y in range(N)] for x in range(N)])
    return table


def truncate_data(B, H, data):
    return lambda n, x, y: data(n, x, y) if (n <= H and x in B and y in B) else F(0)


def boundary_moment(B, data):
    B = tuple(B)

    @lru_cache(maxsize=None)
    def moment(n, x, y):
        if not (x in B and y in B):
            return F(0)
        if n == 0:
            return F(1) if x == y else F(0)
        k = n - 1
        return lsum(range(k + 1), lambda j: data(j + 1, x, y) * moment(k - j, y, y))
    return moment


def known_row(w, M, u, t):
    return M(1, u, u) if u == t else w[u][t]


def cross_entry(w, C, M, u, v, n, z):
    return (M(n + 1, u, z) - lsum(C, lambda t: known_row(w, M, u, t) * M(n, t, z))) / w[u][v]


def extend_moments(w, C, M, u, v):
    C = tuple(C)

    @lru_cache(maxsize=None)
    def extended(n, x, y):
        if x == v:
            if y == v:
                return (cross_entry(w, C, M, u, v, n + 1, u)
                        - lsum(C, lambda t: known_row(w, M, u, t) * cross_entry(w, C, M, u, v, n, t))) / w[u][v]
            return cross_entry(w, C, M, u, v, n, y)
        if y == v:
            return cross_entry(w, C, M, u, v, n, x)
        return M(n, x, y)
    return extended


def propagate(w, C, M, forces):
    C = list(C)
    for (u, v) in forces:
        M = extend_moments(w, C, M, u, v)
        C = [v] + C
    return C, M


def forcing_prefix_ok(w, C, forces):
    """Lean `ForcingPrefix`: each step is locally valid; no spanning requirement."""
    C = list(C)
    for (u, v) in forces:
        if not (u in C and v not in C and w[u][v] != 0):
            return False
        if any(w[u][z] != 0 for z in range(len(w)) if z not in C and z != v):
            return False
        C = [v] + C
    return True


def valid_forcing(w, C, forces):
    """Lean `validForcing`: a locally valid sequence that ends with every vertex known."""
    return forcing_prefix_ok(w, C, forces) and set(C) | {v for _, v in forces} == set(range(len(w)))


def recovered_state(w, B, data, T, forces):
    H = 2 * T - 1
    return propagate(w, B, boundary_moment(B, truncate_data(B, H, data)), forces[:T - 1])


def estimate(w, B, known_q, data, T, forces):
    C, M = recovered_state(w, B, data, T, forces)
    return [known_q[x] if x in B else (capacity(w, x) - M(1, x, x) if x in C else capacity(w, x) / 2)
            for x in range(len(w))]


def squared_error(B, qhat, q):
    return lsum(range(len(q)), lambda x: F(0) if x in B else (qhat[x] - q[x]) ** 2)


def remaining_bound(w, C):
    return lsum(range(len(w)), lambda x: F(0) if x in C else (capacity(w, x) / 2) ** 2)


def observations(w, q, B, H):
    """Data function satisfying the theorem's hypothesis: firstHit on B x B for 1 <= n <= H."""
    table = first_hit_table(kernel(w, q), H)
    B = tuple(B)
    return lambda n, x, y: table[n][x][y] if (1 <= n <= H and x in B and y in B) else F(0)

# ------------------------------------------------------------------ 2. independent ground truth

def matmul(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(len(B))) for j in range(len(B[0]))]
            for i in range(len(A))]


def matrix_powers(P, H):
    N = len(P)
    result = [[[F(int(i == j)) for j in range(N)] for i in range(N)]]
    for _ in range(H):
        result.append(matmul(result[-1], P))
    return result


def first_hit_brute_force(P, n, x, y):
    """Total weight of paths x = z0, ..., zn = y with z1, ..., z(n-1) all different from y."""
    N = len(P)
    others = [z for z in range(N) if z != y]
    total = F(0)
    for middle in itertools.product(others, repeat=n - 1):
        path = (x,) + middle + (y,)
        weight = F(1)
        for a, b in zip(path, path[1:]):
            weight *= P[a][b]
            if not weight:
                break
        total += weight
    return total

# ------------------------------------------------------------------ 3. random instances

def weighted_graph(N, edges, rng, scale=None):
    """Symmetric weights on `edges` with every row sum at most one."""
    degree = [0] * N
    for a, b in edges:
        degree[a] += 1
        degree[b] += 1
    w = [[F(0)] * N for _ in range(N)]
    for a, b in edges:
        cap = scale if scale is not None else F(1, max(degree[a], degree[b]))
        value = cap * F(rng.randint(1, 12), 12)
        if scale is None and rng.random() < 0.15:
            value = cap  # sometimes saturate a row exactly
        w[a][b] = w[b][a] = value
    return w


def random_potential(w, rng):
    q = []
    for x in range(len(w)):
        c = capacity(w, x)
        r = rng.random()
        q.append(F(0) if r < 0.1 else c if r < 0.2 else c * F(rng.randint(0, 20), 20))
    return q


def random_connected_edges(N, rng, extra=0.25):
    order = list(range(N))
    rng.shuffle(order)
    edges = set()
    for i in range(1, N):
        a, b = order[i], order[rng.randrange(i)]
        edges.add((min(a, b), max(a, b)))
    for a in range(N):
        for b in range(a + 1, N):
            if rng.random() < extra:
                edges.add((a, b))
    return sorted(edges)


def random_forcing(w, B, rng):
    """A random valid zero-forcing sequence from B, or None if B is not zero forcing."""
    N = len(w)
    C = list(B)
    sequence = []
    while len(C) < N:
        moves = [(u, outside[0]) for u in C
                 for outside in [[v for v in range(N) if v not in C and w[u][v] != 0]]
                 if len(outside) == 1]
        if not moves:
            return None
        u, v = rng.choice(moves)
        sequence.append((u, v))
        C = [v] + C
    return sequence


def random_instance(rng, N):
    """(w, q, B, forces) with symmetric admissible w and a valid zero-forcing sequence."""
    while True:
        w = weighted_graph(N, random_connected_edges(N, rng), rng)
        q = random_potential(w, rng)
        for _ in range(30):
            B = rng.sample(range(N), rng.randint(1, N))
            forces = random_forcing(w, B, rng)
            if forces is not None:
                return w, q, B, forces


def instances(seed, count, sizes=(2, 7)):
    rng = random.Random(seed)
    for _ in range(count):
        yield random_instance(rng, rng.randint(*sizes))
