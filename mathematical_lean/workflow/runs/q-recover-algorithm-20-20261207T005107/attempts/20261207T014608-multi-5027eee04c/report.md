# Mathematical research run

Run: `20261207T014608-multi-5027eee04c`
Mode: **multi** · Backend: **openrouter**
Status: **completed** · Stop reason: iteration_limit

> Lean certification applies only to the fixed formal target. Agent prose and simulator evidence require separate review.

## Benchmark

A reusable assembly lemma: when qhat is exact on C containing B and is the capacity midpoint outside C, admissibility implies the stated squared-error sum bound.

## Agent evaluation by iteration

Scores use separate proof and skeptic rubrics. Provisional findings are not established progress. Lean does not validate a skeptic's diagnosis.

| Iteration | Role | Score | Evidence | Change | Tokens | Seconds |
| --- | --- | ---: | --- | --- | ---: | ---: |
| 1 | Repair | 1 | provisional | baseline | 59105 | 145.994 |
| 1 | SA | 1 | provisional | baseline | 48757 | 39.655 |
| 1 | VA | unscored | provisional | baseline | 35955 | 22.114 |

## Iteration 1

### Claim

MathAILab.SummedMidpointBoundGoal holds: if q̂ agrees with q on a set C containing B and equals the capacity midpoint outside C, and q is admissible (0 ≤ q x ≤ capacity w x), then the squared reconstruction error on non-B vertices is bounded by the sum of squared midpoints over vertices outside C.

### Assumptions

- Exactly the hypotheses in MathAILab.SummedMidpointBoundGoal: ordered field K with the given order structure, weighted graph w on N vertices, lists B C : List (Fin N), functions qhat q : Fin N → K, inclusion ∀ x, x ∈ B → x ∈ C, admissibility 0 ≤ q x ∧ q x ≤ capacity w x for all x, equality qhat x = q x on C, and qhat x = capacity w x / 2 outside C.

### Proposed proof

Fix N, K with the given ordered-field structure, a weight matrix w, lists B C : List (Fin N), and functions qhat q : Fin N → K, satisfying the assumptions of SummedMidpointBoundGoal.

For each vertex x, define
\[
  f(x) := \begin{cases}
    0 & x ∈ B,\\
    (qhat(x) - q(x))^2 & x ∉ B,
  \end{cases}
  \qquad
  g(x) := \begin{cases}
    0 & x ∈ C,\\
    (\operatorname{capacity}(w,x)/2)^2 & x ∉ C.
  \end{cases}
\]
By the definitions of squaredError and remainingBound, taking the finite index set X = {0,…,N−1} encoded as List.finRange N,
\[
  \text{squaredError } B\,qhat\,q = \sum_{x∈X} f(x),\qquad
  \text{remainingBound } w\,C = \sum_{x∈X} g(x).
\]
To prove the desired inequality it suffices to show the pointwise bound
\[
  f(x) ≤ g(x) \quad\text{for all } x ∈ X,
\]
then apply the finite-sum monotonicity lemma FiniteSumMonotoneGoal to conclude
\(\sum f ≤ \sum g\).

Fix x. We split into cases according to membership in B and C.

1. If x ∈ B, then by the inclusion hypothesis we also have x ∈ C. Thus f(x) = 0 by definition, and g(x) = 0 as well. Hence f(x) ≤ g(x) holds as 0 ≤ 0.

2. If x ∉ B but x ∈ C, then by the hypothesis on qhat we have qhat(x) = q(x). Therefore
\[
  f(x) = (qhat(x)-q(x))^2 = (q(x)-q(x))^2.
\]
In the ordered ring K we have q(x)−q(x)=0 and hence (q(x)−q(x))^2 = 0. On the other hand, since x ∈ C, we have g(x) = 0. Thus f(x) = 0 = g(x), and again f(x) ≤ g(x).

3. If x ∉ C, then, because B ⊆ C, we also have x ∉ B. By definition of qhat outside C,
\[
  qhat(x) = \operatorname{capacity}(w,x)/2.
\]
The admissibility assumption gives
\(0 ≤ q(x) ≤ \operatorname{capacity}(w,x)\). Instantiating the scalar midpoint inequality MidpointErrorGoal with
\(a = 0\), \(b = \operatorname{capacity}(w,x)\), and \(t = q(x)\), we obtain
\[
  \bigl(q(x) - (0 + \operatorname{capacity}(w,x))/2\bigr)^2
    ≤ \bigl((\operatorname{capacity}(w,x)-0)/2\bigr)^2.
\]
In the ordered ring this simplifies to
\[
  (q(x) - \operatorname{capacity}(w,x)/2)^2
    ≤ (\operatorname{capacity}(w,x)/2)^2.
\]
Since squares are invariant under swapping the order of subtraction, we also have
\[
  (q(x) - \operatorname{capacity}(w,x)/2)^2
    = (\operatorname{capacity}(w,x)/2 - q(x))^2.
\]
Substituting this and then qhat(x) = \operatorname{capacity}(w,x)/2 into the previous inequality yields
\[
  (qhat(x) - q(x))^2 ≤ (\operatorname{capacity}(w,x)/2)^2.
\]
In this case x ∉ B and x ∉ C, so f(x) = (qhat(x) - q(x))^2 and g(x) = (\operatorname{capacity}(w,x)/2)^2, and the inequality above is exactly f(x) ≤ g(x).

Thus for every x in the finite index set, we have f(x) ≤ g(x). Applying FiniteSumMonotoneGoal with xs = List.finRange N, f and g as above, we obtain
\[
  \sum_{x∈X} f(x) ≤ \sum_{x∈X} g(x),
\]
which is precisely
\[
  \text{squaredError } B\,qhat\,q ≤ \text{remainingBound } w\,C.
\]
This is the claimed bound.

### Lean proof body

```lean
intro N K _ _ _ _ _ _ w B C qhat q hBC hq_range hqhat_onC hqhat_offC

have hpointwise :
    ∀ x, x ∈ List.finRange N →
      (if x ∈ B then 0 else (qhat x - q x) ^ 2)
        ≤ (if x ∈ C then 0 else (capacity w x / 2) ^ 2) := by
  intro x hx
  by_cases hxB : x ∈ B
  ·
    have hxC : x ∈ C := hBC x hxB
    have hf : (if x ∈ B then 0 else (qhat x - q x) ^ 2) = (0 : K) := by
      simp [hxB]
    have hg : (if x ∈ C then 0 else (capacity w x / 2) ^ 2) = (0 : K) := by
      simp [hxC]
    have hz : (0 : K) ≤ 0 := by
      grind
    simpa [hf, hg] using hz
  ·
    by_cases hxC : x ∈ C
    ·
      have hqeq : qhat x = q x := hqhat_onC x hxC
      have hf_sq :
          (if x ∈ B then 0 else (qhat x - q x) ^ 2) = (q x - q x) ^ 2 := by
        simp [hxB, hqeq]
      have hzsq : (q x - q x) ^ 2 = (0 : K) := by
        grind
      have hf : (if x ∈ B then 0 else (qhat x - q x) ^ 2) = (0 : K) := by
        simpa [hf_sq, hzsq]
      have hg : (if x ∈ C then 0 else (capacity w x / 2) ^ 2) = (0 : K) := by
        simp [hxC]
      have hz : (0 : K) ≤ 0 := by
        grind
      simpa [hf, hg] using hz
    ·
      have hqhat_eq : qhat x = capacity w x / 2 := hqhat_offC x hxC
      have hq0 : 0 ≤ q x := (hq_range x).1
      have hqcap : q x ≤ capacity w x := (hq_range x).2

      have hmid := midpoint_error (K := K)
        (a := (0 : K)) (b := capacity w x) (t := q x) hq0 hqcap
      have hmid' :
          (q x - capacity w x / 2) ^ 2 ≤ (capacity w x / 2) ^ 2 := by
        simpa using hmid

      have hflip :
          (q x - capacity w x / 2) ^ 2 =
            (capacity w x / 2 - q x) ^ 2 := by
        grind
      have hmid'' :
          (capacity w x / 2 - q x) ^ 2 ≤ (capacity w x / 2) ^ 2 := by
        have h := hmid'
        simpa [hflip] using h

      have hfinal :
          (qhat x - q x) ^ 2 ≤ (capacity w x / 2) ^ 2 := by
        simpa [hqhat_eq] using hmid''

      have hf :
          (if x ∈ B then 0 else (qhat x - q x) ^ 2)
            = (qhat x - q x) ^ 2 := by
        simp [hxB]
      have hg :
          (if x ∈ C then 0 else (capacity w x / 2) ^ 2)
            = (capacity w x / 2) ^ 2 := by
        simp [hxC]
      simpa [hf, hg] using hfinal

have hsum := finite_sum_monotone
  (A := Fin N) (K := K)
  (xs := List.finRange N)
  (f := fun x => if x ∈ B then 0 else (qhat x - q x) ^ 2)
  (g := fun x => if x ∈ C then 0 else (capacity w x / 2) ^ 2)
  hpointwise

simpa [squaredError, remainingBound] using hsum
```

### Proof gaps and critique

[
  {
    "gap_id": "middle_case_on_C",
    "description": "In the pointwise inequality `hpointwise`, the branch with `hxB : \u00ac x \u2208 B` and `hxC : x \u2208 C` is not fully discharged. After simplifying the `if`-expressions and using `hqhat_onC`, the desired inequality becomes `(q x - q x) ^ 2 \u2264 0` (or equivalently `(q x - q x) ^ 2 = 0` followed by `0 \u2264 0`). The current proof attempts to close this with `grind`, but Lean reports an unsolved goal at exactly this square expression.",
    "severity": "major",
    "scope": "general_proof",
    "suggested_repair": "Work in this middle branch as follows.\n\n1. Make the structure of both sides explicit:\n\n- Define\n  `hf0 : (if x \u2208 B then 0 else (qhat x - q x)^2) = (q x - q x)^2` using\n  `simp [hxB, hqhat_onC x hxC]`.\n- Define\n  `hg0 : (if x \u2208 C then 0 else (capacity w x / 2)^2) = (0 : K)` using\n  `simp [hxC]`.\n\n2. Prove the key equality `hsq : (q x - q x) ^ 2 = (0 : K)` by first showing `q x - q x = 0` and then substituting into the square. For example:\n\n```lean\nhave hdiff : q x - q x = (0 : K) := by\n  grind\nhave hsq : (q x - q x) ^ 2 = (0 : K) := by\n  -- rewrite using hdiff and then simplify the square of 0\n  -- e.g. by `simp [hdiff]` if `simp` knows that (0 : K)^2 = 0,\n  -- or by a short `grind` after unfolding the power definition.\n```\n\n3. Use `hsq` to reduce the inequality to `0 \u2264 0`:\n\n```lean\nhave hz : (0 : K) \u2264 0 := by grind\nhave : (q x - q x) ^ 2 \u2264 0 := by\n  simpa [hsq] using hz\nsimpa [hf0, hg0] using this\n```\n\nThe critical missing step is a robust proof of `hsq` within the restricted library. This may require explicitly unfolding the power definition for exponent 2 and using the ordered ring laws, rather than relying on a single `grind` call. Until that is worked out, this branch remains formally open.",
    "obligation_id": "error_bound",
    "claim_excerpt": "      \u00b7 -- case x \u2208 C \\ B; again both sides are 0\n        have hqeq : qhat x = q x := hqhat_onC x hxC\n        have hf : (if x \u2208 B then 0 else (qhat x - q x)^2) = (0 : K) := by\n          simp [hxB, hqeq]\n        have hg : (if x \u2208 C then 0 else (capacity w x / 2)^2) = (0 : K) := by\n          simp [hxC]\n        have hz : (0 : K) \u2264 0 := by grind\n        simpa [hf, hg] using hz",
    "scope_justification": "This issue is localized to one branch of the case split in the pointwise inequality. The rest of the argument (other branches, use of `midpoint_error` in the `x \u2209 C` case, and the final application of `finite_sum_monotone`) is structurally sound.",
    "source": "skeptic",
    "assessment_status": "reported",
    "source_iteration": 1
  },
  {
    "gap_id": "midpoint_simplification",
    "description": "Earlier versions encountered a type mismatch when trying to obtain `(q x - capacity w x / 2)^2 \u2264 (capacity w x / 2)^2` from `midpoint_error` with `a = 0`, due to `hmid` having `(q x - (0 + capacity w x) / 2)^2 \u2264 ((capacity w x - 0) / 2)^2`. The latest repair uses `simpa using hmid`, relying on `simp` rewriting `0 + b` and `b - 0` to `b`. While this likely works, it is a delicate algebraic step that previously failed and should be checked carefully.",
    "severity": "minor",
    "scope": "general_proof",
    "suggested_repair": "Ensure that the application of `midpoint_error` and the subsequent `simpa` really align the sides. Explicitly:\n\n```lean\nhave hmid := midpoint_error (K := K)\n  (a := (0 : K)) (b := capacity w x) (t := q x) hq0 hqcap\n-- hmid : (q x - (0 + capacity w x) / 2)^2 \u2264 ((capacity w x - 0) / 2)^2\nhave hmid' : (q x - capacity w x / 2) ^ 2 \u2264 (capacity w x / 2) ^ 2 := by\n  -- make sure simp sees zero_add and sub_zero\n  simpa using hmid\n```\n\nIf `simpa` still fails, replace it by an explicit simplification:\n\n```lean\nhave hmid' : (q x - capacity w x / 2) ^ 2 \u2264 (capacity w x / 2) ^ 2 := by\n  have := hmid\n  -- perform `simp [zero_add, sub_zero]` or `grind` on this inequality\n  -- to rewrite `(0 + capacity w x)/2` and `((capacity w x - 0)/2)` to `capacity w x / 2`.\n  -- Then use `simpa` or `exact`.\n```\n\nOnce `hmid'` is established, the subsequent symmetry-of-squares step and substitution of `qhat x` are straightforward.",
    "obligation_id": "error_bound",
    "claim_excerpt": "        have hmid := midpoint_error (K := K)\n          (a := (0 : K)) (b := capacity w x) (t := q x) hq0 hqcap\n        -- Simplify the endpoints 0 + b and b - 0\n        have hmid' : (q x - capacity w x / 2) ^ 2 \u2264 (capacity w x / 2) ^ 2 := by\n          simpa using hmid",
    "scope_justification": "This is a local arithmetic-normalization concern in the `x \u2209 C` branch; it does not affect the overall structure of the proof.",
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

[
  {
    "gap_id": "middle_case_on_C",
    "change": "In the case x \u2209 B and x \u2208 C, the earlier proof left the inequality (q x - q x)^2 \u2264 0 unsolved after simplification. The repair explicitly shows that the local summand on the left equals (q x - q x)^2, proves (q x - q x)^2 = 0 by field reasoning using grind, rewrites the left-hand side to 0, and similarly rewrites the right-hand side (since x \u2208 C) to 0, reducing the goal to 0 \u2264 0, which grind closes."
  },
  {
    "gap_id": "midpoint_simplification",
    "change": "The use of midpoint_error is kept but clarified: we instantiate it at a = 0, b = capacity w x, t = q x, then use simpa to rewrite (0 + b)/2 and (b - 0)/2 to b/2. This yields a clean inequality centered at capacity w x / 2. We then use grind to show symmetry of squares (q - c/2)^2 = (c/2 - q)^2 and substitute qhat x = capacity w x / 2 to obtain the desired pointwise bound in the x \u2209 C branch."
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
  "benchmark_sha256": "2ef242799c257ef4aaa13550617c5d2e95e43ceafdb36de0ccb3d00184a37831",
  "target_id": "q-algorithm-error-sum",
  "formal_target": "MathAILab.SummedMidpointBoundGoal",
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
    "rendered_proof": "intro N K _ _ _ _ _ _ w B C qhat q hBC hq_range hqhat_onC hqhat_offC\n\nhave hpointwise :\n    \u2200 x, x \u2208 List.finRange N \u2192\n      (if x \u2208 B then 0 else (qhat x - q x) ^ 2)\n        \u2264 (if x \u2208 C then 0 else (capacity w x / 2) ^ 2) := by\n  intro x hx\n  by_cases hxB : x \u2208 B\n  \u00b7\n    have hxC : x \u2208 C := hBC x hxB\n    have hf : (if x \u2208 B then 0 else (qhat x - q x) ^ 2) = (0 : K) := by\n      simp [hxB]\n    have hg : (if x \u2208 C then 0 else (capacity w x / 2) ^ 2) = (0 : K) := by\n      simp [hxC]\n    have hz : (0 : K) \u2264 0 := by\n      grind\n    simpa [hf, hg] using hz\n  \u00b7\n    by_cases hxC : x \u2208 C\n    \u00b7\n      have hqeq : qhat x = q x := hqhat_onC x hxC\n      have hf_sq :\n          (if x \u2208 B then 0 else (qhat x - q x) ^ 2) = (q x - q x) ^ 2 := by\n        simp [hxB, hqeq]\n      have hzsq : (q x - q x) ^ 2 = (0 : K) := by\n        grind\n      have hf : (if x \u2208 B then 0 else (qhat x - q x) ^ 2) = (0 : K) := by\n        simpa [hf_sq, hzsq]\n      have hg : (if x \u2208 C then 0 else (capacity w x / 2) ^ 2) = (0 : K) := by\n        simp [hxC]\n      have hz : (0 : K) \u2264 0 := by\n        grind\n      simpa [hf, hg] using hz\n    \u00b7\n      have hqhat_eq : qhat x = capacity w x / 2 := hqhat_offC x hxC\n      have hq0 : 0 \u2264 q x := (hq_range x).1\n      have hqcap : q x \u2264 capacity w x := (hq_range x).2\n\n      have hmid := midpoint_error (K := K)\n        (a := (0 : K)) (b := capacity w x) (t := q x) hq0 hqcap\n      have hmid' :\n          (q x - capacity w x / 2) ^ 2 \u2264 (capacity w x / 2) ^ 2 := by\n        simpa using hmid\n\n      have hflip :\n          (q x - capacity w x / 2) ^ 2 =\n            (capacity w x / 2 - q x) ^ 2 := by\n        grind\n      have hmid'' :\n          (capacity w x / 2 - q x) ^ 2 \u2264 (capacity w x / 2) ^ 2 := by\n        have h := hmid'\n        simpa [hflip] using h\n\n      have hfinal :\n          (qhat x - q x) ^ 2 \u2264 (capacity w x / 2) ^ 2 := by\n        simpa [hqhat_eq] using hmid''\n\n      have hf :\n          (if x \u2208 B then 0 else (qhat x - q x) ^ 2)\n            = (qhat x - q x) ^ 2 := by\n        simp [hxB]\n      have hg :\n          (if x \u2208 C then 0 else (capacity w x / 2) ^ 2)\n            = (capacity w x / 2) ^ 2 := by\n        simp [hxC]\n      simpa [hf, hg] using hfinal\n\nhave hsum := finite_sum_monotone\n  (A := Fin N) (K := K)\n  (xs := List.finRange N)\n  (f := fun x => if x \u2208 B then 0 else (qhat x - q x) ^ 2)\n  (g := fun x => if x \u2208 C then 0 else (capacity w x / 2) ^ 2)\n  hpointwise\n\nsimpa [squaredError, remainingBound] using hsum"
  },
  "source": "import Lean\n\n/- Executable specification, not a reference proof.\nWeighted positive-time first-hit masses are defined by the finite killed-kernel\nrecurrence. The goal quantifies over ordered fields, including the real-valued\ninterpretation; it does not assume reconstruction or uniqueness in a premise. -/\nnamespace MathAILab.HiddenQ\n\nabbrev Matrix (N : Nat) (K : Type) := Fin N \u2192 Fin N \u2192 K\n\ndef sum {A K : Type} [Lean.Grind.Field K] (xs : List A) (f : A \u2192 K) : K :=\n  xs.foldr (fun x acc => f x + acc) 0\n\ndef capacity {N : Nat} {K : Type} [Lean.Grind.Field K] (w : Matrix N K) (x : Fin N) : K :=\n  1 - sum (List.finRange N) (w x)\n\ndef kernel {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (q : Fin N \u2192 K) : Matrix N K :=\n  fun x y => if x = y then capacity w x - q x else w x y\n\ndef firstHit {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (P : Matrix N K) : Nat \u2192 Matrix N K\n  | 0 => fun _ _ => 0\n  | n+1 => fun x y => if n = 0 then P x y else\n      sum (List.finRange N) (fun z => if z = y then 0 else P x z * firstHit P n z y)\n\ndef boundaryMoment {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (B : List (Fin N)) (data : Nat \u2192 Matrix N K) (n : Nat) : Matrix N K :=\n  fun x y => if x \u2208 B \u2227 y \u2208 B then\n    match n with\n    | 0 => if x = y then 1 else 0\n    | k+1 => sum (List.finRange (k+1)) (fun j =>\n        data (j.val+1) x y * boundaryMoment B data (k-j.val) y y)\n    else 0\ntermination_by n\ndecreasing_by omega\n\ndef truncateData {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (B : List (Fin N)) (H : Nat) (data : Nat \u2192 Matrix N K) : Nat \u2192 Matrix N K :=\n  fun n x y => if n \u2264 H \u2227 x \u2208 B \u2227 y \u2208 B then data n x y else 0\n\ndef knownRow {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (M : Nat \u2192 Matrix N K) (u t : Fin N) : K :=\n  if u = t then M 1 u u else w u t\n\ndef crossEntry {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) (M : Nat \u2192 Matrix N K)\n    (u v : Fin N) (n : Nat) (z : Fin N) : K :=\n  (M (n+1) u z - sum C (fun t => knownRow w M u t * M n t z)) / w u v\n\ndef extendMoments {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) (M : Nat \u2192 Matrix N K)\n    (u v : Fin N) : Nat \u2192 Matrix N K := fun n x y =>\n  if x = v then\n    if y = v then\n      (crossEntry w C M u v (n+1) u -\n        sum C (fun t => knownRow w M u t * crossEntry w C M u v n t)) / w u v\n    else crossEntry w C M u v n y\n  else if y = v then crossEntry w C M u v n x else M n x y\n\ndef propagate {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) (M : Nat \u2192 Matrix N K) :\n    List (Fin N \u00d7 Fin N) \u2192 List (Fin N) \u00d7 (Nat \u2192 Matrix N K)\n  | [] => (C, M)\n  | (u,v)::rest => propagate w (v::C) (extendMoments w C M u v) rest\n\ndef validForcing {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) : List (Fin N \u00d7 Fin N) \u2192 Prop\n  | [] => \u2200 x, x \u2208 C\n  | (u,v)::rest => u \u2208 C \u2227 v \u2209 C \u2227 w u v \u2260 0 \u2227\n      (\u2200 z, z \u2209 C \u2192 z \u2260 v \u2192 w u z = 0) \u2227 validForcing w (v::C) rest\n\ndef recoveredState {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (B : List (Fin N)) (data : Nat \u2192 Matrix N K)\n    (T : Nat) (forces : List (Fin N \u00d7 Fin N)) :=\n  propagate w B (boundaryMoment B (truncateData B (2*T-1) data)) (forces.take (T-1))\n\ndef estimate {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (B : List (Fin N)) (knownQ : Fin N \u2192 K)\n    (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)) : Fin N \u2192 K :=\n  let recovered := recoveredState w B data T forces\n  fun x => if x \u2208 B then knownQ x else if x \u2208 recovered.1 then\n    capacity w x - recovered.2 1 x x else capacity w x / 2\n\ndef squaredError {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (B : List (Fin N)) (qhat q : Fin N \u2192 K) : K :=\n  sum (List.finRange N) (fun x => if x \u2208 B then 0 else (qhat x-q x)^2)\n\ndef remainingBound {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) : K :=\n  sum (List.finRange N) (fun x => if x \u2208 C then 0 else (capacity w x/2)^2)\n\nend MathAILab.HiddenQ\n\nnamespace MathAILab\nopen HiddenQ\n\n/-- Complete zero-forcing reconstruction target. There is deliberately no proof here. -/\ndef HiddenQRecoveryGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] [LE K] [LT K]\n    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]\n    (w : Matrix N K) (B : List (Fin N)) (q knownQ : Fin N \u2192 K)\n    (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    B.Nodup \u2192 B \u2260 [] \u2192\n    (\u2200 x, w x x = 0) \u2192 (\u2200 x y, w x y = w y x) \u2192\n    (\u2200 x y, 0 \u2264 w x y) \u2192 (\u2200 x, 0 \u2264 capacity w x) \u2192\n    (\u2200 x, 0 \u2264 q x \u2227 q x \u2264 capacity w x) \u2192\n    (\u2200 x, x \u2208 B \u2192 knownQ x = q x) \u2192\n    validForcing w B forces \u2192 1 \u2264 T \u2192\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 2*T-1 \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192\n      data n x y = firstHit (kernel w q) n x y) \u2192\n    let recovered := recoveredState w B data T forces\n    let qhat := estimate w B knownQ data T forces\n    (\u2200 x, x \u2208 recovered.1 \u2192 qhat x = q x) \u2227\n    squaredError B qhat q \u2264 remainingBound w recovered.1 \u2227\n    (forces.length < T \u2192 \u2200 x, qhat x = q x)\n\n\nend MathAILab\n\nnamespace MathAILab\ndef MidpointErrorGoal : Prop :=\n  \u2200 (K : Type) [Lean.Grind.Field K] [LE K] [LT K]\n    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]\n    (a b t : K), a \u2264 t \u2192 t \u2264 b \u2192 (t-(a+b)/2)^2 \u2264 ((b-a)/2)^2\nend MathAILab\n\n/- This file is concatenated after HiddenQTarget.lean by q_obligations.py.\nIt supplies definitions and proof obligations, not assumed facts or proofs.\noccupancyMoment P n is the ordinary n-step kernel P^n. It is deliberately\ndifferent from firstHit P n, which counts first positive hits/returns only. -/\nnamespace MathAILab.HiddenQ\n\ndef occupancyMoment {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (P : Matrix N K) : Nat \u2192 Matrix N K\n  | 0 => fun x y => if x = y then 1 else 0\n  | n+1 => fun x y => sum (List.finRange N) (fun z => P x z * occupancyMoment P n z y)\n\ndef MomentInvariant {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (P : Matrix N K) (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (H : Nat) : Prop :=\n  \u2200 n, n \u2264 H \u2192 \u2200 x, x \u2208 C \u2192 \u2200 y, y \u2208 C \u2192 M n x y = occupancyMoment P n x y\n\n/-- A locally valid forcing list, with no terminal spanning requirement. -/\ndef ForcingPrefix {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) : List (Fin N \u00d7 Fin N) \u2192 Prop\n  | [] => True\n  | (u,v)::rest => u \u2208 C \u2227 v \u2209 C \u2227 w u v \u2260 0 \u2227\n      (\u2200 z, z \u2209 C \u2192 z \u2260 v \u2192 w u z = 0) \u2227 ForcingPrefix w (v::C) rest\n\nend MathAILab.HiddenQ\n\nnamespace MathAILab\nopen HiddenQ\n\n-- BEGIN q-kernel-diagonal\ndef KernelDiagonalGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N \u2192 K) (x : Fin N),\n    firstHit (kernel w q) 1 x x = capacity w x - q x\n-- END q-kernel-diagonal\n\n-- BEGIN q-data-truncation\ndef DataTruncationGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (B : List (Fin N))\n    (H : Nat) (data : Nat \u2192 Matrix N K) (n : Nat) (x y : Fin N),\n    n \u2264 H \u2192 x \u2208 B \u2192 y \u2208 B \u2192 truncateData B H data n x y = data n x y\n-- END q-data-truncation\n\n-- BEGIN q-finite-sum-congr\ndef FiniteSumCongrGoal : Prop :=\n  \u2200 (A K : Type) [Lean.Grind.Field K] (xs : List A) (f g : A \u2192 K),\n    (\u2200 x, x \u2208 xs \u2192 f x = g x) \u2192 sum xs f = sum xs g\n-- END q-finite-sum-congr\n\n-- BEGIN q-finite-sum-linear\ndef FiniteSumLinearGoal : Prop :=\n  \u2200 (A K : Type) [Lean.Grind.Field K] (xs : List A) (f g : A \u2192 K) (a : K),\n    sum xs (fun x => f x + g x) = sum xs f + sum xs g \u2227\n    sum xs (fun x => a * f x) = a * sum xs f \u2227\n    sum xs (fun x => f x * a) = sum xs f * a\n-- END q-finite-sum-linear\n\n-- BEGIN q-finite-sum-swap\ndef FiniteSumSwapGoal : Prop :=\n  \u2200 (A D K : Type) [Lean.Grind.Field K] (xs : List A) (ys : List D) (f : A \u2192 D \u2192 K),\n    sum xs (fun x => sum ys (f x)) = sum ys (fun y => sum xs (fun x => f x y))\n-- END q-finite-sum-swap\n\n-- BEGIN q-finite-sum-monotone\ndef FiniteSumMonotoneGoal : Prop :=\n  \u2200 (A K : Type) [Lean.Grind.Field K] [LE K] [LT K]\n    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]\n    (xs : List A) (f g : A \u2192 K),\n    (\u2200 x, x \u2208 xs \u2192 f x \u2264 g x) \u2192 sum xs f \u2264 sum xs g\n-- END q-finite-sum-monotone\n\n-- BEGIN q-finite-sum-delta\ndef FiniteSumDeltaGoal : Prop :=\n  \u2200 (A K : Type) [DecidableEq A] [Lean.Grind.Field K]\n    (xs : List A) (x : A) (f : A \u2192 K), xs.Nodup \u2192 x \u2208 xs \u2192\n    sum xs (fun y => if y = x then f y else 0) = f x\n-- END q-finite-sum-delta\n\n-- BEGIN q-finite-sum-support\ndef FiniteSumSupportGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K]\n    (C : List (Fin N)) (v : Fin N) (f : Fin N \u2192 K),\n    C.Nodup \u2192 v \u2209 C \u2192 (\u2200 z, z \u2209 C \u2192 z \u2260 v \u2192 f z = 0) \u2192\n    sum (List.finRange N) f = sum C f + f v\n-- END q-finite-sum-support\n\n-- BEGIN q-occupancy-zero-one\ndef OccupancyZeroOneGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K) (x y : Fin N),\n    occupancyMoment P 0 x y = (if x = y then 1 else 0) \u2227 occupancyMoment P 1 x y = P x y\n-- END q-occupancy-zero-one\n\n-- BEGIN q-occupancy-right-recurrence\ndef OccupancyRightRecurrenceGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K) (n : Nat) (x y : Fin N),\n    occupancyMoment P (n+1) x y =\n      sum (List.finRange N) (fun z => occupancyMoment P n x z * P z y)\n-- END q-occupancy-right-recurrence\n\n-- BEGIN q-occupancy-symmetry\ndef OccupancySymmetryGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K),\n    (\u2200 x y, P x y = P y x) \u2192 \u2200 n x y, occupancyMoment P n x y = occupancyMoment P n y x\n-- END q-occupancy-symmetry\n\n-- BEGIN q-first-hit-renewal\ndef FirstHitRenewalGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K) (n : Nat) (x y : Fin N),\n    occupancyMoment P (n+1) x y = sum (List.finRange (n+1)) (fun j =>\n      firstHit P (j.val+1) x y * occupancyMoment P (n-j.val) y y)\n-- END q-first-hit-renewal\n\n-- BEGIN q-boundary-renewal\ndef BoundaryRenewalGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K)\n    (B : List (Fin N)) (data : Nat \u2192 Matrix N K) (H : Nat),\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 H \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192 data n x y = firstHit P n x y) \u2192\n    MomentInvariant P B (boundaryMoment B (truncateData B H data)) H\n-- END q-boundary-renewal\n\n-- BEGIN q-propagate-contains\ndef PropagateContainsGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K)\n    (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (forces : List (Fin N \u00d7 Fin N)),\n    \u2200 x, x \u2208 C \u2192 x \u2208 (propagate w C M forces).1\n-- END q-propagate-contains\n\n-- BEGIN q-forcing-prefix\ndef ForcingPrefixGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K)\n    (C : List (Fin N)) (forces : List (Fin N \u00d7 Fin N)) (k : Nat),\n    validForcing w C forces \u2192 ForcingPrefix w C (forces.take k)\n-- END q-forcing-prefix\n\n-- BEGIN q-horizon-budget\ndef HorizonBudgetGoal : Prop :=\n  \u2200 (A : Type) (forces : List A) (T : Nat), 1 \u2264 T \u2192\n    2 * (forces.take (T-1)).length + 1 \u2264 2*T-1 \u2227\n    1 \u2264 2*T-1 - 2 * (forces.take (T-1)).length\n-- END q-horizon-budget\n\n-- BEGIN q-cross-recovery\ndef CrossRecoveryGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N \u2192 K)\n    (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (H : Nat) (u v : Fin N),\n    C.Nodup \u2192 u \u2208 C \u2192 v \u2209 C \u2192 w u v \u2260 0 \u2192\n    (\u2200 z, z \u2209 C \u2192 z \u2260 v \u2192 w u z = 0) \u2192\n    MomentInvariant (kernel w q) C M H \u2192\n    \u2200 n, n+1 \u2264 H \u2192 \u2200 z, z \u2208 C \u2192\n      crossEntry w C M u v n z = occupancyMoment (kernel w q) n v z\n-- END q-cross-recovery\n\n-- BEGIN q-single-forcing-step\ndef SingleForcingStepGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N \u2192 K)\n    (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (H : Nat) (u v : Fin N),\n    C.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192\n    u \u2208 C \u2192 v \u2209 C \u2192 w u v \u2260 0 \u2192\n    (\u2200 z, z \u2209 C \u2192 z \u2260 v \u2192 w u z = 0) \u2192 2 \u2264 H \u2192\n    MomentInvariant (kernel w q) C M H \u2192\n    (v::C).Nodup \u2227 MomentInvariant (kernel w q) (v::C) (extendMoments w C M u v) (H-2)\n-- END q-single-forcing-step\n\n-- BEGIN q-propagation-invariant\ndef PropagationInvariantGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N \u2192 K)\n    (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (H : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    C.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192 ForcingPrefix w C forces \u2192\n    2 * forces.length \u2264 H \u2192 MomentInvariant (kernel w q) C M H \u2192\n    let result := propagate w C M forces\n    result.1.Nodup \u2227 (\u2200 x, x \u2208 C \u2192 x \u2208 result.1) \u2227\n      MomentInvariant (kernel w q) result.1 result.2 (H - 2 * forces.length)\n-- END q-propagation-invariant\n\n-- BEGIN q-recovered-moment-invariant\ndef RecoveredMomentInvariantGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N \u2192 K)\n    (B : List (Fin N)) (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    B.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192 validForcing w B forces \u2192 1 \u2264 T \u2192\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 2*T-1 \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192 data n x y = firstHit (kernel w q) n x y) \u2192\n    let result := recoveredState w B data T forces\n    (\u2200 x, x \u2208 B \u2192 x \u2208 result.1) \u2227\n      MomentInvariant (kernel w q) result.1 result.2 (2*T-1 - 2*(forces.take (T-1)).length) \u2227\n      (\u2200 x, x \u2208 result.1 \u2192 result.2 1 x x = capacity w x - q x)\n-- END q-recovered-moment-invariant\n\n-- BEGIN q-recovered-reconstruction\ndef RecoveredReconstructionGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q knownQ : Fin N \u2192 K)\n    (B : List (Fin N)) (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    B.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192 validForcing w B forces \u2192 1 \u2264 T \u2192\n    (\u2200 x, x \u2208 B \u2192 knownQ x = q x) \u2192\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 2*T-1 \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192 data n x y = firstHit (kernel w q) n x y) \u2192\n    \u2200 x, x \u2208 (recoveredState w B data T forces).1 \u2192 estimate w B knownQ data T forces x = q x\n-- END q-recovered-reconstruction\n\n-- BEGIN q-summed-midpoint-bound\ndef SummedMidpointBoundGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] [LE K] [LT K]\n    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]\n    (w : Matrix N K) (B C : List (Fin N)) (qhat q : Fin N \u2192 K),\n    (\u2200 x, x \u2208 B \u2192 x \u2208 C) \u2192 (\u2200 x, 0 \u2264 q x \u2227 q x \u2264 capacity w x) \u2192\n    (\u2200 x, x \u2208 C \u2192 qhat x = q x) \u2192 (\u2200 x, x \u2209 C \u2192 qhat x = capacity w x / 2) \u2192\n    squaredError B qhat q \u2264 remainingBound w C\n-- END q-summed-midpoint-bound\n\n-- BEGIN q-recovered-error-bound\ndef RecoveredErrorBoundGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] [LE K] [LT K]\n    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]\n    (w : Matrix N K) (q knownQ : Fin N \u2192 K) (B : List (Fin N))\n    (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    B.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192 validForcing w B forces \u2192 1 \u2264 T \u2192\n    (\u2200 x, 0 \u2264 q x \u2227 q x \u2264 capacity w x) \u2192 (\u2200 x, x \u2208 B \u2192 knownQ x = q x) \u2192\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 2*T-1 \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192 data n x y = firstHit (kernel w q) n x y) \u2192\n    squaredError B (estimate w B knownQ data T forces) q \u2264 remainingBound w (recoveredState w B data T forces).1\n-- END q-recovered-error-bound\n\n-- BEGIN q-forcing-coverage\ndef ForcingCoverageGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K)\n    (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (forces : List (Fin N \u00d7 Fin N)),\n    validForcing w C forces \u2192 \u2200 x, x \u2208 (propagate w C M forces).1\n-- END q-forcing-coverage\n\n-- BEGIN q-full-recovery\ndef FullRecoveryGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q knownQ : Fin N \u2192 K)\n    (B : List (Fin N)) (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    B.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192 validForcing w B forces \u2192 1 \u2264 T \u2192\n    (\u2200 x, x \u2208 B \u2192 knownQ x = q x) \u2192\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 2*T-1 \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192 data n x y = firstHit (kernel w q) n x y) \u2192\n    forces.length < T \u2192 \u2200 x, estimate w B knownQ data T forces x = q x\n-- END q-full-recovery\n\nend MathAILab\n\n\n                                                                  \n                                                                            \n                                                                         \n                                                                            \nnamespace MathAILab.HiddenQProof\n\nopen MathAILab.HiddenQ\n\nvariable {A D K : Type} [Lean.Grind.Field K]\n\n@[simp] theorem sum_nil (f : A \u2192 K) : sum [] f = 0 := rfl\n\n@[simp] theorem sum_cons (a : A) (xs : List A) (f : A \u2192 K) :\n    sum (a::xs) f = f a + sum xs f := rfl\n\ntheorem sum_congr (xs : List A) (f g : A \u2192 K)\n    (h : \u2200 x, x \u2208 xs \u2192 f x = g x) : sum xs f = sum xs g := by\n  induction xs with\n  | nil => rfl\n  | cons a xs ih =>\n    rw [sum_cons, sum_cons, h a (List.mem_cons_self)]\n    rw [ih (fun x hx => h x (List.mem_cons_of_mem a hx))]\n\n@[simp] theorem sum_zero (xs : List A) : sum xs (fun _ => (0 : K)) = 0 := by\n  induction xs with\n  | nil => rfl\n  | cons a xs ih => rw [sum_cons, ih]; grind\n\ntheorem sum_add (xs : List A) (f g : A \u2192 K) :\n    sum xs (fun x => f x + g x) = sum xs f + sum xs g := by\n  induction xs with\n  | nil => simp only [sum_nil]; grind\n  | cons a xs ih => simp only [sum_cons]; rw [ih]; grind\n\ntheorem sum_mul_left (xs : List A) (a : K) (f : A \u2192 K) :\n    sum xs (fun x => a * f x) = a * sum xs f := by\n  induction xs with\n  | nil => simp only [sum_nil]; grind\n  | cons x xs ih => simp only [sum_cons]; rw [ih]; grind\n\ntheorem sum_mul_right (xs : List A) (a : K) (f : A \u2192 K) :\n    sum xs (fun x => f x * a) = sum xs f * a := by\n  induction xs with\n  | nil => simp only [sum_nil]; grind\n  | cons x xs ih => simp only [sum_cons]; rw [ih]; grind\n\ntheorem sum_swap (xs : List A) (ys : List D) (f : A \u2192 D \u2192 K) :\n    sum xs (fun x => sum ys (f x)) = sum ys (fun y => sum xs (fun x => f x y)) := by\n  induction xs with\n  | nil => simp only [sum_nil, sum_zero]\n  | cons a xs ih =>\n    simp only [sum_cons]\n    rw [sum_add, ih]\n\ntheorem sum_delta_or_zero [DecidableEq A] (xs : List A) (hn : xs.Nodup)\n    (x : A) (f : A \u2192 K) :\n    sum xs (fun y => if y = x then f y else 0) = if x \u2208 xs then f x else 0 := by\n  induction xs with\n  | nil => simp only [sum_nil, List.not_mem_nil, ite_false]\n  | cons a xs ih =>\n    have ha : a \u2209 xs := (List.nodup_cons.mp hn).1\n    have ht : xs.Nodup := (List.nodup_cons.mp hn).2\n    rw [sum_cons, ih ht]\n    by_cases hax : a = x\n    \u00b7 subst a\n      simp [ha] <;> grind\n    \u00b7 by_cases hx : x \u2208 xs\n      \u00b7 have hc : x \u2208 a::xs := List.mem_cons_of_mem a hx\n        simp [hax, hx, hc] <;> grind\n      \u00b7 have hc : x \u2209 a::xs := by\n          intro hmem\n          rcases List.mem_cons.mp hmem with heq | htail\n          \u00b7 exact hax heq.symm\n          \u00b7 exact hx htail\n        simp [hax, hx, hc] <;> grind\n\ntheorem sum_delta [DecidableEq A] (xs : List A) (hn : xs.Nodup)\n    (x : A) (hx : x \u2208 xs) (f : A \u2192 K) :\n    sum xs (fun y => if y = x then f y else 0) = f x := by\n  rw [sum_delta_or_zero xs hn x f, ite_eq_left hx]\n\ntheorem finRange_nodup (N : Nat) : (List.finRange N).Nodup := by\n  apply List.nodup_iff_eq_of_getElem_eq.mpr\n  intro i j hi hj hij\n  have hv := congrArg Fin.val hij\n  simpa using hv\n\ntheorem sum_support_split {N : Nat} (C : List (Fin N)) (v : Fin N)\n    (f : Fin N \u2192 K) (hn : C.Nodup) (hv : v \u2209 C)\n    (hs : \u2200 z, z \u2209 C \u2192 z \u2260 v \u2192 f z = 0) :\n    sum (List.finRange N) f = sum C f + f v := by\n  have pointwise : \u2200 z, z \u2208 List.finRange N \u2192\n      f z = sum C (fun x => if z = x then f z else 0) + (if z = v then f z else 0) := by\n    intro z hz\n    have hindicator : sum C (fun x => if z = x then f z else 0) =\n        if z \u2208 C then f z else 0 := by\n      have hswap : sum C (fun x => if z = x then f z else 0) =\n          sum C (fun x => if x = z then f x else 0) := by\n        apply sum_congr\n        intro x hx\n        by_cases hzx : z = x\n        \u00b7 subst x; rfl\n        \u00b7 have hxz : x \u2260 z := fun heq => hzx heq.symm\n          simp [hzx, hxz]\n      rw [hswap, sum_delta_or_zero C hn z f]\n    rw [hindicator]\n    by_cases hzC : z \u2208 C\n    \u00b7 have hzv : z \u2260 v := by intro heq; subst z; exact hv hzC\n      simp [hzC, hzv] <;> grind\n    \u00b7 by_cases hzv : z = v\n      \u00b7 simp [hzv] <;> grind\n      \u00b7 rw [ite_eq_right hzC, ite_eq_right hzv, hs z hzC hzv]\n        grind\n  rw [sum_congr (List.finRange N) f _ pointwise, sum_add, sum_swap]\n  have first : sum C (fun x => sum (List.finRange N) (fun z => if z = x then f z else 0)) = sum C f := by\n    apply sum_congr\n    intro x hx\n    exact sum_delta (List.finRange N) (finRange_nodup N) x (List.mem_finRange x) f\n  rw [first, sum_delta (List.finRange N) (finRange_nodup N) v (List.mem_finRange v) f]\n\nend MathAILab.HiddenQProof\n\n\n                                                                                \nnamespace MathAILab.HiddenQProof\n\nopen MathAILab.HiddenQ\n\nvariable {N : Nat} {K : Type} [Lean.Grind.Field K]\n\ntheorem occupancy_one (P : Matrix N K) (x y : Fin N) :\n    occupancyMoment P 1 x y = P x y := by\n  change sum (List.finRange N) (fun z => P x z * (if z = y then 1 else 0)) = P x y\n  calc\n    _ = sum (List.finRange N) (fun z => if z = y then P x z else 0) := by\n      apply sum_congr\n      intro z hz\n      by_cases hzy : z = y\n      \u00b7 rw [ite_eq_left hzy, ite_eq_left hzy]; grind\n      \u00b7 rw [ite_eq_right hzy, ite_eq_right hzy]; grind\n    _ = P x y := sum_delta (List.finRange N) (finRange_nodup N) y (List.mem_finRange y) (P x)\n\ntheorem occupancy_zero_one : MathAILab.OccupancyZeroOneGoal := by\n  intro N K fieldInstance P x y\n  constructor\n  \u00b7 rfl\n  \u00b7 exact occupancy_one P x y\n\ntheorem occupancy_right (P : Matrix N K) (n : Nat) :\n    \u2200 x y, occupancyMoment P (n+1) x y =\n      sum (List.finRange N) (fun z => occupancyMoment P n x z * P z y) := by\n  induction n with\n  | zero =>\n    intro x y\n    rw [occupancy_one]\n    have hcongr : sum (List.finRange N) (fun z => occupancyMoment P 0 x z * P z y) =\n        sum (List.finRange N) (fun z => if z = x then P z y else 0) := by\n      apply sum_congr\n      intro z hz\n      change (if x = z then 1 else 0) * P z y = if z = x then P z y else 0\n      by_cases hxz : x = z\n      \u00b7 subst z\n        simp only [ite_true]\n        grind\n      \u00b7 have hzx : z \u2260 x := fun h => hxz h.symm\n        rw [ite_eq_right hxz, ite_eq_right hzx]\n        grind\n    rw [hcongr, sum_delta (List.finRange N) (finRange_nodup N) x (List.mem_finRange x) (fun z => P z y)]\n  | succ n ih =>\n    intro x y\n    change sum (List.finRange N) (fun z => P x z * occupancyMoment P (n+1) z y) = _\n    calc\n      _ = sum (List.finRange N) (fun z => sum (List.finRange N)\n          (fun t => (P x z * occupancyMoment P n z t) * P t y)) := by\n        apply sum_congr\n        intro z hz\n        rw [ih z y, \u2190 sum_mul_left]\n        apply sum_congr\n        intro t ht\n        grind\n      _ = sum (List.finRange N) (fun t => sum (List.finRange N)\n          (fun z => (P x z * occupancyMoment P n z t) * P t y)) := sum_swap _ _ _\n      _ = sum (List.finRange N) (fun t => occupancyMoment P (n+1) x t * P t y) := by\n        apply sum_congr\n        intro t ht\n        rw [sum_mul_right]\n        rfl\n\ntheorem occupancy_right_recurrence : MathAILab.OccupancyRightRecurrenceGoal := by\n  intro N K fieldInstance P n x y\n  exact occupancy_right P n x y\n\ntheorem occupancy_symmetry : MathAILab.OccupancySymmetryGoal := by\n  intro N K fieldInstance P hsym n\n  induction n with\n  | zero =>\n    intro x y\n    change (if x = y then 1 else 0) = (if y = x then 1 else 0)\n    by_cases hxy : x = y\n    \u00b7 subst y; rfl\n    \u00b7 have hyx : y \u2260 x := fun h => hxy h.symm\n      rw [ite_eq_right hxy, ite_eq_right hyx]\n  | succ n ih =>\n    intro x y\n    rw [occupancy_right P n y x]\n    change sum (List.finRange N) (fun z => P x z * occupancyMoment P n z y) = _\n    apply sum_congr\n    intro z hz\n    rw [ih z y, hsym x z]\n    grind\n\nend MathAILab.HiddenQProof\n\n\n                                                                              \n                                                                                 \nnamespace MathAILab.HiddenQProof\nopen MathAILab HiddenQ\n\ntheorem isolate_nonzero {K : Type} [Lean.Grind.Field K]\n    (a b c d : K) (ha : a \u2260 0) (heq : c = b + a * d) :\n    (c - b) / a = d := by\n  grind\n\ntheorem knownRow_eq {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (q : Fin N \u2192 K) (C : List (Fin N))\n    (M : Nat \u2192 Matrix N K) (H : Nat) (u t : Fin N)\n    (hfirst : OccupancyZeroOneGoal) (hH : 1 \u2264 H)\n    (hu : u \u2208 C) (hM : MomentInvariant (kernel w q) C M H) :\n    knownRow w M u t = kernel w q u t := by\n  have hdiag := hM 1 hH u hu u hu\n  have hone := (hfirst N K (kernel w q) u u).2\n  unfold knownRow kernel\n  by_cases h : u = t\n  \u00b7 subst t\n    simpa [kernel] using hdiag.trans hone\n  \u00b7 simp [h]\n\ntheorem crossRecovery_of_prerequisites\n    (hsupport : FiniteSumSupportGoal) (hfirst : OccupancyZeroOneGoal)\n    (hcongr : FiniteSumCongrGoal) : CrossRecoveryGoal := by\n  intro N K _ w q C M H u v hC hu hv ha hout hM n hn z hz\n  have hH : 1 \u2264 H := by omega\n  have hnu : u \u2260 v := by\n    intro h\n    subst v\n    exact hv hu\n  have hrow (t : Fin N) := knownRow_eq w q C M H u t hfirst hH hu hM\n  have hsum : sum C (fun t => knownRow w M u t * M n t z) =\n      sum C (fun t => kernel w q u t * occupancyMoment (kernel w q) n t z) := by\n    apply hcongr\n    intro t ht\n    rw [hrow t, hM n (by omega) t ht z hz]\n  have hvanish : \u2200 t, t \u2209 C \u2192 t \u2260 v \u2192\n      kernel w q u t * occupancyMoment (kernel w q) n t z = 0 := by\n    intro t ht htv\n    have hut : u \u2260 t := by\n      intro h\n      subst t\n      exact ht hu\n    have hw := hout t ht htv\n    simp [kernel, hut, hw]\n    grind\n  have hsplit := hsupport N K C v\n    (fun t => kernel w q u t * occupancyMoment (kernel w q) n t z) hC hv hvanish\n  have hrec : M (n+1) u z =\n      sum C (fun t => knownRow w M u t * M n t z) +\n        w u v * occupancyMoment (kernel w q) n v z := by\n    rw [hM (n+1) hn u hu z hz]\n    change sum (List.finRange N) (fun t => kernel w q u t * occupancyMoment (kernel w q) n t z) = _\n    rw [hsplit, \u2190 hsum]\n    simp [kernel, hnu]\n  unfold crossEntry\n  exact isolate_nonzero _ _ _ _ ha hrec\n\ntheorem forcing_row_equation {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (hsupport : FiniteSumSupportGoal) (w : Matrix N K) (q : Fin N \u2192 K)\n    (C : List (Fin N)) (u v : Fin N) (hC : C.Nodup) (hu : u \u2208 C)\n    (hv : v \u2209 C) (hout : \u2200 t, t \u2209 C \u2192 t \u2260 v \u2192 w u t = 0)\n    (n : Nat) (z : Fin N) :\n    occupancyMoment (kernel w q) (n+1) u z =\n      sum C (fun t => kernel w q u t * occupancyMoment (kernel w q) n t z) +\n        w u v * occupancyMoment (kernel w q) n v z := by\n  have huv : u \u2260 v := by intro h; subst v; exact hv hu\n  have hvanish : \u2200 t, t \u2209 C \u2192 t \u2260 v \u2192\n      kernel w q u t * occupancyMoment (kernel w q) n t z = 0 := by\n    intro t ht htv\n    have hut : u \u2260 t := by intro h; subst t; exact ht hu\n    have hw := hout t ht htv\n    simp [kernel, hut, hw]\n    grind\n  change sum (List.finRange N) (fun t => kernel w q u t * occupancyMoment (kernel w q) n t z) = _\n  rw [hsupport N K C v _ hC hv hvanish]\n  simp [kernel, huv]\n\ntheorem singleForcingStep_of_prerequisites\n    (hcross : CrossRecoveryGoal) (hsym : OccupancySymmetryGoal)\n    (hsupport : FiniteSumSupportGoal) (hfirst : OccupancyZeroOneGoal)\n    (hcongr : FiniteSumCongrGoal) : SingleForcingStepGoal := by\n  intro N K _ w q C M H u v hC hw hu hv ha hout hH hM\n  have hkernel : \u2200 x y, kernel w q x y = kernel w q y x := by\n    intro x y\n    by_cases hxy : x = y\n    \u00b7 subst y; rfl\n    \u00b7 simp [kernel, hxy, Ne.symm hxy, hw x y]\n  have hsymm := hsym N K (kernel w q) hkernel\n  have hcross' := hcross N K w q C M H u v hC hu hv ha hout hM\n  have hrow (t : Fin N) := knownRow_eq w q C M H u t hfirst (by omega) hu hM\n  have hdiag (n : Nat) (hn : n+2 \u2264 H) :\n      (crossEntry w C M u v (n+1) u -\n        sum C (fun t => knownRow w M u t * crossEntry w C M u v n t)) / w u v =\n          occupancyMoment (kernel w q) n v v := by\n    have hleft : crossEntry w C M u v (n+1) u = occupancyMoment (kernel w q) (n+1) u v := by\n      rw [hcross' (n+1) (by omega) u hu, hsymm (n+1) v u]\n    have hsum : sum C (fun t => knownRow w M u t * crossEntry w C M u v n t) =\n        sum C (fun t => kernel w q u t * occupancyMoment (kernel w q) n t v) := by\n      apply hcongr\n      intro t ht\n      rw [hrow t, hcross' n (by omega) t ht, hsymm n v t]\n    rw [hleft, hsum]\n    exact isolate_nonzero _ _ _ _ ha (forcing_row_equation hsupport w q C u v hC hu hv hout n v)\n  constructor\n  \u00b7 exact List.nodup_cons.mpr \u27e8hv, hC\u27e9\n  \u00b7 intro n hn x hx y hy\n    have hn2 : n+2 \u2264 H := by omega\n    by_cases hxv : x = v\n    \u00b7 subst x\n      by_cases hyv : y = v\n      \u00b7 subst y\n        simpa [extendMoments] using hdiag n hn2\n      \u00b7 have hyC : y \u2208 C := (List.mem_cons.mp hy).resolve_left hyv\n        simpa [extendMoments, hyv] using hcross' n (by omega) y hyC\n    \u00b7 have hxC : x \u2208 C := (List.mem_cons.mp hx).resolve_left hxv\n      by_cases hyv : y = v\n      \u00b7 subst y\n        have h := (hcross' n (by omega) x hxC).trans (hsymm n v x)\n        simpa [extendMoments, hxv] using h\n      \u00b7 have hyC : y \u2208 C := (List.mem_cons.mp hy).resolve_left hyv\n        simpa [extendMoments, hxv, hyv] using hM n (by omega) x hxC y hyC\n\ntheorem finite_sum_support : FiniteSumSupportGoal := by\n  intro N K _ C v f hC hv hs\n  exact sum_support_split C v f hC hv hs\n\ntheorem finite_sum_congr : FiniteSumCongrGoal := by\n  intro A K _ xs f g h\n  exact sum_congr xs f g h\n\ntheorem cross_recovery : CrossRecoveryGoal :=\n  crossRecovery_of_prerequisites finite_sum_support occupancy_zero_one finite_sum_congr\n\ntheorem single_forcing_step : SingleForcingStepGoal :=\n  singleForcingStep_of_prerequisites cross_recovery occupancy_symmetry\n    finite_sum_support occupancy_zero_one finite_sum_congr\n\n\nend MathAILab.HiddenQProof\n\n\n                                                                         \n                                                                              \n                                         \nnamespace MathAILab.HiddenQProof\n\nopen MathAILab.HiddenQ\n\nset_option maxHeartbeats 800000\nset_option maxRecDepth 2048\n\nvariable {A D K : Type} [Lean.Grind.Field K]\n\ntheorem renewal_sum_map (xs : List A) (g : A \u2192 D) (f : D \u2192 K) :\n    sum (xs.map g) f = sum xs (fun x => f (g x)) := by\n  induction xs with\n  | nil => rfl\n  | cons x xs ih => simp only [List.map_cons, sum_cons, ih]\n\ntheorem renewal_sum_fin_succ (n : Nat) (f : Fin (n+1) \u2192 K) :\n    sum (List.finRange (n+1)) f =\n      f 0 + sum (List.finRange n) (fun j => f j.succ) := by\n  rw [List.finRange_succ, sum_cons, renewal_sum_map]\n\ntheorem renewal_sum_split {N : Nat} (y : Fin N) (f : Fin N \u2192 K) :\n    sum (List.finRange N) f =\n      f y + sum (List.finRange N) (fun z => if z = y then 0 else f z) := by\n  have split : sum (List.finRange N) f =\n      sum (List.finRange N) (fun z => (if z = y then f z else 0) +\n        (if z = y then 0 else f z)) := by\n    apply sum_congr\n    intro z hz\n    by_cases heq : z = y <;> simp [heq] <;> grind\n  rw [split, sum_add,\n    sum_delta (List.finRange N) (finRange_nodup N) y (List.mem_finRange y) f]\n\ntheorem renewal_occupancy_one {N : Nat} (P : Matrix N K) (x y : Fin N) :\n    occupancyMoment P 1 x y = P x y := by\n  change sum (List.finRange N) (fun z => P x z * (if z = y then 1 else 0)) = P x y\n  have h : sum (List.finRange N) (fun z => P x z * (if z = y then 1 else 0)) =\n      sum (List.finRange N) (fun z => if z = y then P x z else 0) := by\n    apply sum_congr\n    intro z hz\n    by_cases hzy : z = y <;> simp [hzy] <;> grind\n  rw [h, sum_delta (List.finRange N) (finRange_nodup N) y (List.mem_finRange y)]\n\ntheorem first_hit_renewal : MathAILab.FirstHitRenewalGoal := by\n  intro N K _ P n\n  induction n with\n  | zero =>\n    intro x y\n    rw [renewal_occupancy_one, renewal_sum_fin_succ]\n    simp [firstHit, occupancyMoment, sum, List.finRange_zero]\n    grind\n  | succ n ih =>\n    intro x y\n    have hsplit := renewal_sum_split y (fun z => P x z * occupancyMoment P (n+1) z y)\n    have hrec : occupancyMoment P (n+1+1) x y =\n        P x y * occupancyMoment P (n+1) y y +\n          sum (List.finRange N) (fun z => if z = y then 0 else\n            P x z * occupancyMoment P (n+1) z y) := hsplit\n    have hexpand :\n        sum (List.finRange N) (fun z => if z = y then 0 else\n          P x z * occupancyMoment P (n+1) z y) =\n        sum (List.finRange N) (fun z => sum (List.finRange (n+1)) (fun j =>\n          (if z = y then 0 else P x z * firstHit P (j.val+1) z y) *\n            occupancyMoment P (n-j.val) y y)) := by\n      apply sum_congr\n      intro z hz\n      by_cases hzy : z = y\n      \u00b7 simp only [hzy, ite_true]\n        have hz0 : sum (List.finRange (n+1)) (fun j =>\n            (0 : K) * occupancyMoment P (n-j.val) y y) = 0 := by\n          calc\n            _ = sum (List.finRange (n+1)) (fun _ => (0 : K)) := by\n              apply sum_congr\n              intro j hj\n              grind\n            _ = 0 := sum_zero _\n        exact hz0.symm\n      \u00b7 simp only [hzy, ite_false]\n        rw [ih z y, \u2190 sum_mul_left]\n        apply sum_congr\n        intro j hj\n        grind\n    have hcombine :\n        sum (List.finRange (n+1)) (fun j => sum (List.finRange N) (fun z =>\n          (if z = y then 0 else P x z * firstHit P (j.val+1) z y) *\n            occupancyMoment P (n-j.val) y y)) =\n        sum (List.finRange (n+1)) (fun j =>\n          firstHit P (j.val+1+1) x y * occupancyMoment P (n-j.val) y y) := by\n      apply sum_congr\n      intro j hj\n      rw [sum_mul_right]\n      have hjpos : j.val+1 \u2260 0 := by omega\n      simp only [firstHit, hjpos, ite_false]\n    have htail :\n        sum (List.finRange (n+1+1)) (fun j =>\n          firstHit P (j.val+1) x y * occupancyMoment P (n+1-j.val) y y) =\n        P x y * occupancyMoment P (n+1) y y +\n          sum (List.finRange (n+1)) (fun j =>\n            firstHit P (j.val+1+1) x y * occupancyMoment P (n-j.val) y y) := by\n      rw [renewal_sum_fin_succ]\n      simp only [Fin.val_zero, Nat.sub_zero, firstHit, ite_true,\n        Fin.val_succ, Nat.add_sub_add_right]\n    rw [hrec, hexpand, sum_swap, hcombine]\n    exact htail.symm\n\ntheorem boundary_renewal : MathAILab.BoundaryRenewalGoal := by\n  intro N K _ P B data H hdata n\n  induction n using Nat.strongRecOn with\n  | ind n ih =>\n    intro hn x hx y hy\n    cases n with\n    | zero => simp [boundaryMoment, occupancyMoment, hx, hy]\n    | succ k =>\n      rw [boundaryMoment]\n      simp only [hx, hy, and_self, ite_true]\n      rw [first_hit_renewal N K P k x y]\n      apply sum_congr\n      intro j hj\n      have hjH : j.val+1 \u2264 H := by have := j.isLt; omega\n      have ht : truncateData B H data (j.val+1) x y = data (j.val+1) x y := by\n        simp [truncateData, hjH, hx, hy]\n      rw [ht, hdata (j.val+1) (by omega) hjH x hx y hy]\n      rw [ih (k-j.val) (by omega) (by omega) y hy y hy]\n\n\nend MathAILab.HiddenQProof\n\n\n                                                                           \n                                                                                \n                                                                        \n                                                                               \nnamespace MathAILab.HiddenQProof\nopen MathAILab.HiddenQ\n\ntheorem propagate_contains : PropagateContainsGoal := by\n  intro N K field w C M forces\n  induction forces generalizing C M with\n  | nil =>\n    intro x hx\n    exact hx\n  | cons edge rest ih =>\n    rcases edge with \u27e8u, v\u27e9\n    intro x hx\n    exact ih (v :: C) (extendMoments w C M u v) x (List.mem_cons_of_mem v hx)\n\ntheorem forcing_prefix : ForcingPrefixGoal := by\n  intro N K field w C forces k\n  induction k generalizing C forces with\n  | zero =>\n    intro hvalid\n    simp only [List.take_zero, ForcingPrefix]\n  | succ k ih =>\n    cases forces with\n    | nil =>\n      intro hvalid\n      simp only [List.take_nil, ForcingPrefix]\n    | cons edge rest =>\n      rcases edge with \u27e8u, v\u27e9\n      intro hvalid\n      rcases hvalid with \u27e8hu, hv, ha, hzero, hrest\u27e9\n      simp only [List.take_succ_cons, ForcingPrefix]\n      exact \u27e8hu, hv, ha, hzero, ih (v :: C) rest hrest\u27e9\n\ntheorem horizon_budget : HorizonBudgetGoal := by\n  intro A forces T hT\n  have hlength : (forces.take (T - 1)).length \u2264 T - 1 := by\n    rw [List.length_take]\n    exact Nat.min_le_left _ _\n  omega\n\ntheorem forcing_coverage : ForcingCoverageGoal := by\n  intro N K field w C M forces\n  induction forces generalizing C M with\n  | nil =>\n    intro hvalid x\n    exact hvalid x\n  | cons edge rest ih =>\n    rcases edge with \u27e8u, v\u27e9\n    intro hvalid\n    exact ih (v :: C) (extendMoments w C M u v) hvalid.2.2.2.2\n\n                                                                              \n                                                                              \ntheorem propagation_invariant_of_step\n    (single_step : SingleForcingStepGoal) : PropagationInvariantGoal := by\n  intro N K field w q C M H forces\n  induction forces generalizing C M H with\n  | nil =>\n    intro hnodup hsym hprefix hbudget hM\n    refine \u27e8hnodup, ?_, ?_\u27e9\n    \u00b7 intro x hx\n      exact hx\n    \u00b7 exact hM\n  | cons edge rest ih =>\n    rcases edge with \u27e8u, v\u27e9\n    intro hnodup hsym hprefix hbudget hM\n    rcases hprefix with \u27e8hu, hv, ha, hzero, hrest\u27e9\n    have hH : 2 \u2264 H := by\n      simp only [List.length_cons] at hbudget\n      omega\n    have hstep := single_step N K w q C M H u v\n      hnodup hsym hu hv ha hzero hH hM\n    have hremaining : 2 * rest.length \u2264 H - 2 := by\n      simp only [List.length_cons] at hbudget\n      omega\n    have hind := ih (v :: C) (extendMoments w C M u v) (H - 2)\n      hstep.1 hsym hrest hremaining hstep.2\n    have hindex : (H - 2) - 2 * rest.length = H - 2 * (rest.length + 1) := by\n      omega\n    refine \u27e8hind.1, ?_, ?_\u27e9\n    \u00b7 intro x hx\n      exact hind.2.1 x (List.mem_cons_of_mem v hx)\n    \u00b7 simpa only [propagate, List.length_cons, hindex] using hind.2.2\n\ntheorem recovered_contains\n    {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (B : List (Fin N)) (data : Nat \u2192 Matrix N K)\n    (T : Nat) (forces : List (Fin N \u00d7 Fin N)) :\n    \u2200 x, x \u2208 B \u2192 x \u2208 (recoveredState w B data T forces).1 := by\n  exact propagate_contains N K w B (boundaryMoment B (truncateData B (2*T-1) data))\n    (forces.take (T-1))\n\ntheorem recovered_coverage\n    {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (B : List (Fin N)) (data : Nat \u2192 Matrix N K)\n    (T : Nat) (forces : List (Fin N \u00d7 Fin N))\n    (hvalid : validForcing w B forces) (hfull : forces.length < T) :\n    \u2200 x, x \u2208 (recoveredState w B data T forces).1 := by\n  unfold recoveredState\n  rw [List.take_of_length_le (by omega)]\n  exact forcing_coverage N K w B (boundaryMoment B (truncateData B (2*T-1) data)) forces hvalid\n\n                                                                            \n                                                                                 \n\ntheorem midpoint_error : MidpointErrorGoal := by\n  intro K fieldInstance leInstance ltInstance linearOrder lawfulLT orderedRing a b t hat htb\n  have h1 : 0 \u2264 t - a := by\n    have : a \u2264 t := hat\n    grind\n  have h2 : 0 \u2264 b - t := by\n    have : t \u2264 b := htb\n    grind\n  have hnonneg : 0 \u2264 (t - a) * (b - t) := by\n    apply Lean.Grind.OrderedRing.mul_nonneg\n    \u00b7 exact h1\n    \u00b7 exact h2\n  have hidentity : ((b - a) / 2)^2 - (t - (a + b) / 2)^2 = (t - a) * (b - t) := by\n    grind\n  have hdiff : 0 \u2264 ((b - a) / 2)^2 - (t - (a + b) / 2)^2 := by\n    simpa [hidentity] using hnonneg\n  have : (t - (a + b) / 2)^2 \u2264 ((b - a) / 2)^2 := by\n    have : 0 \u2264 ((b - a) / 2)^2 - (t - (a + b) / 2)^2 := hdiff\n    grind\n  exact this\n\n                                                                    \ntheorem finite_sum_monotone : FiniteSumMonotoneGoal := by\n  intro A K instField instLE instLT instLin instLaw instOrd xs\n  induction xs with\n  | nil =>\n    intro f g hfg\n    unfold sum\n    simp [List.foldr_nil]\n  | cons x xs ih =>\n    intro f g hfg\n    have hxmem : x \u2208 (x :: xs) := by\n      exact List.mem_cons_self\n    have h_head : f x \u2264 g x := hfg x hxmem\n    have h_tail : \u2200 y, y \u2208 xs \u2192 f y \u2264 g y := by\n      intro y hy\n      have hymem : y \u2208 (x :: xs) := by\n        exact List.mem_cons_of_mem x hy\n      exact hfg y hymem\n    have ih_apply : sum xs f \u2264 sum xs g := ih f g h_tail\n    have hsumf : sum (x :: xs) f = f x + sum xs f := by\n      unfold sum\n      simp [List.foldr_cons]\n    have hsumg : sum (x :: xs) g = g x + sum xs g := by\n      unfold sum\n      simp [List.foldr_cons]\n    rw [hsumf, hsumg]\n    grind\n\n                                                                             \n                                                                           \n\nend MathAILab.HiddenQProof\nopen MathAILab.HiddenQProof\n\nopen MathAILab\nopen MathAILab.HiddenQ\nset_option maxHeartbeats 200000\nset_option maxRecDepth 512\ntheorem MathAILab.candidate : MathAILab.SummedMidpointBoundGoal := by\n  intro N K _ _ _ _ _ _ w B C qhat q hBC hq_range hqhat_onC hqhat_offC\n  \n  have hpointwise :\n      \u2200 x, x \u2208 List.finRange N \u2192\n        (if x \u2208 B then 0 else (qhat x - q x) ^ 2)\n          \u2264 (if x \u2208 C then 0 else (capacity w x / 2) ^ 2) := by\n    intro x hx\n    by_cases hxB : x \u2208 B\n    \u00b7\n      have hxC : x \u2208 C := hBC x hxB\n      have hf : (if x \u2208 B then 0 else (qhat x - q x) ^ 2) = (0 : K) := by\n        simp [hxB]\n      have hg : (if x \u2208 C then 0 else (capacity w x / 2) ^ 2) = (0 : K) := by\n        simp [hxC]\n      have hz : (0 : K) \u2264 0 := by\n        grind\n      simpa [hf, hg] using hz\n    \u00b7\n      by_cases hxC : x \u2208 C\n      \u00b7\n        have hqeq : qhat x = q x := hqhat_onC x hxC\n        have hf_sq :\n            (if x \u2208 B then 0 else (qhat x - q x) ^ 2) = (q x - q x) ^ 2 := by\n          simp [hxB, hqeq]\n        have hzsq : (q x - q x) ^ 2 = (0 : K) := by\n          grind\n        have hf : (if x \u2208 B then 0 else (qhat x - q x) ^ 2) = (0 : K) := by\n          simpa [hf_sq, hzsq]\n        have hg : (if x \u2208 C then 0 else (capacity w x / 2) ^ 2) = (0 : K) := by\n          simp [hxC]\n        have hz : (0 : K) \u2264 0 := by\n          grind\n        simpa [hf, hg] using hz\n      \u00b7\n        have hqhat_eq : qhat x = capacity w x / 2 := hqhat_offC x hxC\n        have hq0 : 0 \u2264 q x := (hq_range x).1\n        have hqcap : q x \u2264 capacity w x := (hq_range x).2\n  \n        have hmid := midpoint_error (K := K)\n          (a := (0 : K)) (b := capacity w x) (t := q x) hq0 hqcap\n        have hmid' :\n            (q x - capacity w x / 2) ^ 2 \u2264 (capacity w x / 2) ^ 2 := by\n          simpa using hmid\n  \n        have hflip :\n            (q x - capacity w x / 2) ^ 2 =\n              (capacity w x / 2 - q x) ^ 2 := by\n          grind\n        have hmid'' :\n            (capacity w x / 2 - q x) ^ 2 \u2264 (capacity w x / 2) ^ 2 := by\n          have h := hmid'\n          simpa [hflip] using h\n  \n        have hfinal :\n            (qhat x - q x) ^ 2 \u2264 (capacity w x / 2) ^ 2 := by\n          simpa [hqhat_eq] using hmid''\n  \n        have hf :\n            (if x \u2208 B then 0 else (qhat x - q x) ^ 2)\n              = (qhat x - q x) ^ 2 := by\n          simp [hxB]\n        have hg :\n            (if x \u2208 C then 0 else (capacity w x / 2) ^ 2)\n              = (capacity w x / 2) ^ 2 := by\n          simp [hxC]\n        simpa [hf, hg] using hfinal\n  \n  have hsum := finite_sum_monotone\n    (A := Fin N) (K := K)\n    (xs := List.finRange N)\n    (f := fun x => if x \u2208 B then 0 else (qhat x - q x) ^ 2)\n    (g := fun x => if x \u2208 C then 0 else (capacity w x / 2) ^ 2)\n    hpointwise\n  \n  simpa [squaredError, remainingBound] using hsum\n\n#print axioms MathAILab.candidate\n",
  "source_sha256": "26f4373a5270fe8b10d23620b8f8e48cf48e385479e9b056c99265378729a47f",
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
    "output": "{\"caption\":\"\",\"data\":\"`simp` already closes the goal\\n\\nHint: Use `simp` instead of `simpa`:\\n  [apply] simp [hf, hg]\\n\\nNote: This linter can be disabled with `set_option linter.unnecessarySimpa false`\",\"endPos\":{\"column\":29,\"line\":1036},\"fileName\":\"Candidate.lean\",\"isSilent\":false,\"keepFullRange\":false,\"kind\":\"linter.unnecessarySimpa\",\"pos\":{\"column\":6,\"line\":1036},\"severity\":\"warning\"}\n{\"caption\":\"\",\"data\":\"`simp` already closes the goal\\n\\nHint: Use `simp` instead of `simpa`:\\n  [apply] simp [hf_sq, hzsq]\\n\\nNote: This linter can be disabled with `set_option linter.unnecessarySimpa false`\",\"endPos\":{\"column\":29,\"line\":1047},\"fileName\":\"Candidate.lean\",\"isSilent\":false,\"keepFullRange\":false,\"kind\":\"linter.unnecessarySimpa\",\"pos\":{\"column\":10,\"line\":1047},\"severity\":\"warning\"}\n{\"caption\":\"\",\"data\":\"`simp` already closes the goal\\n\\nHint: Use `simp` instead of `simpa`:\\n  [apply] simp [hf, hg]\\n\\nNote: This linter can be disabled with `set_option linter.unnecessarySimpa false`\",\"endPos\":{\"column\":31,\"line\":1052},\"fileName\":\"Candidate.lean\",\"isSilent\":false,\"keepFullRange\":false,\"kind\":\"linter.unnecessarySimpa\",\"pos\":{\"column\":8,\"line\":1052},\"severity\":\"warning\"}\n{\"caption\":\"\",\"data\":\"Type mismatch: After simplification, term\\n  hmid\\n has type\\n  (q x - (0 + capacity w x) / 2) ^ 2 \u2264 ((capacity w x - 0) / 2) ^ 2\\nbut is expected to have type\\n  (q x - capacity w x / 2) ^ 2 \u2264 (capacity w x / 2) ^ 2\",\"endPos\":{\"column\":26,\"line\":1062},\"fileName\":\"Candidate.lean\",\"isSilent\":false,\"keepFullRange\":false,\"kind\":\"[anonymous]\",\"pos\":{\"column\":10,\"line\":1062},\"severity\":\"error\"}\n{\"caption\":\"\",\"data\":\"'MathAILab.candidate' depends on axioms: [propext, sorryAx, Classical.choice, Quot.sound]\",\"endPos\":{\"column\":6,\"line\":1096},\"fileName\":\"Candidate.lean\",\"isSilent\":false,\"keepFullRange\":false,\"kind\":\"[anonymous]\",\"pos\":{\"column\":0,\"line\":1096},\"severity\":\"information\"}\n",
    "elapsed_seconds": 2.2848
  },
  "repair_feedback": {
    "category": "proof_obligation",
    "proof_line": 43,
    "failing_step": "simpa using hmid",
    "enclosing_obligation": "(0 : K) \u2264 0",
    "goal": "(0 : K) \u2264 0",
    "local_context": "Type mismatch: After simplification, term\n  hmid\n has type\n  (q x - (0 + capacity w x) / 2) ^ 2 \u2264 ((capacity w x - 0) / 2) ^ 2\nbut is expected to have type\n  (q x - capacity w x / 2) ^ 2 \u2264 (capacity w x / 2) ^ 2",
    "message": "Type mismatch: After simplification, term\n  hmid\n has type\n  (q x - (0 + capacity w x) / 2) ^ 2 \u2264 ((capacity w x - 0) / 2) ^ 2\nbut is expected to have type\n  (q x - capacity w x / 2) ^ 2 \u2264 (capacity w x / 2) ^ 2",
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
      "gap_id": "middle_case_on_C",
      "change": "In the case x \u2209 B and x \u2208 C, the earlier proof left the inequality (q x - q x)^2 \u2264 0 unsolved after simplification. The repair explicitly shows that the local summand on the left equals (q x - q x)^2, proves (q x - q x)^2 = 0 by field reasoning using grind, rewrites the left-hand side to 0, and similarly rewrites the right-hand side (since x \u2208 C) to 0, reducing the goal to 0 \u2264 0, which grind closes.",
      "known_prior_gap": false,
      "prior_gap": null,
      "independently_confirmed": false
    },
    {
      "gap_id": "midpoint_simplification",
      "change": "The use of midpoint_error is kept but clarified: we instantiate it at a = 0, b = capacity w x, t = q x, then use simpa to rewrite (0 + b)/2 and (b - 0)/2 to b/2. This yields a clean inequality centered at capacity w x / 2. We then use grind to show symmetry of squares (q - c/2)^2 = (c/2 - q)^2 and substitute qhat x = capacity w x / 2 to obtain the desired pointwise bound in the x \u2209 C branch.",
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
    "middle_case_on_C",
    "midpoint_simplification"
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
  "input_tokens": 130100,
  "output_tokens": 13717,
  "total_tokens": 143817,
  "metadata_missing_calls": 0
}
```

Prompts, raw model responses, simulator results, and errors are in `events.jsonl`. Iteration snapshots are in `iterations.jsonl`. Self-contained agent training records are in `agent_evaluations.jsonl`. Independent reviews are stored separately.
