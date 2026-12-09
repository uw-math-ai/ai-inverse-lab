# Mathematical research run

Run: `20261130T210821-multi-3b8d138ec7`
Mode: **multi** · Backend: **openrouter**
Status: **completed** · Stop reason: iteration_limit

> Lean certification applies only to the fixed formal target. Agent prose and simulator evidence require separate review.

## Benchmark

Prove addition and both scalar-multiplication identities for the custom finite sum.

## Agent evaluation by iteration

Scores use separate proof and skeptic rubrics. Provisional findings are not established progress. Lean does not validate a skeptic's diagnosis.

| Iteration | Role | Score | Evidence | Change | Tokens | Seconds |
| --- | --- | ---: | --- | --- | ---: | ---: |
| 1 | CA | 1 | provisional | baseline | 27931 | 99.585 |

## Iteration 1

### Claim

MathAILab.FiniteSumLinearGoal, i.e.
∀ (A K : Type) [Lean.Grind.Field K] (xs : List A) (f g : A → K) (a : K),
  sum xs (fun x => f x + g x) = sum xs f + sum xs g ∧
  sum xs (fun x => a * f x) = a * sum xs f ∧
  sum xs (fun x => f x * a) = sum xs f * a.

### Assumptions

- A and K are arbitrary types.
- K carries a Lean.Grind.Field structure (so it is a commutative field-like ring with the usual arithmetic laws available to the `grind` tactic).
- xs is an arbitrary list of elements of A.
- f and g are arbitrary functions A → K.
- a is an arbitrary scalar in K.
- sum is the custom finite sum defined by
  sum xs h = xs.foldr (fun x acc => h x + acc) 0.

### Proposed proof

We prove the three identities simultaneously by induction on the list xs.

Write S(xs, f, g, a) for the conjunction of the three equations

(1)  sum xs (fun x => f x + g x) = sum xs f + sum xs g,
(2)  sum xs (fun x => a * f x) = a * sum xs f,
(3)  sum xs (fun x => f x * a) = sum xs f * a.

**Base case (xs = []):**
By definition, for any h we have
  sum [] h = [].foldr (fun x acc => h x + acc) 0 = 0.
So
  sum [] (fun x => f x + g x) = 0,
  sum [] f = 0,
  sum [] g = 0,
  sum [] (fun x => a * f x) = 0,
  sum [] (fun x => f x * a) = 0.
Thus the three equations become
  0 = 0 + 0,   0 = a * 0,   0 = 0 * a,
which hold in any ring. Hence S([], f, g, a) is true.

**Inductive step (xs = x :: xs):**
Assume S(xs, f, g, a) holds, i.e.
  (i)   sum xs (fun y => f y + g y) = sum xs f + sum xs g,
  (ii)  sum xs (fun y => a * f y) = a * sum xs f,
  (iii) sum xs (fun y => f y * a) = sum xs f * a.
We must prove S(x :: xs, f, g, a).

From the definition of sum and the foldr equations, for any h we have
  sum (x :: xs) h = h x + sum xs h.
Using this with the relevant functions, we obtain:

• For (1):
  sum (x :: xs) (fun y => f y + g y)
    = (f x + g x) + sum xs (fun y => f y + g y)
    = (f x + g x) + (sum xs f + sum xs g)       (by (i)),
while
  sum (x :: xs) f + sum (x :: xs) g
    = (f x + sum xs f) + (g x + sum xs g).
By associativity and commutativity of addition in K, these two expressions are equal, so (1) holds for x :: xs.

• For (2):
  sum (x :: xs) (fun y => a * f y)
    = a * f x + sum xs (fun y => a * f y)
    = a * f x + a * sum xs f                 (by (ii)),
and
  a * sum (x :: xs) f
    = a * (f x + sum xs f)
    = a * f x + a * sum xs f,
using distributivity of multiplication over addition. Thus (2) holds for x :: xs.

• For (3):
  sum (x :: xs) (fun y => f y * a)
    = f x * a + sum xs (fun y => f y * a)
    = f x * a + sum xs f * a                 (by (iii)),
while
  sum (x :: xs) f * a
    = (f x + sum xs f) * a
    = f x * a + sum xs f * a,
again by distributivity (this time on the right). Hence (3) holds for x :: xs.

Therefore S(x :: xs, f, g, a) holds, completing the induction. Since xs, f, g, and a were arbitrary, all three identities hold for every list and every choice of data, which is exactly MathAILab.FiniteSumLinearGoal.

### Lean proof body

```lean
intro A K _ xs f g a
induction xs with
| nil =>
    simp [HiddenQ.sum]
| cons x xs ih =>
    rcases ih with ⟨ih_add, ih_left, ih_right⟩
    constructor
    ·
      simp [HiddenQ.sum, ih_add]
      grind
    · constructor
      ·
        simp [HiddenQ.sum, ih_left]
        grind
      ·
        simp [HiddenQ.sum, ih_right]
        grind
```

### Proof gaps and critique

[
  {
    "gap_id": "verification_1_1",
    "description": "Unsupported Lean identifiers: _. Lean has not run. Use identifiers in verification_contract.proof_language; Mathlib is not installed. Use Lean core tactics and valid Lean 4 syntax, or submit no certificate.",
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
  "status": "rejected",
  "target": "formal_proof",
  "scope": "Only the repository-owned Lean statement; prose and experimental modelling require review.",
  "independently_verified": false,
  "certificate_valid": null,
  "checks": [],
  "gaps": [
    "Unsupported Lean identifiers: _. Lean has not run. Use identifiers in verification_contract.proof_language; Mathlib is not installed. Use Lean core tactics and valid Lean 4 syntax, or submit no certificate."
  ],
  "summary": "No formal proof has been verified.",
  "benchmark_sha256": "588c40cb30987ef0edf5bd913d66ccbca40ed7ff6f36cd798907f20ef4cb7fee",
  "target_id": "q-finite-sum-linear",
  "formal_target": "MathAILab.FiniteSumLinearGoal",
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
      "comments_removed",
      "outer_by_removed"
    ],
    "rendered_proof": "intro A K _ xs f g a\ninduction xs with\n| nil =>\n    simp [HiddenQ.sum]\n| cons x xs ih =>\n    rcases ih with \u27e8ih_add, ih_left, ih_right\u27e9\n    constructor\n    \u00b7\n      simp [HiddenQ.sum, ih_add]\n      grind\n    \u00b7 constructor\n      \u00b7\n        simp [HiddenQ.sum, ih_left]\n        grind\n      \u00b7\n        simp [HiddenQ.sum, ih_right]\n        grind"
  },
  "repair_feedback": {
    "category": "submission",
    "proof_line": null,
    "failing_step": null,
    "enclosing_obligation": null,
    "goal": null,
    "local_context": "Unsupported Lean identifiers: _. Lean has not run. Use identifiers in verification_contract.proof_language; Mathlib is not installed. Use Lean core tactics and valid Lean 4 syntax, or submit no certificate.",
    "message": "Unsupported Lean identifiers: _. Lean has not run. Use identifiers in verification_contract.proof_language; Mathlib is not installed. Use Lean core tactics and valid Lean 4 syntax, or submit no certificate.",
    "suggested_lemmas": [],
    "next_action": "Repair this exact step or supply the missing hypothesis; rerun the fixed target.",
    "evidence": "Submission validation; Lean has not run"
  }
}
```

**Score: 1 (provisional).** Proof attempt recorded; its correctness is not independently established.

### CA evaluation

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

### Review routing

Submitted proofs need an interface repair; SA/VA calls are deferred.

## Usage

```json
{
  "input_tokens": 18066,
  "output_tokens": 9865,
  "total_tokens": 27931,
  "metadata_missing_calls": 0
}
```

Prompts, raw model responses, simulator results, and errors are in `events.jsonl`. Iteration snapshots are in `iterations.jsonl`. Self-contained agent training records are in `agent_evaluations.jsonl`. Independent reviews are stored separately.
