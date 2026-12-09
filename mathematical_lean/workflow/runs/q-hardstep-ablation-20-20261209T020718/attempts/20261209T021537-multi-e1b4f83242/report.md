# Mathematical research run

Run: `20261209T021537-multi-e1b4f83242`
Mode: **multi** · Backend: **openrouter**
Status: **completed** · Stop reason: iteration_limit

> Lean certification applies only to the fixed formal target. Agent prose and simulator evidence require separate review.

## Benchmark

Prove the renewal convolution: the ordinary moment of order n+1 is the sum of first-hit masses at positive times times ordinary return moments. The zero ordinary moment is a delta, while firstHit at zero is zero.

## Agent evaluation by iteration

Scores use separate proof and skeptic rubrics. Provisional findings are not established progress. Lean does not validate a skeptic's diagnosis.

| Iteration | Role | Score | Evidence | Change | Tokens | Seconds |
| --- | --- | ---: | --- | --- | ---: | ---: |
| 1 | Repair | 1 | provisional | baseline | 57671 | 192.073 |
| 1 | SA | 1 | provisional | baseline | 39566 | 27.149 |
| 1 | VA | unscored | provisional | baseline | 32843 | 14.051 |

## Iteration 1

### Claim

MathAILab.FirstHitRenewalGoal: for any finite kernel P, the (n+1)-step occupancy moment from x to y equals the sum over positive first-hit times of y of the first-hit mass times the return moment at y.

### Assumptions

- Exactly the hypotheses and definitions in MathAILab.FirstHitRenewalGoal: finite type N, field K with [Lean.Grind.Field K], matrix kernel P : Matrix N K, firstHit and occupancyMoment as defined in the prompt.
- No symmetry, stochasticity, or positivity is assumed beyond what is built into the definitions of firstHit and occupancyMoment.

### Proposed proof

Fix N, K, [Lean.Grind.Field K], a kernel P : Matrix N K, an integer n ≥ 0 and states x,y : Fin N.

Define
$$
G_n(x,y) := \sum_{j=0}^n \operatorname{firstHit} P (j+1)\, x y\,\operatorname{occupancyMoment} P (n-j)\, y y.
$$
The desired renewal identity is
$$
\operatorname{occupancyMoment} P (n+1)\, x y = G_n(x,y)
$$
for all n,x,y.

A natural proof strategy is induction on n.

For the base case n=0, the left-hand side is the one-step occupancy, and by the supplied lemma `occupancy_one` it reduces to
$$
\operatorname{occupancyMoment} P 1\, x y = P x y.
$$
On the right-hand side, the sum has only one index j=0; using the definitions of `firstHit` at time 1 and of `occupancyMoment` at time 0 we have
$$
\operatorname{firstHit} P 1\, x y = P x y,\qquad
\operatorname{occupancyMoment} P 0\, y y = 1,
$$
so informally the right-hand side reduces to the constant `P x y` multiplied by the total mass of `List.finRange 1`, i.e. just `P x y`. Making this reduction precise in Lean requires treating the finite sum over `Fin 1` explicitly.

For the inductive step, assume that for some n ≥ 0 and all x',y' we have
$$
\operatorname{occupancyMoment} P (n+1)\, x' y' = G_n(x',y').
$$
Using the supplied right-recursion for occupancy,
$$
\operatorname{occupancyMoment} P (n+2)\, x y = \sum_z \operatorname{occupancyMoment} P (n+1)\, x z\, P z y,
$$
we can substitute the induction hypothesis for `occupancyMoment P (n+1) x z` inside this sum, then reorganize the resulting double sum using finite-sum linearity and a sum-swap lemma. The recursion defining `firstHit` allows identification of the inner sums in z with suitable linear combinations of first-hit terms, and the induction hypothesis specialized at (y,y) treats the return factors. This yields the renewal identity at n+1.

The Lean certificate below sets up this induction, uses `occupancy_one` for the base case, and `occupancy_right` for the recurrence in the inductive step, but leaves the core finite-sum manipulations and the explicit evaluation of the n=0 right-hand side unresolved.

### Lean proof body

```lean
intro N K inst P n x y
induction n generalizing x y with
| zero =>


  have hL : occupancyMoment P 1 x y = P x y := by
    simpa using (occupancy_one (P := P) (x := x) (y := y))


  simp [hL]
| succ n ih =>



  have hL :
      occupancyMoment P (n + 2) x y =
        sum (List.finRange N) (fun z => occupancyMoment P (n + 1) x z * P z y) := by
    simpa using (occupancy_right (P := P) (n := n + 1) x y)




  simp [hL]
```

### Proof gaps and critique

[
  {
    "gap_id": "base_case_unsolved",
    "description": "In the `case zero` branch, after introducing `hL : occupancyMoment P 1 x y = P x y`, the tactic `simp [hL]` is used, but Lean reports an unsolved goal:\n`\u22a2 P x y = sum (List.finRange 1) fun j => firstHit P 1 x y * occupancyMoment P 0 y y`.\nThe proof never (1) unfolds `firstHit P 1` to `P x y`, (2) unfolds `occupancyMoment P 0 y y` to `1`, or (3) evaluates the finite sum over `List.finRange 1` to reduce the right-hand side to `P x y`. Thus the base case of the induction is left incomplete.",
    "severity": "fatal",
    "scope": "finite_certificate",
    "suggested_repair": "In `case zero`, explicitly compute both sides.\n\nConcrete steps:\n1. Use the supplied lemma `occupancy_one` (or `occupancy_zero_one`) to rewrite the goal\u2019s left-hand side to `P x y`:\n   `have hL : occupancyMoment P 1 x y = P x y := by simpa using occupancy_one (P := P) (x := x) (y := y)`\n   and then rewrite the goal with `hL`.\n2. Unfold `firstHit` at time `1`:\n   `simp [firstHit]` reduces `firstHit P 1 x y` to `P x y` (since the branch `n = 0` is taken).\n3. Unfold `occupancyMoment P 0 y y` directly by its definition or via `occupancy_zero_one` to obtain `1`.\n4. Evaluate the sum over `List.finRange 1`. Using `List.finRange_succ` for `1 = 0 + 1` and the fold definition of `sum`, show that\n   `sum (List.finRange 1) (fun j => firstHit P 1 x y * occupancyMoment P 0 y y)`\n   reduces to a single term equal to `firstHit P 1 x y * 1 = P x y`.\n   This can be done with a small sequence like:\n   `simp [sum, List.finRange_succ, List.foldr_cons, List.foldr_nil, firstHit, occupancyMoment]`.\n5. After these simplifications, both sides become definitionally `P x y`, and `rfl` or `simp` will close the goal.\n\nThis makes the base case fully explicit and avoids leaving the singleton finite sum unevaluated.",
    "obligation_id": "finite_horizon",
    "claim_excerpt": "case zero\nN : Nat\nK : Type\ninst : Lean.Grind.Field K\nP : Matrix N K\nx y : Fin N\nhL : occupancyMoment P 1 x y = P x y\n\u22a2 P x y = sum (List.finRange 1) fun j => firstHit P 1 x y * occupancyMoment P 0 y y",
    "scope_justification": "The issue is purely local to the base-case branch of the induction: the theorem statement and assumptions are unchanged, but the proof omits straightforward unfold-and-simplify steps for the time-0 and time-1 definitions and a trivial finite sum.",
    "source": "skeptic",
    "assessment_status": "reported",
    "source_iteration": 1
  },
  {
    "gap_id": "inductive_step_unsolved",
    "description": "In the `case succ` branch, the proof introduces a helper equality `hL` via `occupancy_right`:\n`hL : occupancyMoment P (n + 2) x y = sum (List.finRange N) (fun z => occupancyMoment P (n + 1) x z * P z y)`.\nIt then uses `simp [hL]`, but Lean reports the remaining goal:\n`\u22a2 (sum (List.finRange N) fun z => occupancyMoment P (n + 1) x z * P z y) =\n    sum (List.finRange (n + 1 + 1)) fun j => firstHit P (\u2191j + 1) x y * occupancyMoment P (n + 1 - \u2191j) y y`.\nThe induction hypothesis `ih` and the definition of `firstHit` are never applied. No finite-sum swapping or factorization is performed, so the core renewal algebra is missing and the inductive step remains unproved.",
    "severity": "fatal",
    "scope": "finite_certificate",
    "suggested_repair": "In `case succ`, you need to explicitly carry out the renewal algebra sketched in the prose.\n\nA workable strategy, step by step:\n1. Start from `hL` and rewrite the goal\u2019s left-hand side:\n   `simp [hL]` (or `rw [hL]`) so that the LHS is the sum over `z` of `occupancyMoment P (n+1) x z * P z y`.\n2. Use the induction hypothesis inside that sum. The IH is:\n   `ih : \u2200 x y, occupancyMoment P (n+1) x y = sum (List.finRange (n+1)) (fun j => firstHit P (j.val+1) x y * occupancyMoment P (n-j.val) y y)`.\n   Apply it pointwise with `x := x` and `y := z`:\n   `have ihxz : occupancyMoment P (n+1) x z = sum (List.finRange (n+1)) (fun j => firstHit P (j.val+1) x z * occupancyMoment P (n-j.val) z z) := ih x z`.\n   Then rewrite inside the outer sum:\n   `have := sum_congr (xs := List.finRange N) (f := _) (g := _) ...` using the supplied `FiniteSumCongrGoal` or `HiddenQProof.sum_congr` to replace `occupancyMoment P (n+1) x z` with the right-hand expression.\n3. After substitution, you obtain a double sum over `z : Fin N` and `j : Fin (n+1)`. Use the supplied sum-swap lemma (`FiniteSumSwapGoal` / `sum_swap`) and linearity (`FiniteSumLinearGoal` / `sum_add`, `sum_mul_left`, `sum_mul_right`) to interchange the order of summation and factor out the factor `occupancyMoment P (n-j.val) y y` that does not depend on `z`.\n4. For each fixed `j`, analyze the inner sum over `z`:\n   `S_j := sum (List.finRange N) (fun z => P x z * firstHit P (j.val+1) z y)`.\n   Unfold `firstHit` at `j.val+2`:\n   `firstHit P (j.val+2) x y = sum (List.finRange N) (fun z => if z = y then 0 else P x z * firstHit P (j.val+1) z y)`.\n   Split `S_j` into the `z = y` and `z \u2260 y` contributions using a support-splitting lemma (`FiniteSumSupportGoal` / `sum_support_split`) or an explicit `by_cases h : z = y`. Show that\n   `S_j = firstHit P (j.val+2) x y + P x y * firstHit P (j.val+1) y y`.\n5. Substitute this identity back into the swapped sum. You will get two pieces: one involving `firstHit P (j.val+2) x y` and one involving `P x y * firstHit P (j.val+1) y y`.\n6. Use the induction hypothesis specialized at `(y,y)` to rewrite\n   `occupancyMoment P (n+1) y y` as a sum over `j` of `firstHit P (j.val+1) y y * occupancyMoment P (n-j.val) y y`. This will match exactly the extra terms coming from `P x y * firstHit P (j.val+1) y y` and allow you to combine them into the `j = 0` term of the desired renewal sum at level `n+1`.\n7. Finally, handle the minor index shift between `Fin (n+1)` and `Fin (n+2)` so that the RHS is expressed as `sum (List.finRange (n+2)) ...` as in the goal. The lemmas `List.finRange_succ` or `List.finRange_succ_last` plus another `sum_cons`/`sum_append` reasoning can handle this.\n\nAll of these steps can be implemented using only the supplied list and sum lemmas and the definitions of `firstHit` and `occupancyMoment`. The key is to systematically use `FiniteSumCongrGoal`, `FiniteSumLinearGoal`, and `FiniteSumSwapGoal` instead of a single `simp` call.",
    "obligation_id": "finite_horizon",
    "claim_excerpt": "case succ\nN : Nat\nK : Type\ninst : Lean.Grind.Field K\nP : Matrix N K\nn : Nat\nih :\n  \u2200 (x y : Fin N),\n    occupancyMoment P (n + 1) x y =\n      sum (List.finRange (n + 1)) fun j => firstHit P (\u2191j + 1) x y * occupancyMoment P (n - \u2191j) y y\nx y : Fin N\nhL : occupancyMoment P (n + 2) x y = sum (List.finRange N) fun z => occupancyMoment P (n + 1) x z * P z y\n\u22a2 (sum (List.finRange N) fun z => occupancyMoment P (n + 1) x z * P z y) =\n    sum (List.finRange (n + 1 + 1)) fun j => firstHit P (\u2191j + 1) x y * occupancyMoment P (n + 1 - \u2191j) y y",
    "scope_justification": "This gap is entirely within the inductive step of the fixed renewal theorem. No change to the statement or assumptions is proposed; the missing work is the algebraic manipulation of nested finite sums and the explicit use of the `firstHit` recursion and the induction hypothesis.",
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
  },
  {
    "gap_id": "author_1_1",
    "description": "Base case n = 0: After rewriting the left-hand side with `occupancy_one`, the goal reduces to proving that the sum over `List.finRange 1` of the function `j \u21a6 firstHit P (j.val+1) x y * occupancyMoment P (0-j.val) y y` equals `P x y`. Informally, for `j : Fin 1` we have `j.val = 0`, so the integrand is the constant `firstHit P 1 x y * occupancyMoment P 0 y y = P x y`, and the sum over a singleton list is that constant. Formally, this requires (i) simplifying `firstHit P 1` and `occupancyMoment P 0`, and (ii) evaluating the finite sum over `List.finRange 1` using the provided list and sum lemmas. That evaluation of the right-hand side is not yet implemented in Lean.",
    "severity": "unassessed",
    "source": "author",
    "scope": "general_proof",
    "assessment_status": "self_reported",
    "source_iteration": 1
  },
  {
    "gap_id": "author_1_2",
    "description": "Inductive step: Starting from the recurrence `occupancyMoment P (n+2) x y = \u2211_z occupancyMoment P (n+1) x z * P z y` and the induction hypothesis, the proof needs to (i) apply the induction hypothesis inside the outer sum over z, (ii) use the finite-sum linearity and swap lemmas to change the order of summation and factor out the return terms `occupancyMoment P (n-j) y y`, and (iii) unfold the recursive definition of `firstHit` to identify inner sums over z with expressions involving `firstHit P (j+2) x y` and `P x y * firstHit P (j+1) y y`. These algebraic steps, plus a small index reparametrization in j, are outlined in the prose but not yet encoded in the Lean script, so the `succ` case remains an open goal.",
    "severity": "unassessed",
    "source": "author",
    "scope": "general_proof",
    "assessment_status": "self_reported",
    "source_iteration": 1
  }
]

### Claimed repairs

[
  {
    "gap_id": "base_case_unsolved_new",
    "change": "In the base case of the induction, instead of unfolding `occupancyMoment` directly, rewrite the left-hand side using the supplied lemma `occupancy_one` so that it becomes `P x y`. This simplifies the goal to showing that the single-term renewal sum at horizon 1 also evaluates to `P x y`. The remaining difficulty is to formalize in Lean that the sum over `List.finRange 1` of the (conceptually constant) integrand indeed collapses to this value, given the `Fin` indexing and the presence of `0 - j.val` in the time-0 occupancy factor."
  },
  {
    "gap_id": "inductive_step_structure",
    "change": "In the inductive step, rewrite `occupancyMoment P (n+2) x y` using the supplied right-recursion lemma `occupancy_right` instead of expanding the definition of `occupancyMoment` by hand. This produces a single sum over z with integrand `occupancyMoment P (n+1) x z * P z y`, which is the correct starting point to apply the induction hypothesis inside the sum and then perform the required finite-sum algebra. The current script stops after this rewrite and does not yet carry out those manipulations."
  }
]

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
  "benchmark_sha256": "0e7c8041695a2453c4290b18c73e9ae553e658deb629733403e93e99a20074a7",
  "target_id": "q-hardstep-first-hit-renewal",
  "formal_target": "MathAILab.FirstHitRenewalGoal",
  "narrative_alignment": {
    "claim_text_matches": false,
    "assumptions_text_match": false,
    "semantic_equivalence": "not_assessed",
    "blocks_formal_check": false
  },
  "target_binding": "repository_owned",
  "proof_input": {
    "input_format": "text",
    "changes": [
      "comments_removed"
    ],
    "rendered_proof": "intro N K inst P n x y\ninduction n generalizing x y with\n| zero =>\n\n\n  have hL : occupancyMoment P 1 x y = P x y := by\n    simpa using (occupancy_one (P := P) (x := x) (y := y))\n\n\n  simp [hL]\n| succ n ih =>\n\n\n\n  have hL :\n      occupancyMoment P (n + 2) x y =\n        sum (List.finRange N) (fun z => occupancyMoment P (n + 1) x z * P z y) := by\n    simpa using (occupancy_right (P := P) (n := n + 1) x y)\n\n\n\n\n  simp [hL]"
  },
  "source": "import Lean\n\n/- Executable specification, not a reference proof.\nWeighted positive-time first-hit masses are defined by the finite killed-kernel\nrecurrence. The goal quantifies over ordered fields, including the real-valued\ninterpretation; it does not assume reconstruction or uniqueness in a premise. -/\nnamespace MathAILab.HiddenQ\n\nabbrev Matrix (N : Nat) (K : Type) := Fin N \u2192 Fin N \u2192 K\n\ndef sum {A K : Type} [Lean.Grind.Field K] (xs : List A) (f : A \u2192 K) : K :=\n  xs.foldr (fun x acc => f x + acc) 0\n\ndef capacity {N : Nat} {K : Type} [Lean.Grind.Field K] (w : Matrix N K) (x : Fin N) : K :=\n  1 - sum (List.finRange N) (w x)\n\ndef kernel {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (q : Fin N \u2192 K) : Matrix N K :=\n  fun x y => if x = y then capacity w x - q x else w x y\n\ndef firstHit {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (P : Matrix N K) : Nat \u2192 Matrix N K\n  | 0 => fun _ _ => 0\n  | n+1 => fun x y => if n = 0 then P x y else\n      sum (List.finRange N) (fun z => if z = y then 0 else P x z * firstHit P n z y)\n\ndef boundaryMoment {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (B : List (Fin N)) (data : Nat \u2192 Matrix N K) (n : Nat) : Matrix N K :=\n  fun x y => if x \u2208 B \u2227 y \u2208 B then\n    match n with\n    | 0 => if x = y then 1 else 0\n    | k+1 => sum (List.finRange (k+1)) (fun j =>\n        data (j.val+1) x y * boundaryMoment B data (k-j.val) y y)\n    else 0\ntermination_by n\ndecreasing_by omega\n\ndef truncateData {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (B : List (Fin N)) (H : Nat) (data : Nat \u2192 Matrix N K) : Nat \u2192 Matrix N K :=\n  fun n x y => if n \u2264 H \u2227 x \u2208 B \u2227 y \u2208 B then data n x y else 0\n\ndef knownRow {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (M : Nat \u2192 Matrix N K) (u t : Fin N) : K :=\n  if u = t then M 1 u u else w u t\n\ndef crossEntry {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) (M : Nat \u2192 Matrix N K)\n    (u v : Fin N) (n : Nat) (z : Fin N) : K :=\n  (M (n+1) u z - sum C (fun t => knownRow w M u t * M n t z)) / w u v\n\ndef extendMoments {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) (M : Nat \u2192 Matrix N K)\n    (u v : Fin N) : Nat \u2192 Matrix N K := fun n x y =>\n  if x = v then\n    if y = v then\n      (crossEntry w C M u v (n+1) u -\n        sum C (fun t => knownRow w M u t * crossEntry w C M u v n t)) / w u v\n    else crossEntry w C M u v n y\n  else if y = v then crossEntry w C M u v n x else M n x y\n\ndef propagate {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) (M : Nat \u2192 Matrix N K) :\n    List (Fin N \u00d7 Fin N) \u2192 List (Fin N) \u00d7 (Nat \u2192 Matrix N K)\n  | [] => (C, M)\n  | (u,v)::rest => propagate w (v::C) (extendMoments w C M u v) rest\n\ndef validForcing {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) : List (Fin N \u00d7 Fin N) \u2192 Prop\n  | [] => \u2200 x, x \u2208 C\n  | (u,v)::rest => u \u2208 C \u2227 v \u2209 C \u2227 w u v \u2260 0 \u2227\n      (\u2200 z, z \u2209 C \u2192 z \u2260 v \u2192 w u z = 0) \u2227 validForcing w (v::C) rest\n\ndef recoveredState {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (B : List (Fin N)) (data : Nat \u2192 Matrix N K)\n    (T : Nat) (forces : List (Fin N \u00d7 Fin N)) :=\n  propagate w B (boundaryMoment B (truncateData B (2*T-1) data)) (forces.take (T-1))\n\ndef estimate {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (B : List (Fin N)) (knownQ : Fin N \u2192 K)\n    (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)) : Fin N \u2192 K :=\n  let recovered := recoveredState w B data T forces\n  fun x => if x \u2208 B then knownQ x else if x \u2208 recovered.1 then\n    capacity w x - recovered.2 1 x x else capacity w x / 2\n\ndef squaredError {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (B : List (Fin N)) (qhat q : Fin N \u2192 K) : K :=\n  sum (List.finRange N) (fun x => if x \u2208 B then 0 else (qhat x-q x)^2)\n\ndef remainingBound {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) : K :=\n  sum (List.finRange N) (fun x => if x \u2208 C then 0 else (capacity w x/2)^2)\n\nend MathAILab.HiddenQ\n\nnamespace MathAILab\nopen HiddenQ\n\n/-- Complete zero-forcing reconstruction target. There is deliberately no proof here. -/\ndef HiddenQRecoveryGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] [LE K] [LT K]\n    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]\n    (w : Matrix N K) (B : List (Fin N)) (q knownQ : Fin N \u2192 K)\n    (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    B.Nodup \u2192 B \u2260 [] \u2192\n    (\u2200 x, w x x = 0) \u2192 (\u2200 x y, w x y = w y x) \u2192\n    (\u2200 x y, 0 \u2264 w x y) \u2192 (\u2200 x, 0 \u2264 capacity w x) \u2192\n    (\u2200 x, 0 \u2264 q x \u2227 q x \u2264 capacity w x) \u2192\n    (\u2200 x, x \u2208 B \u2192 knownQ x = q x) \u2192\n    validForcing w B forces \u2192 1 \u2264 T \u2192\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 2*T-1 \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192\n      data n x y = firstHit (kernel w q) n x y) \u2192\n    let recovered := recoveredState w B data T forces\n    let qhat := estimate w B knownQ data T forces\n    (\u2200 x, x \u2208 recovered.1 \u2192 qhat x = q x) \u2227\n    squaredError B qhat q \u2264 remainingBound w recovered.1 \u2227\n    (forces.length < T \u2192 \u2200 x, qhat x = q x)\n\n\nend MathAILab\n\nnamespace MathAILab\ndef MidpointErrorGoal : Prop :=\n  \u2200 (K : Type) [Lean.Grind.Field K] [LE K] [LT K]\n    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]\n    (a b t : K), a \u2264 t \u2192 t \u2264 b \u2192 (t-(a+b)/2)^2 \u2264 ((b-a)/2)^2\nend MathAILab\n\n/- This file is concatenated after HiddenQTarget.lean by q_obligations.py.\nIt supplies definitions and proof obligations, not assumed facts or proofs.\noccupancyMoment P n is the ordinary n-step kernel P^n. It is deliberately\ndifferent from firstHit P n, which counts first positive hits/returns only. -/\nnamespace MathAILab.HiddenQ\n\ndef occupancyMoment {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (P : Matrix N K) : Nat \u2192 Matrix N K\n  | 0 => fun x y => if x = y then 1 else 0\n  | n+1 => fun x y => sum (List.finRange N) (fun z => P x z * occupancyMoment P n z y)\n\ndef MomentInvariant {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (P : Matrix N K) (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (H : Nat) : Prop :=\n  \u2200 n, n \u2264 H \u2192 \u2200 x, x \u2208 C \u2192 \u2200 y, y \u2208 C \u2192 M n x y = occupancyMoment P n x y\n\n/-- A locally valid forcing list, with no terminal spanning requirement. -/\ndef ForcingPrefix {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) : List (Fin N \u00d7 Fin N) \u2192 Prop\n  | [] => True\n  | (u,v)::rest => u \u2208 C \u2227 v \u2209 C \u2227 w u v \u2260 0 \u2227\n      (\u2200 z, z \u2209 C \u2192 z \u2260 v \u2192 w u z = 0) \u2227 ForcingPrefix w (v::C) rest\n\nend MathAILab.HiddenQ\n\nnamespace MathAILab\nopen HiddenQ\n\n-- BEGIN q-kernel-diagonal\ndef KernelDiagonalGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N \u2192 K) (x : Fin N),\n    firstHit (kernel w q) 1 x x = capacity w x - q x\n-- END q-kernel-diagonal\n\n-- BEGIN q-data-truncation\ndef DataTruncationGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (B : List (Fin N))\n    (H : Nat) (data : Nat \u2192 Matrix N K) (n : Nat) (x y : Fin N),\n    n \u2264 H \u2192 x \u2208 B \u2192 y \u2208 B \u2192 truncateData B H data n x y = data n x y\n-- END q-data-truncation\n\n-- BEGIN q-finite-sum-congr\ndef FiniteSumCongrGoal : Prop :=\n  \u2200 (A K : Type) [Lean.Grind.Field K] (xs : List A) (f g : A \u2192 K),\n    (\u2200 x, x \u2208 xs \u2192 f x = g x) \u2192 sum xs f = sum xs g\n-- END q-finite-sum-congr\n\n-- BEGIN q-finite-sum-linear\ndef FiniteSumLinearGoal : Prop :=\n  \u2200 (A K : Type) [Lean.Grind.Field K] (xs : List A) (f g : A \u2192 K) (a : K),\n    sum xs (fun x => f x + g x) = sum xs f + sum xs g \u2227\n    sum xs (fun x => a * f x) = a * sum xs f \u2227\n    sum xs (fun x => f x * a) = sum xs f * a\n-- END q-finite-sum-linear\n\n-- BEGIN q-finite-sum-swap\ndef FiniteSumSwapGoal : Prop :=\n  \u2200 (A D K : Type) [Lean.Grind.Field K] (xs : List A) (ys : List D) (f : A \u2192 D \u2192 K),\n    sum xs (fun x => sum ys (f x)) = sum ys (fun y => sum xs (fun x => f x y))\n-- END q-finite-sum-swap\n\n-- BEGIN q-finite-sum-monotone\ndef FiniteSumMonotoneGoal : Prop :=\n  \u2200 (A K : Type) [Lean.Grind.Field K] [LE K] [LT K]\n    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]\n    (xs : List A) (f g : A \u2192 K),\n    (\u2200 x, x \u2208 xs \u2192 f x \u2264 g x) \u2192 sum xs f \u2264 sum xs g\n-- END q-finite-sum-monotone\n\n-- BEGIN q-finite-sum-delta\ndef FiniteSumDeltaGoal : Prop :=\n  \u2200 (A K : Type) [DecidableEq A] [Lean.Grind.Field K]\n    (xs : List A) (x : A) (f : A \u2192 K), xs.Nodup \u2192 x \u2208 xs \u2192\n    sum xs (fun y => if y = x then f y else 0) = f x\n-- END q-finite-sum-delta\n\n-- BEGIN q-finite-sum-support\ndef FiniteSumSupportGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K]\n    (C : List (Fin N)) (v : Fin N) (f : Fin N \u2192 K),\n    C.Nodup \u2192 v \u2209 C \u2192 (\u2200 z, z \u2209 C \u2192 z \u2260 v \u2192 f z = 0) \u2192\n    sum (List.finRange N) f = sum C f + f v\n-- END q-finite-sum-support\n\n-- BEGIN q-occupancy-zero-one\ndef OccupancyZeroOneGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K) (x y : Fin N),\n    occupancyMoment P 0 x y = (if x = y then 1 else 0) \u2227 occupancyMoment P 1 x y = P x y\n-- END q-occupancy-zero-one\n\n-- BEGIN q-occupancy-right-recurrence\ndef OccupancyRightRecurrenceGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K) (n : Nat) (x y : Fin N),\n    occupancyMoment P (n+1) x y =\n      sum (List.finRange N) (fun z => occupancyMoment P n x z * P z y)\n-- END q-occupancy-right-recurrence\n\n-- BEGIN q-occupancy-symmetry\ndef OccupancySymmetryGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K),\n    (\u2200 x y, P x y = P y x) \u2192 \u2200 n x y, occupancyMoment P n x y = occupancyMoment P n y x\n-- END q-occupancy-symmetry\n\n-- BEGIN q-first-hit-renewal\ndef FirstHitRenewalGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K) (n : Nat) (x y : Fin N),\n    occupancyMoment P (n+1) x y = sum (List.finRange (n+1)) (fun j =>\n      firstHit P (j.val+1) x y * occupancyMoment P (n-j.val) y y)\n-- END q-first-hit-renewal\n\n-- BEGIN q-boundary-renewal\ndef BoundaryRenewalGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K)\n    (B : List (Fin N)) (data : Nat \u2192 Matrix N K) (H : Nat),\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 H \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192 data n x y = firstHit P n x y) \u2192\n    MomentInvariant P B (boundaryMoment B (truncateData B H data)) H\n-- END q-boundary-renewal\n\n-- BEGIN q-propagate-contains\ndef PropagateContainsGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K)\n    (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (forces : List (Fin N \u00d7 Fin N)),\n    \u2200 x, x \u2208 C \u2192 x \u2208 (propagate w C M forces).1\n-- END q-propagate-contains\n\n-- BEGIN q-forcing-prefix\ndef ForcingPrefixGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K)\n    (C : List (Fin N)) (forces : List (Fin N \u00d7 Fin N)) (k : Nat),\n    validForcing w C forces \u2192 ForcingPrefix w C (forces.take k)\n-- END q-forcing-prefix\n\n-- BEGIN q-horizon-budget\ndef HorizonBudgetGoal : Prop :=\n  \u2200 (A : Type) (forces : List A) (T : Nat), 1 \u2264 T \u2192\n    2 * (forces.take (T-1)).length + 1 \u2264 2*T-1 \u2227\n    1 \u2264 2*T-1 - 2 * (forces.take (T-1)).length\n-- END q-horizon-budget\n\n-- BEGIN q-cross-recovery\ndef CrossRecoveryGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N \u2192 K)\n    (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (H : Nat) (u v : Fin N),\n    C.Nodup \u2192 u \u2208 C \u2192 v \u2209 C \u2192 w u v \u2260 0 \u2192\n    (\u2200 z, z \u2209 C \u2192 z \u2260 v \u2192 w u z = 0) \u2192\n    MomentInvariant (kernel w q) C M H \u2192\n    \u2200 n, n+1 \u2264 H \u2192 \u2200 z, z \u2208 C \u2192\n      crossEntry w C M u v n z = occupancyMoment (kernel w q) n v z\n-- END q-cross-recovery\n\n-- BEGIN q-single-forcing-step\ndef SingleForcingStepGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N \u2192 K)\n    (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (H : Nat) (u v : Fin N),\n    C.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192\n    u \u2208 C \u2192 v \u2209 C \u2192 w u v \u2260 0 \u2192\n    (\u2200 z, z \u2209 C \u2192 z \u2260 v \u2192 w u z = 0) \u2192 2 \u2264 H \u2192\n    MomentInvariant (kernel w q) C M H \u2192\n    (v::C).Nodup \u2227 MomentInvariant (kernel w q) (v::C) (extendMoments w C M u v) (H-2)\n-- END q-single-forcing-step\n\n-- BEGIN q-propagation-invariant\ndef PropagationInvariantGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N \u2192 K)\n    (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (H : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    C.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192 ForcingPrefix w C forces \u2192\n    2 * forces.length \u2264 H \u2192 MomentInvariant (kernel w q) C M H \u2192\n    let result := propagate w C M forces\n    result.1.Nodup \u2227 (\u2200 x, x \u2208 C \u2192 x \u2208 result.1) \u2227\n      MomentInvariant (kernel w q) result.1 result.2 (H - 2 * forces.length)\n-- END q-propagation-invariant\n\n-- BEGIN q-recovered-moment-invariant\ndef RecoveredMomentInvariantGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N \u2192 K)\n    (B : List (Fin N)) (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    B.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192 validForcing w B forces \u2192 1 \u2264 T \u2192\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 2*T-1 \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192 data n x y = firstHit (kernel w q) n x y) \u2192\n    let result := recoveredState w B data T forces\n    (\u2200 x, x \u2208 B \u2192 x \u2208 result.1) \u2227\n      MomentInvariant (kernel w q) result.1 result.2 (2*T-1 - 2*(forces.take (T-1)).length) \u2227\n      (\u2200 x, x \u2208 result.1 \u2192 result.2 1 x x = capacity w x - q x)\n-- END q-recovered-moment-invariant\n\n-- BEGIN q-recovered-reconstruction\ndef RecoveredReconstructionGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q knownQ : Fin N \u2192 K)\n    (B : List (Fin N)) (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    B.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192 validForcing w B forces \u2192 1 \u2264 T \u2192\n    (\u2200 x, x \u2208 B \u2192 knownQ x = q x) \u2192\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 2*T-1 \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192 data n x y = firstHit (kernel w q) n x y) \u2192\n    \u2200 x, x \u2208 (recoveredState w B data T forces).1 \u2192 estimate w B knownQ data T forces x = q x\n-- END q-recovered-reconstruction\n\n-- BEGIN q-summed-midpoint-bound\ndef SummedMidpointBoundGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] [LE K] [LT K]\n    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]\n    (w : Matrix N K) (B C : List (Fin N)) (qhat q : Fin N \u2192 K),\n    (\u2200 x, x \u2208 B \u2192 x \u2208 C) \u2192 (\u2200 x, 0 \u2264 q x \u2227 q x \u2264 capacity w x) \u2192\n    (\u2200 x, x \u2208 C \u2192 qhat x = q x) \u2192 (\u2200 x, x \u2209 C \u2192 qhat x = capacity w x / 2) \u2192\n    squaredError B qhat q \u2264 remainingBound w C\n-- END q-summed-midpoint-bound\n\n-- BEGIN q-recovered-error-bound\ndef RecoveredErrorBoundGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] [LE K] [LT K]\n    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]\n    (w : Matrix N K) (q knownQ : Fin N \u2192 K) (B : List (Fin N))\n    (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    B.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192 validForcing w B forces \u2192 1 \u2264 T \u2192\n    (\u2200 x, 0 \u2264 q x \u2227 q x \u2264 capacity w x) \u2192 (\u2200 x, x \u2208 B \u2192 knownQ x = q x) \u2192\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 2*T-1 \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192 data n x y = firstHit (kernel w q) n x y) \u2192\n    squaredError B (estimate w B knownQ data T forces) q \u2264 remainingBound w (recoveredState w B data T forces).1\n-- END q-recovered-error-bound\n\n-- BEGIN q-forcing-coverage\ndef ForcingCoverageGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K)\n    (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (forces : List (Fin N \u00d7 Fin N)),\n    validForcing w C forces \u2192 \u2200 x, x \u2208 (propagate w C M forces).1\n-- END q-forcing-coverage\n\n-- BEGIN q-full-recovery\ndef FullRecoveryGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q knownQ : Fin N \u2192 K)\n    (B : List (Fin N)) (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    B.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192 validForcing w B forces \u2192 1 \u2264 T \u2192\n    (\u2200 x, x \u2208 B \u2192 knownQ x = q x) \u2192\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 2*T-1 \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192 data n x y = firstHit (kernel w q) n x y) \u2192\n    forces.length < T \u2192 \u2200 x, estimate w B knownQ data T forces x = q x\n-- END q-full-recovery\n\nend MathAILab\n\n\n                                                                  \n                                                                            \n                                                                         \n                                                                            \nnamespace MathAILab.HiddenQProof\n\nopen MathAILab.HiddenQ\n\nvariable {A D K : Type} [Lean.Grind.Field K]\n\n@[simp] theorem sum_nil (f : A \u2192 K) : sum [] f = 0 := rfl\n\n@[simp] theorem sum_cons (a : A) (xs : List A) (f : A \u2192 K) :\n    sum (a::xs) f = f a + sum xs f := rfl\n\ntheorem sum_congr (xs : List A) (f g : A \u2192 K)\n    (h : \u2200 x, x \u2208 xs \u2192 f x = g x) : sum xs f = sum xs g := by\n  induction xs with\n  | nil => rfl\n  | cons a xs ih =>\n    rw [sum_cons, sum_cons, h a (List.mem_cons_self)]\n    rw [ih (fun x hx => h x (List.mem_cons_of_mem a hx))]\n\n@[simp] theorem sum_zero (xs : List A) : sum xs (fun _ => (0 : K)) = 0 := by\n  induction xs with\n  | nil => rfl\n  | cons a xs ih => rw [sum_cons, ih]; grind\n\ntheorem sum_add (xs : List A) (f g : A \u2192 K) :\n    sum xs (fun x => f x + g x) = sum xs f + sum xs g := by\n  induction xs with\n  | nil => simp only [sum_nil]; grind\n  | cons a xs ih => simp only [sum_cons]; rw [ih]; grind\n\ntheorem sum_mul_left (xs : List A) (a : K) (f : A \u2192 K) :\n    sum xs (fun x => a * f x) = a * sum xs f := by\n  induction xs with\n  | nil => simp only [sum_nil]; grind\n  | cons x xs ih => simp only [sum_cons]; rw [ih]; grind\n\ntheorem sum_mul_right (xs : List A) (a : K) (f : A \u2192 K) :\n    sum xs (fun x => f x * a) = sum xs f * a := by\n  induction xs with\n  | nil => simp only [sum_nil]; grind\n  | cons x xs ih => simp only [sum_cons]; rw [ih]; grind\n\ntheorem sum_swap (xs : List A) (ys : List D) (f : A \u2192 D \u2192 K) :\n    sum xs (fun x => sum ys (f x)) = sum ys (fun y => sum xs (fun x => f x y)) := by\n  induction xs with\n  | nil => simp only [sum_nil, sum_zero]\n  | cons a xs ih =>\n    simp only [sum_cons]\n    rw [sum_add, ih]\n\ntheorem sum_delta_or_zero [DecidableEq A] (xs : List A) (hn : xs.Nodup)\n    (x : A) (f : A \u2192 K) :\n    sum xs (fun y => if y = x then f y else 0) = if x \u2208 xs then f x else 0 := by\n  induction xs with\n  | nil => simp only [sum_nil, List.not_mem_nil, ite_false]\n  | cons a xs ih =>\n    have ha : a \u2209 xs := (List.nodup_cons.mp hn).1\n    have ht : xs.Nodup := (List.nodup_cons.mp hn).2\n    rw [sum_cons, ih ht]\n    by_cases hax : a = x\n    \u00b7 subst a\n      simp [ha] <;> grind\n    \u00b7 by_cases hx : x \u2208 xs\n      \u00b7 have hc : x \u2208 a::xs := List.mem_cons_of_mem a hx\n        simp [hax, hx, hc] <;> grind\n      \u00b7 have hc : x \u2209 a::xs := by\n          intro hmem\n          rcases List.mem_cons.mp hmem with heq | htail\n          \u00b7 exact hax heq.symm\n          \u00b7 exact hx htail\n        simp [hax, hx, hc] <;> grind\n\ntheorem sum_delta [DecidableEq A] (xs : List A) (hn : xs.Nodup)\n    (x : A) (hx : x \u2208 xs) (f : A \u2192 K) :\n    sum xs (fun y => if y = x then f y else 0) = f x := by\n  rw [sum_delta_or_zero xs hn x f, ite_eq_left hx]\n\ntheorem finRange_nodup (N : Nat) : (List.finRange N).Nodup := by\n  apply List.nodup_iff_eq_of_getElem_eq.mpr\n  intro i j hi hj hij\n  have hv := congrArg Fin.val hij\n  simpa using hv\n\ntheorem sum_support_split {N : Nat} (C : List (Fin N)) (v : Fin N)\n    (f : Fin N \u2192 K) (hn : C.Nodup) (hv : v \u2209 C)\n    (hs : \u2200 z, z \u2209 C \u2192 z \u2260 v \u2192 f z = 0) :\n    sum (List.finRange N) f = sum C f + f v := by\n  have pointwise : \u2200 z, z \u2208 List.finRange N \u2192\n      f z = sum C (fun x => if z = x then f z else 0) + (if z = v then f z else 0) := by\n    intro z hz\n    have hindicator : sum C (fun x => if z = x then f z else 0) =\n        if z \u2208 C then f z else 0 := by\n      have hswap : sum C (fun x => if z = x then f z else 0) =\n          sum C (fun x => if x = z then f x else 0) := by\n        apply sum_congr\n        intro x hx\n        by_cases hzx : z = x\n        \u00b7 subst x; rfl\n        \u00b7 have hxz : x \u2260 z := fun heq => hzx heq.symm\n          simp [hzx, hxz]\n      rw [hswap, sum_delta_or_zero C hn z f]\n    rw [hindicator]\n    by_cases hzC : z \u2208 C\n    \u00b7 have hzv : z \u2260 v := by intro heq; subst z; exact hv hzC\n      simp [hzC, hzv] <;> grind\n    \u00b7 by_cases hzv : z = v\n      \u00b7 simp [hzv] <;> grind\n      \u00b7 rw [ite_eq_right hzC, ite_eq_right hzv, hs z hzC hzv]\n        grind\n  rw [sum_congr (List.finRange N) f _ pointwise, sum_add, sum_swap]\n  have first : sum C (fun x => sum (List.finRange N) (fun z => if z = x then f z else 0)) = sum C f := by\n    apply sum_congr\n    intro x hx\n    exact sum_delta (List.finRange N) (finRange_nodup N) x (List.mem_finRange x) f\n  rw [first, sum_delta (List.finRange N) (finRange_nodup N) v (List.mem_finRange v) f]\n\nend MathAILab.HiddenQProof\n\n\n                                                                                \nnamespace MathAILab.HiddenQProof\n\nopen MathAILab.HiddenQ\n\nvariable {N : Nat} {K : Type} [Lean.Grind.Field K]\n\ntheorem occupancy_one (P : Matrix N K) (x y : Fin N) :\n    occupancyMoment P 1 x y = P x y := by\n  change sum (List.finRange N) (fun z => P x z * (if z = y then 1 else 0)) = P x y\n  calc\n    _ = sum (List.finRange N) (fun z => if z = y then P x z else 0) := by\n      apply sum_congr\n      intro z hz\n      by_cases hzy : z = y\n      \u00b7 rw [ite_eq_left hzy, ite_eq_left hzy]; grind\n      \u00b7 rw [ite_eq_right hzy, ite_eq_right hzy]; grind\n    _ = P x y := sum_delta (List.finRange N) (finRange_nodup N) y (List.mem_finRange y) (P x)\n\ntheorem occupancy_zero_one : MathAILab.OccupancyZeroOneGoal := by\n  intro N K fieldInstance P x y\n  constructor\n  \u00b7 rfl\n  \u00b7 exact occupancy_one P x y\n\ntheorem occupancy_right (P : Matrix N K) (n : Nat) :\n    \u2200 x y, occupancyMoment P (n+1) x y =\n      sum (List.finRange N) (fun z => occupancyMoment P n x z * P z y) := by\n  induction n with\n  | zero =>\n    intro x y\n    rw [occupancy_one]\n    have hcongr : sum (List.finRange N) (fun z => occupancyMoment P 0 x z * P z y) =\n        sum (List.finRange N) (fun z => if z = x then P z y else 0) := by\n      apply sum_congr\n      intro z hz\n      change (if x = z then 1 else 0) * P z y = if z = x then P z y else 0\n      by_cases hxz : x = z\n      \u00b7 subst z\n        simp only [ite_true]\n        grind\n      \u00b7 have hzx : z \u2260 x := fun h => hxz h.symm\n        rw [ite_eq_right hxz, ite_eq_right hzx]\n        grind\n    rw [hcongr, sum_delta (List.finRange N) (finRange_nodup N) x (List.mem_finRange x) (fun z => P z y)]\n  | succ n ih =>\n    intro x y\n    change sum (List.finRange N) (fun z => P x z * occupancyMoment P (n+1) z y) = _\n    calc\n      _ = sum (List.finRange N) (fun z => sum (List.finRange N)\n          (fun t => (P x z * occupancyMoment P n z t) * P t y)) := by\n        apply sum_congr\n        intro z hz\n        rw [ih z y, \u2190 sum_mul_left]\n        apply sum_congr\n        intro t ht\n        grind\n      _ = sum (List.finRange N) (fun t => sum (List.finRange N)\n          (fun z => (P x z * occupancyMoment P n z t) * P t y)) := sum_swap _ _ _\n      _ = sum (List.finRange N) (fun t => occupancyMoment P (n+1) x t * P t y) := by\n        apply sum_congr\n        intro t ht\n        rw [sum_mul_right]\n        rfl\n\ntheorem occupancy_right_recurrence : MathAILab.OccupancyRightRecurrenceGoal := by\n  intro N K fieldInstance P n x y\n  exact occupancy_right P n x y\n\ntheorem occupancy_symmetry : MathAILab.OccupancySymmetryGoal := by\n  intro N K fieldInstance P hsym n\n  induction n with\n  | zero =>\n    intro x y\n    change (if x = y then 1 else 0) = (if y = x then 1 else 0)\n    by_cases hxy : x = y\n    \u00b7 subst y; rfl\n    \u00b7 have hyx : y \u2260 x := fun h => hxy h.symm\n      rw [ite_eq_right hxy, ite_eq_right hyx]\n  | succ n ih =>\n    intro x y\n    rw [occupancy_right P n y x]\n    change sum (List.finRange N) (fun z => P x z * occupancyMoment P n z y) = _\n    apply sum_congr\n    intro z hz\n    rw [ih z y, hsym x z]\n    grind\n\nend MathAILab.HiddenQProof\n\n\n                                                                           \n                                                                                \n                                                                        \n                                                                               \nnamespace MathAILab.HiddenQProof\nopen MathAILab.HiddenQ\n\ntheorem propagate_contains : PropagateContainsGoal := by\n  intro N K field w C M forces\n  induction forces generalizing C M with\n  | nil =>\n    intro x hx\n    exact hx\n  | cons edge rest ih =>\n    rcases edge with \u27e8u, v\u27e9\n    intro x hx\n    exact ih (v :: C) (extendMoments w C M u v) x (List.mem_cons_of_mem v hx)\n\ntheorem forcing_prefix : ForcingPrefixGoal := by\n  intro N K field w C forces k\n  induction k generalizing C forces with\n  | zero =>\n    intro hvalid\n    simp only [List.take_zero, ForcingPrefix]\n  | succ k ih =>\n    cases forces with\n    | nil =>\n      intro hvalid\n      simp only [List.take_nil, ForcingPrefix]\n    | cons edge rest =>\n      rcases edge with \u27e8u, v\u27e9\n      intro hvalid\n      rcases hvalid with \u27e8hu, hv, ha, hzero, hrest\u27e9\n      simp only [List.take_succ_cons, ForcingPrefix]\n      exact \u27e8hu, hv, ha, hzero, ih (v :: C) rest hrest\u27e9\n\ntheorem horizon_budget : HorizonBudgetGoal := by\n  intro A forces T hT\n  have hlength : (forces.take (T - 1)).length \u2264 T - 1 := by\n    rw [List.length_take]\n    exact Nat.min_le_left _ _\n  omega\n\ntheorem forcing_coverage : ForcingCoverageGoal := by\n  intro N K field w C M forces\n  induction forces generalizing C M with\n  | nil =>\n    intro hvalid x\n    exact hvalid x\n  | cons edge rest ih =>\n    rcases edge with \u27e8u, v\u27e9\n    intro hvalid\n    exact ih (v :: C) (extendMoments w C M u v) hvalid.2.2.2.2\n\n                                                                              \n                                                                              \ntheorem recovered_contains\n    {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (B : List (Fin N)) (data : Nat \u2192 Matrix N K)\n    (T : Nat) (forces : List (Fin N \u00d7 Fin N)) :\n    \u2200 x, x \u2208 B \u2192 x \u2208 (recoveredState w B data T forces).1 := by\n  exact propagate_contains N K w B (boundaryMoment B (truncateData B (2*T-1) data))\n    (forces.take (T-1))\n\ntheorem recovered_coverage\n    {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (B : List (Fin N)) (data : Nat \u2192 Matrix N K)\n    (T : Nat) (forces : List (Fin N \u00d7 Fin N))\n    (hvalid : validForcing w B forces) (hfull : forces.length < T) :\n    \u2200 x, x \u2208 (recoveredState w B data T forces).1 := by\n  unfold recoveredState\n  rw [List.take_of_length_le (by omega)]\n  exact forcing_coverage N K w B (boundaryMoment B (truncateData B (2*T-1) data)) forces hvalid\n\n                                                                            \n                                                                                 \n\ntheorem midpoint_error : MidpointErrorGoal := by\n  intro K fieldInstance leInstance ltInstance linearOrder lawfulLT orderedRing a b t hat htb\n  have h1 : 0 \u2264 t - a := by\n    have : a \u2264 t := hat\n    grind\n  have h2 : 0 \u2264 b - t := by\n    have : t \u2264 b := htb\n    grind\n  have hnonneg : 0 \u2264 (t - a) * (b - t) := by\n    apply Lean.Grind.OrderedRing.mul_nonneg\n    \u00b7 exact h1\n    \u00b7 exact h2\n  have hidentity : ((b - a) / 2)^2 - (t - (a + b) / 2)^2 = (t - a) * (b - t) := by\n    grind\n  have hdiff : 0 \u2264 ((b - a) / 2)^2 - (t - (a + b) / 2)^2 := by\n    simpa [hidentity] using hnonneg\n  have : (t - (a + b) / 2)^2 \u2264 ((b - a) / 2)^2 := by\n    have : 0 \u2264 ((b - a) / 2)^2 - (t - (a + b) / 2)^2 := hdiff\n    grind\n  exact this\n\n                                                                    \ntheorem finite_sum_monotone : FiniteSumMonotoneGoal := by\n  intro A K instField instLE instLT instLin instLaw instOrd xs\n  induction xs with\n  | nil =>\n    intro f g hfg\n    unfold sum\n    simp [List.foldr_nil]\n  | cons x xs ih =>\n    intro f g hfg\n    have hxmem : x \u2208 (x :: xs) := by\n      exact List.mem_cons_self\n    have h_head : f x \u2264 g x := hfg x hxmem\n    have h_tail : \u2200 y, y \u2208 xs \u2192 f y \u2264 g y := by\n      intro y hy\n      have hymem : y \u2208 (x :: xs) := by\n        exact List.mem_cons_of_mem x hy\n      exact hfg y hymem\n    have ih_apply : sum xs f \u2264 sum xs g := ih f g h_tail\n    have hsumf : sum (x :: xs) f = f x + sum xs f := by\n      unfold sum\n      simp [List.foldr_cons]\n    have hsumg : sum (x :: xs) g = g x + sum xs g := by\n      unfold sum\n      simp [List.foldr_cons]\n    rw [hsumf, hsumg]\n    grind\n\n                                                                             \n                                                                           \n\nend MathAILab.HiddenQProof\nopen MathAILab.HiddenQProof\n\nopen MathAILab\nopen MathAILab.HiddenQ\nset_option maxHeartbeats 200000\nset_option maxRecDepth 512\ntheorem MathAILab.candidate : MathAILab.FirstHitRenewalGoal := by\n  intro N K inst P n x y\n  induction n generalizing x y with\n  | zero =>\n  \n  \n    have hL : occupancyMoment P 1 x y = P x y := by\n      simpa using (occupancy_one (P := P) (x := x) (y := y))\n  \n  \n    simp [hL]\n  | succ n ih =>\n  \n  \n  \n    have hL :\n        occupancyMoment P (n + 2) x y =\n          sum (List.finRange N) (fun z => occupancyMoment P (n + 1) x z * P z y) := by\n      simpa using (occupancy_right (P := P) (n := n + 1) x y)\n  \n  \n  \n  \n    simp [hL]\n\n#print axioms MathAILab.candidate\n",
  "source_sha256": "1fd347d1e57cb96d7766d18250d739dc350aad247e5eccfd77688b05fb95a0e3",
  "toolchain": {
    "engine": "lean4",
    "required_version": "4.35.0",
    "available": true,
    "executable": "C:\\Users\\kevin\\.elan\\toolchains\\leanprover--lean4---v4.35.0\\bin\\lean.exe",
    "version": "Lean (version 4.35.0, x86_64-w64-windows-gnu, commit eb6cafb7290e8bd5f2937522d8d804f58f02bafc, Release)",
    "reason": null
  },
  "syntax_check": {
    "status": "accepted",
    "parser": "Lean.Parser.runParserCategory",
    "note": "Parsed without executing tactics. Elaboration and the axiom audit remain required."
  },
  "compiler": {
    "return_code": 1,
    "timed_out": false,
    "output_truncated": false,
    "output": "{\"caption\":\"\",\"data\":\"unsolved goals\\ncase zero\\nN : Nat\\nK : Type\\ninst : Lean.Grind.Field K\\nP : Matrix N K\\nx y : Fin N\\nhL : occupancyMoment P 1 x y = P x y\\n\u22a2 P x y = sum (List.finRange 1) fun j => firstHit P 1 x y * occupancyMoment P 0 y y\",\"endPos\":{\"column\":13,\"line\":723},\"fileName\":\"Candidate.lean\",\"isSilent\":false,\"keepFullRange\":false,\"kind\":\"Tactic.unsolvedGoals\",\"pos\":{\"column\":9,\"line\":716},\"severity\":\"error\"}\n{\"caption\":\"\",\"data\":\"unsolved goals\\ncase succ\\nN : Nat\\nK : Type\\ninst : Lean.Grind.Field K\\nP : Matrix N K\\nn : Nat\\nih :\\n  \u2200 (x y : Fin N),\\n    occupancyMoment P (n + 1) x y =\\n      sum (List.finRange (n + 1)) fun j => firstHit P (\u2191j + 1) x y * occupancyMoment P (n - \u2191j) y y\\nx y : Fin N\\nhL : occupancyMoment P (n + 2) x y = sum (List.finRange N) fun z => occupancyMoment P (n + 1) x z * P z y\\n\u22a2 (sum (List.finRange N) fun z => occupancyMoment P (n + 1) x z * P z y) =\\n    sum (List.finRange (n + 1 + 1)) fun j => firstHit P (\u2191j + 1) x y * occupancyMoment P (n + 1 - \u2191j) y y\",\"endPos\":{\"column\":13,\"line\":736},\"fileName\":\"Candidate.lean\",\"isSilent\":false,\"keepFullRange\":false,\"kind\":\"Tactic.unsolvedGoals\",\"pos\":{\"column\":14,\"line\":724},\"severity\":\"error\"}\n{\"caption\":\"\",\"data\":\"'MathAILab.candidate' depends on axioms: [sorryAx]\",\"endPos\":{\"column\":6,\"line\":738},\"fileName\":\"Candidate.lean\",\"isSilent\":false,\"keepFullRange\":false,\"kind\":\"[anonymous]\",\"pos\":{\"column\":0,\"line\":738},\"severity\":\"information\"}\n",
    "elapsed_seconds": 1.7287
  },
  "repair_feedback": {
    "category": "proof_obligation",
    "proof_line": 3,
    "failing_step": "| zero =>",
    "enclosing_obligation": null,
    "goal": "P x y = sum (List.finRange 1) fun j => firstHit P 1 x y * occupancyMoment P 0 y y",
    "local_context": "unsolved goals\ncase zero\nN : Nat\nK : Type\ninst : Lean.Grind.Field K\nP : Matrix N K\nx y : Fin N\nhL : occupancyMoment P 1 x y = P x y\n\u22a2 P x y = sum (List.finRange 1) fun j => firstHit P 1 x y * occupancyMoment P 0 y y",
    "message": "unsolved goals\ncase zero\nN : Nat\nK : Type\ninst : Lean.Grind.Field K\nP : Matrix N K\nx y : Fin N\nhL : occupancyMoment P 1 x y = P x y\n\u22a2 P x y = sum (List.finRange 1) fun j => firstHit P 1 x y * occupancyMoment P 0 y y",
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
  "repair_links": [
    {
      "gap_id": "base_case_unsolved_new",
      "change": "In the base case of the induction, instead of unfolding `occupancyMoment` directly, rewrite the left-hand side using the supplied lemma `occupancy_one` so that it becomes `P x y`. This simplifies the goal to showing that the single-term renewal sum at horizon 1 also evaluates to `P x y`. The remaining difficulty is to formalize in Lean that the sum over `List.finRange 1` of the (conceptually constant) integrand indeed collapses to this value, given the `Fin` indexing and the presence of `0 - j.val` in the time-0 occupancy factor.",
      "known_prior_gap": false,
      "prior_gap": null,
      "independently_confirmed": false
    },
    {
      "gap_id": "inductive_step_structure",
      "change": "In the inductive step, rewrite `occupancyMoment P (n+2) x y` using the supplied right-recursion lemma `occupancy_right` instead of expanding the definition of `occupancyMoment` by hand. This produces a single sum over z with integrand `occupancyMoment P (n+1) x z * P z y`, which is the correct starting point to apply the induction hypothesis inside the sum and then perform the required finite-sum algebra. The current script stops after this rewrite and does not yet carry out those manipulations.",
      "known_prior_gap": false,
      "prior_gap": null,
      "independently_confirmed": false
    }
  ],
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
  "reported_gap_count": 2,
  "actionable_gap_count": 2,
  "confirmed_gap_ids": [],
  "dismissed_gap_ids": [],
  "unreviewed_gap_ids": [
    "base_case_unsolved",
    "inductive_step_unsolved"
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
  "predicted_status": "not_verified",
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
  "input_tokens": 112125,
  "output_tokens": 17955,
  "total_tokens": 130080,
  "metadata_missing_calls": 0
}
```

Prompts, raw model responses, simulator results, and errors are in `events.jsonl`. Iteration snapshots are in `iterations.jsonl`. Self-contained agent training records are in `agent_evaluations.jsonl`. Independent reviews are stored separately.
