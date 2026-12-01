"""Constructive hidden-q recovery from exact positive-time first-passage data.

The inverse function accepts no hidden potential or hidden occupancy data.
All arithmetic is rational; the mathematical result also applies over the reals.
"""
from fractions import Fraction as F


def validated_graph(weights, observed):
    W = [[F(x) for x in row] for row in weights]
    N = len(W)
    B = list(observed)
    if N < 2 or any(len(row) != N for row in W):
        raise ValueError('Require a square graph matrix with at least two vertices.')
    if not B or len(set(B)) != len(B) or len(B) >= N or any(type(x) is not int or not 0 <= x < N for x in B):
        raise ValueError('B must be nonempty, proper, distinct and in range.')
    if any(W[x][x] or sum(W[x]) > 1 or any(a < 0 for a in W[x]) for x in range(N)):
        raise ValueError('Require zero diagonal, nonnegative weights and row sums at most one.')
    if any(W[x][y] != W[y][x] for x in range(N) for y in range(N)):
        raise ValueError('Weights must be symmetric.')
    seen = {0}
    for _ in range(N):
        seen |= {y for x in seen for y in range(N) if W[x][y] > 0}
    if len(seen) != N:
        raise ValueError('Graph must be connected.')
    return W, sorted(B)


def forcing_sequence(W, B):
    known = set(B); sequence = []
    while len(known) < len(W):
        for u in sorted(known):
            outside = [v for v in range(len(W)) if v not in known and W[u][v] > 0]
            if len(outside) == 1:
                v = outside[0]; sequence.append((u, v)); known.add(v)
                break
        else:
            return sequence, sorted(set(range(len(W))) - known)
    return sequence, []


def boundary_moments(B, observations, H):
    r = {}
    for x in B:
        for y in B:
            values = observations.get((x,y))
            if values is None or len(values) != H:
                raise ValueError(f'Need precisely {H} first-passage values for pair {(x,y)}.')
            r[x,y] = list(map(F, values))
            if any(v < 0 or v > 1 for v in r[x,y]) or sum(r[x,y]) > 1:
                raise ValueError('Invalid unconditional first-passage probabilities.')
    M = {(0,x,y): F(x == y) for x in B for y in B}
    for n in range(1,H+1):
        for x in B:
            for y in B:
                M[n,x,y] = sum(r[x,y][k-1] * M[n-k,y,y] for k in range(1,n+1))
    if any(M[n,x,y] != M[n,y,x] for n in range(H+1) for x in B for y in B):
        raise ValueError('Boundary moments are not symmetric; data do not fit the model.')
    return M


def recover(weights, observed, q_observed, observations, T): # comparing previous results.
    """Return exact recovered coordinates, midpoint estimates, and an l2 error bound.

    T is the PDF's T: input times are 1,...,2T-1, not 1,...,T.
    For a zero-forcing B, min(T-1, |X minus B|) hidden vertices are recovered.
    Error bound is conditional on exact data from an admissible q in this model.
    """
    if type(T) is not int or not 1 <= T <= 64:
        raise ValueError('T must be an integer in 1..64.')
    W, B = validated_graph(weights, observed)
    sequence, stuck = forcing_sequence(W, B)
    if stuck:
        raise ValueError(f'B is not zero forcing; this sufficient theorem does not apply. Unforced vertices: {stuck}')
    if set(q_observed) != set(B):
        raise ValueError('Supply q only and exactly on B; hidden q is not an inverse input.')
    capacity = {x: 1-sum(W[x]) for x in range(len(W))}
    recovered = {x: F(q_observed[x]) for x in B}
    if any(not 0 <= recovered[x] <= capacity[x] for x in B):
        raise ValueError('Known q is inadmissible.')
    H = 2*T-1
    M = boundary_moments(B, observations, H)
    C = list(B)
    if any(M[1,x,y] != (capacity[x]-recovered[x] if x==y else W[x][y]) for x in B for y in B):
        raise ValueError('Time-one data disagree with known weights or q on B.')
    trace=[]
    for u,v in sequence:
        if H < 3: break
        a = W[u][v]
        row = {z: capacity[u]-recovered[u] if z==u else W[u][z] for z in C}
        cross = {}
        for n in range(H):
            for z in C:
                cross[n,z] = (M[n+1,u,z] - sum(row[t]*M[n,t,z] for t in C)) / a
        diag = {n: (cross[n+1,u] - sum(row[t]*cross[n,t] for t in C))/a for n in range(H-1)}
        if diag[0] != 1 or any(cross[0,z] != 0 for z in C):
            raise ValueError('Propagation violated the time-zero identity; inconsistent data.')
        recovered[v] = capacity[v]-diag[1]
        if not 0 <= recovered[v] <= capacity[v]:
            raise ValueError('Recovered potential is inadmissible; exact-data assumptions failed.')
        for n in range(H-1):
            for z in C:
                M[n,v,z] = M[n,z,v] = cross[n,z]
            M[n,v,v] = diag[n]
        trace.append({'force': [u,v], 'known_before': C[:], 'horizon_before': H,
                      'horizon_after': H-2, 'q_recovered': recovered[v], 'divisor': a})
        C.append(v); H-=2
    unrecovered = [x for x in range(len(W)) if x not in recovered]
    estimate = {x: recovered[x] if x in recovered else capacity[x]/2 for x in range(len(W))}
    return {'estimate': estimate, 'recovered_vertices': sorted(recovered), 'unrecovered_vertices': unrecovered,
            'squared_l2_error_bound': sum((capacity[x]/2)**2 for x in unrecovered),
            'full_recovery': not unrecovered, 'sufficient_T': len(sequence)+1,
            'forcing_sequence': sequence, 'trace': trace,
            'evidence_scope': 'Exact rational algorithm; bound assumes data generated by an admissible potential. Not a noisy-data guarantee.'}


def first_passage(weights, q, B, H):
    """Forward generator for tests only. Its hidden q is never passed to recover."""
    W, B = validated_graph(weights, B); q=list(map(F,q)); N=len(W)
    if len(q) != N or any(not 0 <= q[x] <= 1-sum(W[x]) for x in range(N)):
        raise ValueError('Inadmissible forward potential.')
    K=[[1-sum(W[x])-q[x] if x==y else W[x][y] for y in range(N)] for x in range(N)]
    result={}
    for x in B:
        for y in B:
            alive=[F(i==x) for i in range(N)]; values=[]
            for _ in range(H):
                alive=[sum(alive[i]*K[i][j] for i in range(N)) for j in range(N)]
                values.append(alive[y]); alive[y]=F(0)
            result[x,y]=values
    return result
