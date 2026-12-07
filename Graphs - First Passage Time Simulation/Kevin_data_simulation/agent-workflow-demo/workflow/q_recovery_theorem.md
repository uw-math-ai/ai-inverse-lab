# Constructive recovery of hidden q from finite first-passage data

## Target and status

This addresses [actual.md](../actual.md) and Section 2, page 4 of [the supplied PDF](../../GraphRandomWalkWithAbsorption.pdf). The PDF's model has unit vertex masses, time step 1, known symmetric edge weights, and **unconditional positive-time** first-passage/return probabilities. The cemetery state is absorbing. The data include times `1,...,2T−1`, not an infinite-time tail.

The result below supplies one explicit sufficient meaning of “nice B,” a reconstruction algorithm, and a finite-horizon error bound. It allows edges between hidden vertices. It is an assistant-developed mathematical argument and implementation, not a result discovered by the earlier model runs. Novelty is not claimed. The final section distinguishes mathematical proofs, Lean-checked components, and computational tests.

## Theorem

Let `X` be a finite labelled connected undirected simple graph with known weights `w_xy=w_yx≥0`, positive exactly on edges. Put

\[
d_x=\sum_y w_{xy},\qquad c_x=1-d_x\ge0,
\qquad 0\le q_x\le c_x.
\]

The killed-walk kernel is `K_xy=w_xy` for `x≠y` and `K_xx=c_x−q_x`. Let `B` be a nonempty proper subset, with `q|B` known, and put `m=|X\B|`.

Assume **B is a zero-forcing set**: there is a sequence `(u_j,v_j)`, `j=1,...,m`, such that, with `C_0=B` and `C_j=C_{j−1}∪{v_j}`, the vertex `u_j` belongs to `C_{j−1}` and has exactly one neighbor outside that set, namely `v_j`. This condition is checkable using only the known graph.

Given exact `r(n,x,y)=P_x(τ_y=n)` for `x,y∈B` and `1≤n≤2T−1`, where `τ_y=inf{n≥1:X_n=y}`, the algorithm below recovers `q` exactly on

\[
C_k,\qquad k=\min\{T-1,m\}.
\]

Consequently, **all hidden potentials are recovered exactly whenever `T≥m+1`.** In particular, the data map is injective on the full admissible potential box under these hypotheses and this horizon. This is global uniqueness, not an unproved assertion about a generic Jacobian.

For shorter horizons, define the estimate on unrecovered vertices by `q̃_x=c_x/2`, retaining the exactly recovered coordinates. Then

\[
\boxed{\|\widetilde q-q\|_{\ell^2(X\setminus B)}
\le \frac12\sqrt{\sum_{x\notin C_k}c_x^2}
\le \frac{c_{\max}}2\sqrt{\max\{m-T+1,0\}}.}
\]

This is an explicit, monotone finite-horizon error envelope with exact zero after a finite threshold. It is not asserted to be sharp before that threshold. The partial midpoint estimate need not reproduce every supplied datum; its stated guarantee is the error bound. No measurement noise is assumed.

## Proof and algorithm

### 1. First-passage data determine boundary occupancy moments

Write `M_n(x,y)=(K^n)_{xy}`. For `n≥1`, decomposition at the first positive hit of `y` gives

\[
M_n(x,y)=\sum_{s=1}^{n}r(s,x,y)M_{n-s}(y,y),
\qquad M_0(x,y)=\delta_{xy}.
\]

Every path at `y` at time `n` has a unique first positive hit `s≤n`, including when `x=y`. The Markov property gives the remaining occupancy factor. Paths absorbed before arrival contribute to neither side. Thus there is no conditioning on survival and no missing infinite-time datum.

Starting with `M_0`, compute the diagonal and cross entries recursively in increasing `n`. Only earlier diagonal moments occur on the right. We therefore know every entry of `M_n|B×B` through `H=2T−1`. Since the weights are symmetric and the masses are one, `K` and every `M_n` are symmetric.

### 2. A forcing step reveals a new moment row

Suppose the following invariant holds: we know `q|C` and `M_n|C×C` for `0≤n≤H`, with `H≥3`. Let `u∈C` have the unique neighbor `v∉C`, and put `a=w_uv>0`. The entire row `K_uz` for `z∈C` is known, including its diagonal.

The matrix recurrence `M_{n+1}=K M_n`, and the fact that all other outside coefficients in row `u` vanish, give

\[
M_{n+1}(u,z)=\sum_{t\in C}K_{ut}M_n(t,z)+aM_n(v,z).
\]

For `z∈C`, solve this identity:

\[
\boxed{M_n(v,z)=
\frac{M_{n+1}(u,z)-\sum_{t\in C}K_{ut}M_n(t,z)}{a},
\quad 0\le n\le H-1.}
\]

All quantities on the right are known. Symmetry also gives `M_n(z,v)` to this horizon. No hidden observations or hidden ground truth have been supplied.

### 3. Recover the new diagonal and q

Apply the same matrix recurrence with column `v`:

\[
\boxed{M_n(v,v)=
\frac{M_{n+1}(u,v)-\sum_{t\in C}K_{ut}M_n(t,v)}{a},
\quad 0\le n\le H-2.}
\]

The cross moments needed here were obtained in the previous step. In particular, `H≥3` supplies `M_1(v,v)=K_vv`, hence

\[
\boxed{q_v=c_v-M_1(v,v).}
\]

Enlarge `C` to `C∪{v}` and retain moments through `H−2`. The invariant is preserved. Each division is by a known positive edge weight; the procedure never divides by an unknown potential or an unproved nonzero determinant.

### 4. Finite horizon and uniqueness

After `j` forces the available moment horizon is `2T−1−2j`. A further force is possible whenever this is at least 3. Therefore exactly `min(T−1,m)` vertices can be processed along the chosen sequence. At `T≥m+1`, all `m` hidden vertices are processed.

Every operation depends only on the known graph, known `q|B`, and supplied observations. If two admissible potentials have the same supplied data and known observed potentials, the deterministic procedure produces the same hidden coordinates; at the full horizon these are their respective true coordinates. Thus the potentials coincide.

### 5. Error bound

Recovered coordinates have zero error. At an unrecovered coordinate, admissibility gives `q_x∈[0,c_x]`, so `|c_x/2−q_x|≤c_x/2`. Squaring, summing and taking a square root proves the first bound. There are `max(m−T+1,0)` unrecovered coordinates, which proves the second bound. This uses no unsupported implication from small forward tails to small inverse error.

## Why the horizon can matter even on a path

For an endpoint-observed path with `m` hidden vertices, a change in the last potential first affects an observed return at time `2m+1`: the walk must travel `m` edges out, spend one holding step at the last vertex, and travel `m` edges back. All shorter returns are independent of that last diagonal. The coefficient of that last holding probability in the time-`2m+1` return is the positive product of squared path-edge weights. Provided the last admissible interval has positive length, two distinct last potentials therefore have identical data below that time. The sufficient threshold `T=m+1` is necessary for this family.

## Implementation

- [q_zero_forcing.py](q_zero_forcing.py): exact rational forward generator, renewal inversion, forcing sequence, inverse solver and partial-error envelope. The inverse API explicitly rejects an input dictionary containing hidden q.
- [q_recovery_validation.py](q_recovery_validation.py): 30 actual reconstruction/error-bound cases, across paths, cycles, a ladder, stars, a complete graph and a branched tree. The weighted path uses unequal edge weights. Ground truth is separated from inverse inputs in every saved record.
- [Unit tests](tests/test_q_zero_forcing.py): hidden-to-hidden edges, all path horizons, zero and maximal killing rates, non-forcing sets, bad data, and the path horizon obstruction.

Run from the project directory:

```powershell
.\.venv\Scripts\python.exe -m workflow.q_recovery_validation
```

Arithmetic work is bounded by `O(H²|B|² + m H |X|²)` elementary field operations, with `H=2T−1`; rational numerator/denominator growth is additional bit complexity. Exact reconstruction is not a claim of numerical stability: repeated divisions by small weights may amplify noise. A noisy-data theorem needs a separate conditioning analysis.

## What Lean has checked

**The complete fixed `MathAILab.HiddenQRecoveryGoal` is now proved** in [HiddenQStructured.lean](lean/HiddenQStructured.lean), with the [clean build and axiom audit](runs/q-structured-proof-20261130/report.md) recorded separately from the earlier model campaign.

The modular proof establishes renewal from the finite first-hit recurrence, correctness of the observed boundary moments, ordinary-moment symmetry, the single forcing step with its two-order horizon loss, induction through the forcing sequence, exact reconstruction on recovered vertices, the squared-error sum bound, and full recovery when `forces.length < T`. The original target and its assumptions are unchanged. Only standard foundational axioms are used.

The older [ZeroForcingRecovery.lean](lean/ZeroForcingRecovery.lean) remains as a historical collection of component proofs. The complete new target concerns the finite-kernel specification. The displayed square-root/cardinality corollaries and path-horizon sharpness argument are not separately exported as Lean theorems, and Python-to-Lean execution equivalence is not part of this certificate.

## Relation to the paper and prior work

The PDF references [Blåsten–Isozaki–Lassas–Lu, inverse problems for discrete heat equations and random walks](https://arxiv.org/abs/2107.00494), which studies first-passage recovery under geometric hypotheses. [Burgarth–Maruyama, indirect Hamiltonian identification](https://arxiv.org/abs/0903.0612) is related prior work on reconstruction through a restricted observed set. These establish related research context; they are not substitutes for checking the finite-horizon killed-walk formulas above. Zero forcing is a sufficient condition here, not a claim that it is necessary or identical to the paper's geometric condition. A detailed literature comparison is needed before any claim of originality.
