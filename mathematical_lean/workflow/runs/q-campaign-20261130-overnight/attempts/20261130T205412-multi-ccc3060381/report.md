# Mathematical research run

Run: `20261130T205412-multi-ccc3060381`
Mode: **multi** · Backend: **openrouter**
Status: **completed** · Stop reason: iteration_limit

> Lean certification applies only to the fixed formal target. Agent prose and simulator evidence require separate review.

## Benchmark

Unfold the positive-time first-hit and killed-kernel definitions at time one. This proves an identity for every vertex, with no reconstruction premise.

## Agent evaluation by iteration

Scores use separate proof and skeptic rubrics. Provisional findings are not established progress. Lean does not validate a skeptic's diagnosis.

| Iteration | Role | Score | Evidence | Change | Tokens | Seconds |
| --- | --- | ---: | --- | --- | ---: | ---: |
| 1 | Repair | 1 | provisional | baseline | 20715 | 15.491 |
| 1 | SA | 1 | provisional | baseline | 26892 | 27.497 |
| 1 | VA | unscored | provisional | baseline | 27892 | 31.794 |

## Iteration 1

### Claim

KernelDiagonalGoal: for any size N, field K, weights w, killing rates q, and vertex x, the one-step first-hit mass at x for the killed kernel equals capacity w x - q x.

### Assumptions

- Exactly the hypotheses in MathAILab.KernelDiagonalGoal: N : Nat, K : Type, [Lean.Grind.Field K], w : Matrix N K, q : Fin N → K, x : Fin N.

### Proposed proof

Fix arbitrary N, K, w, q, and x.

Let P := kernel w q. By definition of `firstHit`, we have for any kernel P and any states x, y:

- `firstHit P 0 x y = 0`,
- `firstHit P (n+1) x y =` if `n = 0` then `P x y` else a sum over intermediate states.

Specializing to `n = 0`, we obtain
$$
firstHit P 1 x y = P x y.
$$
Thus, for our killed kernel,
$$
firstHit (kernel w q) 1 x x = kernel w q\, x x.
$$

By definition of the killed kernel,
$$
kernel w q\, x y = \begin{cases}
  capacity w x - q x & \text{if } x = y, \\
  w x y & \text{otherwise.}
\end{cases}
$$
Taking y = x and using x = x, this simplifies to
$$
kernel w q\, x x = capacity w x - q x.
$$
Combining these two equalities yields
$$
firstHit (kernel w q) 1 x x = capacity w x - q x,
$$
which is exactly the desired identity.

### Lean proof body

```lean
intro N K instK w q x
simp [firstHit, kernel, capacity]
```

### Proof gaps and critique

[
  {
    "gap_id": "kernel-diagonal-namespace",
    "description": "The Lean proof body `intro N K instK w q x; simp [firstHit, kernel, capacity]` fails because `firstHit`, `kernel`, and `capacity` are unknown identifiers at that point. They are defined under the `MathAILab.HiddenQ` namespace; the final proof context only opens `MathAILab`, so these names are not in scope and the `simp` call makes no progress. This blocks kernel verification even though the underlying argument is straightforward.",
    "severity": "major",
    "scope": "finite_certificate",
    "suggested_repair": "Adjust the proof to use the correctly scoped names. For example:\n\n`theorem MathAILab.candidate : MathAILab.KernelDiagonalGoal := by\n  intro N K instK w q x\n  -- bring the HiddenQ definitions into scope\n  have := (by\n    -- either open the namespace locally\n    -- open MathAILab.HiddenQ in\n    -- or use fully qualified names\n    simp [MathAILab.HiddenQ.firstHit, MathAILab.HiddenQ.kernel, MathAILab.HiddenQ.capacity])\n  -- more simply, write directly:\n  simp [MathAILab.HiddenQ.firstHit, MathAILab.HiddenQ.kernel, MathAILab.HiddenQ.capacity]\n`\n\nThis unfolds `firstHit` at time `1` (so it reduces to the kernel) and then unfolds `kernel` on the diagonal (reducing to `capacity w x - q x`), closing the goal. Any equivalent proof that fully qualifies or appropriately opens `HiddenQ` while respecting the repository-owned statement is acceptable.",
    "obligation_id": "lean_certificate",
    "claim_excerpt": "`theorem MathAILab.candidate : MathAILab.KernelDiagonalGoal := by\n  intro N K instK w q x\n  simp [firstHit, kernel, capacity]`",
    "scope_justification": "The issue is purely about the Lean certificate: missing namespace qualification causes unknown-identifier errors and prevents the kernel from checking the proof. The mathematical statement and its assumptions are unchanged and correct, so the gap lies in the finite formal certificate rather than in the general argument or any numerical aspects.",
    "source": "skeptic",
    "assessment_status": "reported",
    "source_iteration": 1
  },
  {
    "gap_id": "verification_1_1",
    "description": "Lean did not close the fixed goal. Inspect compiler diagnostics and repair the proof.",
    "severity": "unassessed",
    "source": "verification",
    "scope": "general_proof",
    "assessment_status": "checker_finding",
    "source_iteration": 1
  }
]

### Claimed repairs

[]

### Verification

```json
{
  "engine": "lean4",
  "status": "failed",
  "target": "formal_proof",
  "scope": "Only the repository-owned Lean statement; prose and experimental modelling require review.",
  "independently_verified": false,
  "certificate_valid": false,
  "checks": [],
  "gaps": [
    "Lean did not close the fixed goal. Inspect compiler diagnostics and repair the proof."
  ],
  "summary": "Formal proof attempt failed to check; this does not refute the mathematical statement.",
  "benchmark_sha256": "f444c31cd70e182466d3ab300578118817043acfecda6847432623e9a91c40ba",
  "target_id": "q-kernel-diagonal",
  "formal_target": "MathAILab.KernelDiagonalGoal",
  "narrative_alignment": {
    "claim_text_matches": false,
    "assumptions_text_match": false,
    "semantic_equivalence": "not_assessed",
    "blocks_formal_check": false
  },
  "target_binding": "repository_owned",
  "proof_input": {
    "input_format": "text",
    "changes": [],
    "rendered_proof": "intro N K instK w q x\nsimp [firstHit, kernel, capacity]"
  },
  "source": "import Lean\n\n/- Executable specification, not a reference proof.\nWeighted positive-time first-hit masses are defined by the finite killed-kernel\nrecurrence. The goal quantifies over ordered fields, including the real-valued\ninterpretation; it does not assume reconstruction or uniqueness in a premise. -/\nnamespace MathAILab.HiddenQ\n\nabbrev Matrix (N : Nat) (K : Type) := Fin N \u2192 Fin N \u2192 K\n\ndef sum {A K : Type} [Lean.Grind.Field K] (xs : List A) (f : A \u2192 K) : K :=\n  xs.foldr (fun x acc => f x + acc) 0\n\ndef capacity {N : Nat} {K : Type} [Lean.Grind.Field K] (w : Matrix N K) (x : Fin N) : K :=\n  1 - sum (List.finRange N) (w x)\n\ndef kernel {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (q : Fin N \u2192 K) : Matrix N K :=\n  fun x y => if x = y then capacity w x - q x else w x y\n\ndef firstHit {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (P : Matrix N K) : Nat \u2192 Matrix N K\n  | 0 => fun _ _ => 0\n  | n+1 => fun x y => if n = 0 then P x y else\n      sum (List.finRange N) (fun z => if z = y then 0 else P x z * firstHit P n z y)\n\ndef boundaryMoment {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (B : List (Fin N)) (data : Nat \u2192 Matrix N K) (n : Nat) : Matrix N K :=\n  fun x y => if x \u2208 B \u2227 y \u2208 B then\n    match n with\n    | 0 => if x = y then 1 else 0\n    | k+1 => sum (List.finRange (k+1)) (fun j =>\n        data (j.val+1) x y * boundaryMoment B data (k-j.val) y y)\n    else 0\ntermination_by n\ndecreasing_by omega\n\ndef truncateData {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (B : List (Fin N)) (H : Nat) (data : Nat \u2192 Matrix N K) : Nat \u2192 Matrix N K :=\n  fun n x y => if n \u2264 H \u2227 x \u2208 B \u2227 y \u2208 B then data n x y else 0\n\ndef knownRow {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (M : Nat \u2192 Matrix N K) (u t : Fin N) : K :=\n  if u = t then M 1 u u else w u t\n\ndef crossEntry {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) (M : Nat \u2192 Matrix N K)\n    (u v : Fin N) (n : Nat) (z : Fin N) : K :=\n  (M (n+1) u z - sum C (fun t => knownRow w M u t * M n t z)) / w u v\n\ndef extendMoments {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) (M : Nat \u2192 Matrix N K)\n    (u v : Fin N) : Nat \u2192 Matrix N K := fun n x y =>\n  if x = v then\n    if y = v then\n      (crossEntry w C M u v (n+1) u -\n        sum C (fun t => knownRow w M u t * crossEntry w C M u v n t)) / w u v\n    else crossEntry w C M u v n y\n  else if y = v then crossEntry w C M u v n x else M n x y\n\ndef propagate {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) (M : Nat \u2192 Matrix N K) :\n    List (Fin N \u00d7 Fin N) \u2192 List (Fin N) \u00d7 (Nat \u2192 Matrix N K)\n  | [] => (C, M)\n  | (u,v)::rest => propagate w (v::C) (extendMoments w C M u v) rest\n\ndef validForcing {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) : List (Fin N \u00d7 Fin N) \u2192 Prop\n  | [] => \u2200 x, x \u2208 C\n  | (u,v)::rest => u \u2208 C \u2227 v \u2209 C \u2227 w u v \u2260 0 \u2227\n      (\u2200 z, z \u2209 C \u2192 z \u2260 v \u2192 w u z = 0) \u2227 validForcing w (v::C) rest\n\ndef recoveredState {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (B : List (Fin N)) (data : Nat \u2192 Matrix N K)\n    (T : Nat) (forces : List (Fin N \u00d7 Fin N)) :=\n  propagate w B (boundaryMoment B (truncateData B (2*T-1) data)) (forces.take (T-1))\n\ndef estimate {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (B : List (Fin N)) (knownQ : Fin N \u2192 K)\n    (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)) : Fin N \u2192 K :=\n  let recovered := recoveredState w B data T forces\n  fun x => if x \u2208 B then knownQ x else if x \u2208 recovered.1 then\n    capacity w x - recovered.2 1 x x else capacity w x / 2\n\ndef squaredError {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (B : List (Fin N)) (qhat q : Fin N \u2192 K) : K :=\n  sum (List.finRange N) (fun x => if x \u2208 B then 0 else (qhat x-q x)^2)\n\ndef remainingBound {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) : K :=\n  sum (List.finRange N) (fun x => if x \u2208 C then 0 else (capacity w x/2)^2)\n\nend MathAILab.HiddenQ\n\nnamespace MathAILab\nopen HiddenQ\n\n/-- Complete zero-forcing reconstruction target. There is deliberately no proof here. -/\ndef HiddenQRecoveryGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] [LE K] [LT K]\n    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]\n    (w : Matrix N K) (B : List (Fin N)) (q knownQ : Fin N \u2192 K)\n    (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    B.Nodup \u2192 B \u2260 [] \u2192\n    (\u2200 x, w x x = 0) \u2192 (\u2200 x y, w x y = w y x) \u2192\n    (\u2200 x y, 0 \u2264 w x y) \u2192 (\u2200 x, 0 \u2264 capacity w x) \u2192\n    (\u2200 x, 0 \u2264 q x \u2227 q x \u2264 capacity w x) \u2192\n    (\u2200 x, x \u2208 B \u2192 knownQ x = q x) \u2192\n    validForcing w B forces \u2192 1 \u2264 T \u2192\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 2*T-1 \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192\n      data n x y = firstHit (kernel w q) n x y) \u2192\n    let recovered := recoveredState w B data T forces\n    let qhat := estimate w B knownQ data T forces\n    (\u2200 x, x \u2208 recovered.1 \u2192 qhat x = q x) \u2227\n    squaredError B qhat q \u2264 remainingBound w recovered.1 \u2227\n    (forces.length < T \u2192 \u2200 x, qhat x = q x)\n\n\nend MathAILab\n\nnamespace MathAILab\ndef MidpointErrorGoal : Prop :=\n  \u2200 (K : Type) [Lean.Grind.Field K] [LE K] [LT K]\n    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]\n    (a b t : K), a \u2264 t \u2192 t \u2264 b \u2192 (t-(a+b)/2)^2 \u2264 ((b-a)/2)^2\nend MathAILab\n\n/- This file is concatenated after HiddenQTarget.lean by q_obligations.py.\nIt supplies definitions and proof obligations, not assumed facts or proofs.\noccupancyMoment P n is the ordinary n-step kernel P^n. It is deliberately\ndifferent from firstHit P n, which counts first positive hits/returns only. -/\nnamespace MathAILab.HiddenQ\n\ndef occupancyMoment {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (P : Matrix N K) : Nat \u2192 Matrix N K\n  | 0 => fun x y => if x = y then 1 else 0\n  | n+1 => fun x y => sum (List.finRange N) (fun z => P x z * occupancyMoment P n z y)\n\ndef MomentInvariant {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (P : Matrix N K) (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (H : Nat) : Prop :=\n  \u2200 n, n \u2264 H \u2192 \u2200 x, x \u2208 C \u2192 \u2200 y, y \u2208 C \u2192 M n x y = occupancyMoment P n x y\n\n/-- A locally valid forcing list, with no terminal spanning requirement. -/\ndef ForcingPrefix {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) : List (Fin N \u00d7 Fin N) \u2192 Prop\n  | [] => True\n  | (u,v)::rest => u \u2208 C \u2227 v \u2209 C \u2227 w u v \u2260 0 \u2227\n      (\u2200 z, z \u2209 C \u2192 z \u2260 v \u2192 w u z = 0) \u2227 ForcingPrefix w (v::C) rest\n\nend MathAILab.HiddenQ\n\nnamespace MathAILab\nopen HiddenQ\n\n-- BEGIN q-kernel-diagonal\ndef KernelDiagonalGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N \u2192 K) (x : Fin N),\n    firstHit (kernel w q) 1 x x = capacity w x - q x\n-- END q-kernel-diagonal\n\n-- BEGIN q-data-truncation\ndef DataTruncationGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (B : List (Fin N))\n    (H : Nat) (data : Nat \u2192 Matrix N K) (n : Nat) (x y : Fin N),\n    n \u2264 H \u2192 x \u2208 B \u2192 y \u2208 B \u2192 truncateData B H data n x y = data n x y\n-- END q-data-truncation\n\n-- BEGIN q-finite-sum-congr\ndef FiniteSumCongrGoal : Prop :=\n  \u2200 (A K : Type) [Lean.Grind.Field K] (xs : List A) (f g : A \u2192 K),\n    (\u2200 x, x \u2208 xs \u2192 f x = g x) \u2192 sum xs f = sum xs g\n-- END q-finite-sum-congr\n\n-- BEGIN q-finite-sum-linear\ndef FiniteSumLinearGoal : Prop :=\n  \u2200 (A K : Type) [Lean.Grind.Field K] (xs : List A) (f g : A \u2192 K) (a : K),\n    sum xs (fun x => f x + g x) = sum xs f + sum xs g \u2227\n    sum xs (fun x => a * f x) = a * sum xs f \u2227\n    sum xs (fun x => f x * a) = sum xs f * a\n-- END q-finite-sum-linear\n\n-- BEGIN q-finite-sum-swap\ndef FiniteSumSwapGoal : Prop :=\n  \u2200 (A D K : Type) [Lean.Grind.Field K] (xs : List A) (ys : List D) (f : A \u2192 D \u2192 K),\n    sum xs (fun x => sum ys (f x)) = sum ys (fun y => sum xs (fun x => f x y))\n-- END q-finite-sum-swap\n\n-- BEGIN q-finite-sum-monotone\ndef FiniteSumMonotoneGoal : Prop :=\n  \u2200 (A K : Type) [Lean.Grind.Field K] [LE K] [LT K]\n    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]\n    (xs : List A) (f g : A \u2192 K),\n    (\u2200 x, x \u2208 xs \u2192 f x \u2264 g x) \u2192 sum xs f \u2264 sum xs g\n-- END q-finite-sum-monotone\n\n-- BEGIN q-finite-sum-delta\ndef FiniteSumDeltaGoal : Prop :=\n  \u2200 (A K : Type) [DecidableEq A] [Lean.Grind.Field K]\n    (xs : List A) (x : A) (f : A \u2192 K), xs.Nodup \u2192 x \u2208 xs \u2192\n    sum xs (fun y => if y = x then f y else 0) = f x\n-- END q-finite-sum-delta\n\n-- BEGIN q-finite-sum-support\ndef FiniteSumSupportGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K]\n    (C : List (Fin N)) (v : Fin N) (f : Fin N \u2192 K),\n    C.Nodup \u2192 v \u2209 C \u2192 (\u2200 z, z \u2209 C \u2192 z \u2260 v \u2192 f z = 0) \u2192\n    sum (List.finRange N) f = sum C f + f v\n-- END q-finite-sum-support\n\n-- BEGIN q-occupancy-zero-one\ndef OccupancyZeroOneGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K) (x y : Fin N),\n    occupancyMoment P 0 x y = (if x = y then 1 else 0) \u2227 occupancyMoment P 1 x y = P x y\n-- END q-occupancy-zero-one\n\n-- BEGIN q-occupancy-right-recurrence\ndef OccupancyRightRecurrenceGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K) (n : Nat) (x y : Fin N),\n    occupancyMoment P (n+1) x y =\n      sum (List.finRange N) (fun z => occupancyMoment P n x z * P z y)\n-- END q-occupancy-right-recurrence\n\n-- BEGIN q-occupancy-symmetry\ndef OccupancySymmetryGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K),\n    (\u2200 x y, P x y = P y x) \u2192 \u2200 n x y, occupancyMoment P n x y = occupancyMoment P n y x\n-- END q-occupancy-symmetry\n\n-- BEGIN q-first-hit-renewal\ndef FirstHitRenewalGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K) (n : Nat) (x y : Fin N),\n    occupancyMoment P (n+1) x y = sum (List.finRange (n+1)) (fun j =>\n      firstHit P (j.val+1) x y * occupancyMoment P (n-j.val) y y)\n-- END q-first-hit-renewal\n\n-- BEGIN q-boundary-renewal\ndef BoundaryRenewalGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K)\n    (B : List (Fin N)) (data : Nat \u2192 Matrix N K) (H : Nat),\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 H \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192 data n x y = firstHit P n x y) \u2192\n    MomentInvariant P B (boundaryMoment B (truncateData B H data)) H\n-- END q-boundary-renewal\n\n-- BEGIN q-propagate-contains\ndef PropagateContainsGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K)\n    (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (forces : List (Fin N \u00d7 Fin N)),\n    \u2200 x, x \u2208 C \u2192 x \u2208 (propagate w C M forces).1\n-- END q-propagate-contains\n\n-- BEGIN q-forcing-prefix\ndef ForcingPrefixGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K)\n    (C : List (Fin N)) (forces : List (Fin N \u00d7 Fin N)) (k : Nat),\n    validForcing w C forces \u2192 ForcingPrefix w C (forces.take k)\n-- END q-forcing-prefix\n\n-- BEGIN q-horizon-budget\ndef HorizonBudgetGoal : Prop :=\n  \u2200 (A : Type) (forces : List A) (T : Nat), 1 \u2264 T \u2192\n    2 * (forces.take (T-1)).length + 1 \u2264 2*T-1 \u2227\n    1 \u2264 2*T-1 - 2 * (forces.take (T-1)).length\n-- END q-horizon-budget\n\n-- BEGIN q-cross-recovery\ndef CrossRecoveryGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N \u2192 K)\n    (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (H : Nat) (u v : Fin N),\n    C.Nodup \u2192 u \u2208 C \u2192 v \u2209 C \u2192 w u v \u2260 0 \u2192\n    (\u2200 z, z \u2209 C \u2192 z \u2260 v \u2192 w u z = 0) \u2192\n    MomentInvariant (kernel w q) C M H \u2192\n    \u2200 n, n+1 \u2264 H \u2192 \u2200 z, z \u2208 C \u2192\n      crossEntry w C M u v n z = occupancyMoment (kernel w q) n v z\n-- END q-cross-recovery\n\n-- BEGIN q-single-forcing-step\ndef SingleForcingStepGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N \u2192 K)\n    (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (H : Nat) (u v : Fin N),\n    C.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192\n    u \u2208 C \u2192 v \u2209 C \u2192 w u v \u2260 0 \u2192\n    (\u2200 z, z \u2209 C \u2192 z \u2260 v \u2192 w u z = 0) \u2192 2 \u2264 H \u2192\n    MomentInvariant (kernel w q) C M H \u2192\n    (v::C).Nodup \u2227 MomentInvariant (kernel w q) (v::C) (extendMoments w C M u v) (H-2)\n-- END q-single-forcing-step\n\n-- BEGIN q-propagation-invariant\ndef PropagationInvariantGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N \u2192 K)\n    (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (H : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    C.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192 ForcingPrefix w C forces \u2192\n    2 * forces.length \u2264 H \u2192 MomentInvariant (kernel w q) C M H \u2192\n    let result := propagate w C M forces\n    result.1.Nodup \u2227 (\u2200 x, x \u2208 C \u2192 x \u2208 result.1) \u2227\n      MomentInvariant (kernel w q) result.1 result.2 (H - 2 * forces.length)\n-- END q-propagation-invariant\n\n-- BEGIN q-recovered-moment-invariant\ndef RecoveredMomentInvariantGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N \u2192 K)\n    (B : List (Fin N)) (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    B.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192 validForcing w B forces \u2192 1 \u2264 T \u2192\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 2*T-1 \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192 data n x y = firstHit (kernel w q) n x y) \u2192\n    let result := recoveredState w B data T forces\n    (\u2200 x, x \u2208 B \u2192 x \u2208 result.1) \u2227\n      MomentInvariant (kernel w q) result.1 result.2 (2*T-1 - 2*(forces.take (T-1)).length) \u2227\n      (\u2200 x, x \u2208 result.1 \u2192 result.2 1 x x = capacity w x - q x)\n-- END q-recovered-moment-invariant\n\n-- BEGIN q-recovered-reconstruction\ndef RecoveredReconstructionGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q knownQ : Fin N \u2192 K)\n    (B : List (Fin N)) (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    B.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192 validForcing w B forces \u2192 1 \u2264 T \u2192\n    (\u2200 x, x \u2208 B \u2192 knownQ x = q x) \u2192\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 2*T-1 \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192 data n x y = firstHit (kernel w q) n x y) \u2192\n    \u2200 x, x \u2208 (recoveredState w B data T forces).1 \u2192 estimate w B knownQ data T forces x = q x\n-- END q-recovered-reconstruction\n\n-- BEGIN q-summed-midpoint-bound\ndef SummedMidpointBoundGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] [LE K] [LT K]\n    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]\n    (w : Matrix N K) (B C : List (Fin N)) (qhat q : Fin N \u2192 K),\n    (\u2200 x, x \u2208 B \u2192 x \u2208 C) \u2192 (\u2200 x, 0 \u2264 q x \u2227 q x \u2264 capacity w x) \u2192\n    (\u2200 x, x \u2208 C \u2192 qhat x = q x) \u2192 (\u2200 x, x \u2209 C \u2192 qhat x = capacity w x / 2) \u2192\n    squaredError B qhat q \u2264 remainingBound w C\n-- END q-summed-midpoint-bound\n\n-- BEGIN q-recovered-error-bound\ndef RecoveredErrorBoundGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] [LE K] [LT K]\n    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]\n    (w : Matrix N K) (q knownQ : Fin N \u2192 K) (B : List (Fin N))\n    (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    B.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192 validForcing w B forces \u2192 1 \u2264 T \u2192\n    (\u2200 x, 0 \u2264 q x \u2227 q x \u2264 capacity w x) \u2192 (\u2200 x, x \u2208 B \u2192 knownQ x = q x) \u2192\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 2*T-1 \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192 data n x y = firstHit (kernel w q) n x y) \u2192\n    squaredError B (estimate w B knownQ data T forces) q \u2264 remainingBound w (recoveredState w B data T forces).1\n-- END q-recovered-error-bound\n\n-- BEGIN q-forcing-coverage\ndef ForcingCoverageGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K)\n    (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (forces : List (Fin N \u00d7 Fin N)),\n    validForcing w C forces \u2192 \u2200 x, x \u2208 (propagate w C M forces).1\n-- END q-forcing-coverage\n\n-- BEGIN q-full-recovery\ndef FullRecoveryGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q knownQ : Fin N \u2192 K)\n    (B : List (Fin N)) (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    B.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192 validForcing w B forces \u2192 1 \u2264 T \u2192\n    (\u2200 x, x \u2208 B \u2192 knownQ x = q x) \u2192\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 2*T-1 \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192 data n x y = firstHit (kernel w q) n x y) \u2192\n    forces.length < T \u2192 \u2200 x, estimate w B knownQ data T forces x = q x\n-- END q-full-recovery\n\nend MathAILab\n\nopen MathAILab\nset_option maxHeartbeats 200000\nset_option maxRecDepth 512\ntheorem MathAILab.candidate : MathAILab.KernelDiagonalGoal := by\n  intro N K instK w q x\n  simp [firstHit, kernel, capacity]\n\n#print axioms MathAILab.candidate\n",
  "source_sha256": "390ad08d0a04a54c8d429614b9925db0c9b36ddf4f8dcf47d48b0f22ba9f4024",
  "toolchain": {
    "engine": "lean4",
    "required_version": "4.35.0",
    "available": true,
    "executable": "C:\\Users\\kevin\\.elan\\toolchains\\leanprover--lean4---v4.35.0\\bin\\lean.exe",
    "version": "Lean (version 4.35.0, x86_64-w64-windows-gnu, commit eb6cafb7290e8bd5f2937522d8d804f58f02bafc, Release)",
    "reason": null
  },
  "compiler": {
    "return_code": 1,
    "timed_out": false,
    "output_truncated": false,
    "output": "{\"caption\":\"\",\"data\":\"Unknown identifier `firstHit`\",\"endPos\":{\"column\":16,\"line\":367},\"fileName\":\"Candidate.lean\",\"isSilent\":false,\"keepFullRange\":false,\"kind\":\"lean.unknownIdentifier._namedError\",\"pos\":{\"column\":8,\"line\":367},\"severity\":\"error\"}\n{\"caption\":\"\",\"data\":\"Unknown identifier `kernel`\",\"endPos\":{\"column\":24,\"line\":367},\"fileName\":\"Candidate.lean\",\"isSilent\":false,\"keepFullRange\":false,\"kind\":\"lean.unknownIdentifier._namedError\",\"pos\":{\"column\":18,\"line\":367},\"severity\":\"error\"}\n{\"caption\":\"\",\"data\":\"Unknown identifier `capacity`\",\"endPos\":{\"column\":34,\"line\":367},\"fileName\":\"Candidate.lean\",\"isSilent\":false,\"keepFullRange\":false,\"kind\":\"lean.unknownIdentifier._namedError\",\"pos\":{\"column\":26,\"line\":367},\"severity\":\"error\"}\n{\"caption\":\"\",\"data\":\"`simp` made no progress\",\"endPos\":{\"column\":35,\"line\":367},\"fileName\":\"Candidate.lean\",\"isSilent\":false,\"keepFullRange\":false,\"kind\":\"[anonymous]\",\"pos\":{\"column\":2,\"line\":367},\"severity\":\"error\"}\n{\"caption\":\"\",\"data\":\"'MathAILab.candidate' depends on axioms: [sorryAx]\",\"endPos\":{\"column\":6,\"line\":369},\"fileName\":\"Candidate.lean\",\"isSilent\":false,\"keepFullRange\":false,\"kind\":\"[anonymous]\",\"pos\":{\"column\":0,\"line\":369},\"severity\":\"information\"}\n",
    "elapsed_seconds": 1.2906
  },
  "repair_feedback": {
    "category": "proof_obligation",
    "proof_line": 2,
    "failing_step": "simp [firstHit, kernel, capacity]",
    "enclosing_obligation": null,
    "goal": null,
    "local_context": "Unknown identifier `firstHit`",
    "message": "Unknown identifier `firstHit`",
    "suggested_lemmas": [],
    "next_action": "Repair this exact step or supply the missing hypothesis; rerun the fixed target.",
    "evidence": "Compiler diagnostic"
  }
}
```

**Score: 1 (provisional).** Proof attempt recorded; its correctness is not independently established.

### Repair evaluation

Proof attempt recorded; its correctness is not independently established.

```json
{
  "target_preserved": null,
  "assumptions_preserved": null,
  "prose_proof_submitted": true,
  "lean_proof_submitted": true,
  "proof_changed": null,
  "repair_links": [],
  "claim_text_matches": false,
  "assumptions_text_match": false
}
```

### SA evaluation

Critique recorded. Lean's result does not establish whether these diagnoses are correct.

```json
{
  "target_check_correct": null,
  "assumptions_check_correct": null,
  "reported_gap_count": 1,
  "actionable_gap_count": 1,
  "confirmed_gap_ids": [],
  "dismissed_gap_ids": [],
  "unreviewed_gap_ids": [
    "kernel-diagonal-namespace"
  ],
  "reviewed_precision": null,
  "claim_text_matches": false,
  "assumptions_text_match": false,
  "narrative_equivalence": "not_assessed",
  "testable_findings": 0
}
```

### VA evaluation

The adviser saw the checker result. This is unreviewed advice, not a blind verification prediction or proof score.

```json
{
  "predicted_status": "verified",
  "checker_status": "failed",
  "prediction_correct": null,
  "abstained": false,
  "diagnosis_validated": false,
  "saw_checker_result": true
}
```

### Review routing

SA and VA receive the executed Lean results.

## Usage

```json
{
  "input_tokens": 70493,
  "output_tokens": 5006,
  "total_tokens": 75499,
  "metadata_missing_calls": 0
}
```

Prompts, raw model responses, simulator results, and errors are in `events.jsonl`. Iteration snapshots are in `iterations.jsonl`. Self-contained agent training records are in `agent_evaluations.jsonl`. Independent reviews are stored separately.
