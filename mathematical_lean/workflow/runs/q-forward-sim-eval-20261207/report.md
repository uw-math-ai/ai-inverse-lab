# Zero-forcing hidden-q recovery: evaluation on forward-simulation data

Date: 2026-12-07. Evaluated with the project's Python 3.14 environment and Lean 4.35.0.
Files in this folder:

- `evaluate_forward_sim.py`: runs every experiment below; re-run from the project directory with
  `.venv\Scripts\python.exe workflow\runs\q-forward-sim-eval-20261207\evaluate_forward_sim.py`
  (fixed seeds, about 20 s, reproduces the same numbers).
- `forward-sim-data.json`: the forward-simulation data itself. Per graph: kernel, true killing
  probabilities, exact first-passage tensor `r_exact[t][source][target]`, and for each Monte Carlo
  run its N, seed, hit `counts`, killed and censored counts. Also the exact path data for the
  depth-scaling study.
- `results.json`: reconstructions and errors for every case above.
- `sensitivity_complex_step.json`: noise amplification by complex-step derivatives. Use these
  values; the finite-difference amplification in `results.json` is inaccurate for paths with
  m ≥ 7.
- `cramer_rao.py`: the information bound.
- `lean-full-check.json`: the clean Lean rebuild and axiom audit.

## What was checked

1. **Mathematics.** The renewal identity, the forcing-step identities and the horizon count in
   `q_recovery_theorem.md` were re-derived by hand; the Lean specification `firstHit` in
   `HiddenQTarget.lean` matches recursion (1.10) of the PDF, including the first-return case.
2. **Lean.** `python -m workflow.check_hidden_q --require-full` rebuilt all seven modules from a
   clean temporary directory in 17 s: `full_theorem_verified: true`, axioms
   `propext, Classical.choice, Quot.sound` only, no Mathlib dependency, no `sorry`.
   The 30-case rational validation and the five unit tests also pass (an earlier failure was a
   30-second Lean cold-start timeout, not a proof failure).
3. **Forward-simulation data.** The two graphs in `forwardSimulation` (transcribed from
   arXiv:2603.20710, Figs. 1 and 4) were driven with non-zero potentials, with exact first-passage
   tensors and Monte Carlo tensors at 10^4 to 5×10^6 walks per ordered pair.
4. **Statistical limit.** A Cramér–Rao bound for the same data, to separate the algorithm's
   conditioning from the problem's.

The evaluation used an independent float re-implementation of `recover` (same recurrences, no
exact-equality consistency checks) generalised to reversible kernels `μ_x K_xy = μ_y K_yx`. The
generalisation only changes the symmetry step to `M_n(z,v) = (μ_v/μ_z) M_n(v,z)`; it was needed
because `paper9` uses `μ = degree`, which the project's `recover` rejects as non-symmetric.

## Test configurations

| | paper8 (2×4 ladder) | paper9 (3×3 grid) |
| --- | --- | --- |
| Edge weight, masses, step | w = 0.25, μ = 1, dt = 1 | w = 1, μ = deg, dt = 0.8 |
| Observed B / hidden | {1,2,3} / {0,4,5,6,7}, m = 5 | {0,1,2} / {3,…,8}, m = 6 |
| Forcing sequence | 2→6, 3→7, 6→5, 1→0, 0→4 | 0→3, 1→4, 2→5, 3→6, 4→7, 5→8 |
| Minimal horizon | T = 6 (times 1..11) | T = 7 (times 1..13) |
| True hidden killing prob. | 0:0.10 4:0.15 5:0.25 6:0.02 7:0.08 | 3:0 4:0.12 5:0.20 6:0.016 7:0.064 8:0.096 |

## Results on exact forward data

Maximum error over hidden vertices: **2.6×10⁻¹⁵** (paper8), **2.9×10⁻¹⁵** (paper9), 0.5 ms each.
The exact-rational solver recovers endpoint-observed paths with up to m = 8 hidden vertices exactly
in under 5 ms.

Partial horizons (midpoint estimate on unrecovered vertices), squared ℓ² error vs the bound:

| T | paper8 recovered | sq. error | bound | paper9 recovered | sq. error | bound |
| ---: | --- | ---: | ---: | --- | ---: | ---: |
| 1 | – | 8.8e-2 | 2.19e-1 | – | 2.88e-2 | 6.0e-2 |
| 2 | 6 | 7.7e-2 | 2.03e-1 | 3 | 1.88e-2 | 5.0e-2 |
| 3 | 6,7 | 4.8e-2 | 1.41e-1 | 3,4 | 1.84e-2 | 4.0e-2 |
| 4 | 5,6,7 | 3.3e-2 | 1.25e-1 | 3,4,5 | 8.4e-3 | 3.0e-2 |
| 5 | 0,5,6,7 | 1.0e-2 | 6.3e-2 | 3,4,5,6 | 1.3e-3 | 2.0e-2 |
| 6 | all | 8e-30 | 0 | 3..7 | 1.6e-5 | 1.0e-2 |
| 7 | | | | all | 9e-30 | 0 |

The bound holds in every case, as the theorem states. Before the threshold it is the a-priori box
bound and uses no data for the unrecovered vertices.

## Results on Monte Carlo forward data

RMS ℓ² error over seeds (N = walks per ordered pair in B×B; paper8: 5 seeds, 1 seed at 5×10⁶;
paper9: 3 seeds). "Linear" is the first-order prediction `‖J Σ Jᵀ‖^{1/2}/√N` from the exact
Jacobian of the reconstruction map (complex-step), with multinomial data covariance.

| Graph | N | observed ℓ² error | linear prediction | worst vertex (true value) |
| --- | ---: | ---: | ---: | --- |
| paper8 | 10⁴ | 52 | 18 | 4: 52 (0.15) |
| paper8 | 10⁵ | 8.2 | 5.7 | 4: 8.2 |
| paper8 | 10⁶ | 2.7 | 1.8 | 4: 2.7 |
| paper8 | 5×10⁶ | 0.95 | 0.81 | 4: 0.95; others ≤ 0.011 |
| paper9 | 10⁵ | 0.23 | 0.28 | 7: 0.22 (0.064) |
| paper9 | 10⁶ | 0.056 | 0.089 | 7: 0.043; 6: 0.034 (0.016) |

Per-vertex noise amplification (error × √N), algorithm vs Cramér–Rao bound at the same horizon:

| paper8 vertex | 0 | 4 | 5 | 6 | 7 | ℓ² |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| algorithm | 81 | 1801 | 70 | 4.2 | 3.3 | 1804 |
| CRB, times 1..11 | 2.9 | 4.0 | 3.3 | 1.5 | 0.8 | 6.2 |
| CRB, times 1..51 | 2.7 | 2.8 | 3.2 | 1.3 | 0.5 | 5.2 |

| paper9 vertex | 3 | 4 | 5 | 6 | 7 | 8 | ℓ² |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| algorithm | 2.2 | 4.2 | 1.6 | 22.5 | 84 | 19.8 | 89 |
| CRB, times 1..13 | 1.1 | 1.4 | 0.9 | 5.8 | 7.7 | 6.2 | 11.6 |

Walks per pair needed for ℓ² error 0.01: paper8 ≈ 3×10¹⁰ (algorithm) vs ≈ 3×10⁵ (CRB);
paper9 ≈ 8×10⁷ (algorithm) vs ≈ 1.3×10⁶ (CRB).

## Depth scaling (endpoint-observed path, w = 0.25, hidden killing 0.1)

Amplification of the deepest vertex's error, × √N:

| m hidden | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| algorithm, times 1..2m+1 | 35 | 629 | 1.3e4 | 2.8e5 | 6.5e6 | 1.5e8 | 3.6e9 | 8.7e10 | 2.1e12 | 5.3e13 |
| CRB, times 1..2m+1 | 30 | 436 | 7.2e3 | 1.3e5 | 2.4e6 | n/a | n/a | | | |
| CRB, times 1..201 | 1.3 | 4.4 | 16 | 60 | 239 | 985 | 4.2e3 | | | |

Growth is ×18–25 per forcing step, consistent with the two divisions by a = w = 0.25 per step
(1/a² = 16) plus cancellation. With w = 0.45 the factor drops to ≈ ×5.5 per step. At the minimal
horizon the problem itself is almost as ill-conditioned as the algorithm (CRB within a factor 2–3);
with longer horizons the information bound improves by orders of magnitude, which the algorithm
cannot use because it consumes exactly 2 orders of moments per forcing step and ignores the rest.
Float round-off on exact data grows from 1e-14 (m = 2) to 8e-7 (m = 8); the rational solver has no
round-off. CRB entries marked n/a had Fisher condition numbers beyond double precision.

## Assessment

- **Exact-data theorem: correct.** The algorithm is a genuine finite-data uniqueness and
  reconstruction result under the zero-forcing hypothesis, with the sharp threshold T = m+1 on
  paths. The Lean certificate covers the finite-kernel statement over any ordered field.
- **Error bound in T: valid but weak.** It is a step function that reaches zero at T = m+1 and is
  the trivial box bound before that. It is not a statistical or stability statement.
- **Noisy/simulated data: not usable as is.** Error amplification is exponential in forcing depth.
  On the ladder, 5×10⁶ walks per pair still leave the fifth-forced vertex with error ≈ 1 on a
  true value of 0.15; on the grid, 10⁶ walks give ≈ 50% relative error on the deepest vertices.
  The information is in the data (CRB), so a maximum-likelihood or least-squares estimator seeded
  by this reconstruction, using all available times, is the natural next algorithm.
- **Related work.** arXiv:2603.20710 (Gao, Li, Yang 2026) reconstructs the vertex centrality μ
  rather than q from the same data on the same two graphs, by boundary control with T ≥ |X|
  and 10⁶ walks per pair, reporting 0.5% (ladder) and 4.6% (grid) relative error with
  rank-revealing regularisation. Blåsten–Isozaki–Lassas–Lu (SIAM J. Discrete Math. 2023) prove
  uniqueness under the Two-Points Condition. Zero forcing is a different, graph-checkable
  sufficient condition; novelty was not assessed.

## Formalisation status and remaining work

Proved in Lean (1,508 lines, 51 theorem declarations, 17 s clean rebuild): renewal, boundary
moments, forcing step with two-order horizon loss, propagation, reconstruction, squared-error
bound, full recovery at T > m. The 2026-12-07 agent campaign re-derived the six recovery/assembly
proofs in 20 iterations and 35 GPT-5.1 calls given 41 supplied foundational theorems; the earlier
30-iteration campaign without that library verified 5 lemmas and no main theorem.

Not formalised: instantiation at ℝ and the square-root corollary (needs Mathlib; small), the
probability-space meaning of `firstHit` (needs a discrete Markov-chain first-passage development;
substantial), Python-to-Lean equivalence (moderate), and any noisy-data stability theorem (the
mathematics does not exist yet for this algorithm beyond the exponential linear bound above).
