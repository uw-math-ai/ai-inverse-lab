# Constructive hidden-q recovery: validation results

**30/30 actual reconstructions passed. Seven named Lean component lemmas compiled and passed their axiom audits.**

This run follows the problem in actual.md and the supplied PDF. It is implementation and validation of a stated sufficient theorem, not 30 model conjectures. There were no paid model requests. Ground-truth hidden q was available only to the forward generator and evaluator, never to the inverse function.

## Result

For a zero-forcing observed set B and m hidden vertices, exact data through time 2T−1 recover min(T−1,m) hidden coordinates using a fixed forcing sequence. All hidden q are recovered once T≥m+1. Remaining coordinates are estimated by half their admissible capacity. The squared Euclidean error is bounded by one quarter of the sum of squared capacities at unrecovered vertices.

See [the theorem and proof](../../q_recovery_theorem.md) for precise hypotheses, recurrence and limitations.

| Case | Graph | T | Times supplied | Hidden remaining | Actual squared error | Bound | Result |
| ---: | --- | ---: | ---: | ---: | --- | --- | --- |
| 1 | path6 | 1 | 1–1 | 5 | 169/1024 | 521/576 | passed |
| 2 | path6 | 2 | 1–3 | 4 | 69/1024 | 421/576 | passed |
| 3 | path6 | 3 | 1–5 | 3 | 221/9216 | 107/192 | passed |
| 4 | path6 | 4 | 1–7 | 2 | 121/9216 | 221/576 | passed |
| 5 | path6 | 5 | 1–9 | 1 | 121/9216 | 121/576 | passed |
| 6 | path6 | 6 | 1–11 | 0 | 0 | 0 | passed |
| 7 | cycle6 | 1 | 1–1 | 4 | 175/1152 | 25/36 | passed |
| 8 | cycle6 | 2 | 1–3 | 3 | 125/2304 | 25/48 | passed |
| 9 | cycle6 | 3 | 1–5 | 2 | 125/2304 | 25/72 | passed |
| 10 | cycle6 | 4 | 1–7 | 1 | 25/576 | 25/144 | passed |
| 11 | cycle6 | 5 | 1–9 | 0 | 0 | 0 | passed |
| 12 | ladder6 | 1 | 1–1 | 4 | 3377/9216 | 181/288 | passed |
| 13 | ladder6 | 2 | 1–3 | 3 | 103/288 | 281/576 | passed |
| 14 | ladder6 | 3 | 1–5 | 2 | 125/576 | 25/72 | passed |
| 15 | ladder6 | 4 | 1–7 | 1 | 25/144 | 25/144 | passed |
| 16 | ladder6 | 5 | 1–9 | 0 | 0 | 0 | passed |
| 17 | star5 | 1 | 1–1 | 2 | 873/6400 | 117/400 | passed |
| 18 | star5 | 2 | 1–3 | 1 | 729/6400 | 81/400 | passed |
| 19 | star5 | 3 | 1–5 | 0 | 0 | 0 | passed |
| 20 | complete5 | 1 | 1–1 | 1 | 9/1600 | 9/100 | passed |
| 21 | complete5 | 2 | 1–3 | 0 | 0 | 0 | passed |
| 22 | weighted_path5 | 1 | 1–1 | 4 | 7997/102400 | 4979/6400 | passed |
| 23 | weighted_path5 | 2 | 1–3 | 3 | 2521/102400 | 361/640 | passed |
| 24 | weighted_path5 | 3 | 1–5 | 2 | 81/6400 | 477/1280 | passed |
| 25 | weighted_path5 | 4 | 1–7 | 1 | 81/6400 | 81/400 | passed |
| 26 | weighted_path5 | 5 | 1–9 | 0 | 0 | 0 | passed |
| 27 | branch_tree6 | 1 | 1–1 | 3 | 565/2304 | 283/576 | passed |
| 28 | branch_tree6 | 2 | 1–3 | 2 | 565/2304 | 101/288 | passed |
| 29 | branch_tree6 | 3 | 1–5 | 1 | 121/576 | 121/576 | passed |
| 30 | branch_tree6 | 4 | 1–7 | 0 | 0 | 0 | passed |

## Formal verification scope

Lean verifies renewal-recursion uniqueness, the forced-row decomposition from finite matrix recurrence and zero outside coefficients, cross-moment and diagonal recovery identities, potential extraction, and horizon arithmetic. The probabilistic first-hitting decomposition, symmetry of matrix powers, full propagation invariant, and real Euclidean error bound are proved in the accompanying mathematical note but are not yet all formalized in Lean. No full-theorem Lean score is assigned.

- [Exact inputs, reconstructions, traces and separate evaluation truth](summary.json)
- [Standalone Lean proof source](proof.lean)
- [Compiler output and per-lemma axiom audits](lean-verification.json)
