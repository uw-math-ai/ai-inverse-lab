# Mathematical research run

Run: `20261130T210756-multi-a409033830`
Mode: **multi** · Backend: **openrouter**
Status: **completed** · Stop reason: iteration_limit

> Lean certification applies only to the fixed formal target. Agent prose and simulator evidence require separate review.

## Benchmark

Prove congruence for the exact foldr-based sum used by the executable reconstruction.

## Agent evaluation by iteration

Scores use separate proof and skeptic rubrics. Provisional findings are not established progress. Lean does not validate a skeptic's diagnosis.

| Iteration | Role | Score | Evidence | Change | Tokens | Seconds |
| --- | --- | ---: | --- | --- | ---: | ---: |
| 1 | Repair | 1 | provisional | baseline | 32741 | 24.727 |

## Iteration 1

### Claim

MathAILab.FiniteSumCongrGoal holds: for any list xs and functions f,g that agree on all elements of xs, the foldr-based sum over xs of f equals that of g.

### Assumptions

- Exactly the hypotheses in MathAILab.FiniteSumCongrGoal: A and K are types, K has a Lean.Grind.Field structure, xs : List A, f g : A → K, and (∀ x, x ∈ xs → f x = g x).
- sum is the foldr-based definition from the specification: sum xs f = xs.foldr (fun x acc => f x + acc) 0.

### Proposed proof

We prove the goal by induction on the list xs.

Write `sum xs f` for `xs.foldr (fun x acc => f x + acc) 0`.

**Base case.** Suppose `xs = []`. Then for any `f g : A → K` and hypothesis `(∀ x, x ∈ [] → f x = g x)`, we have
$$\sum [] f = 0 = \sum [] g$$
by unfolding the definition of `sum` as a foldr on the empty list. Thus the claim holds.

**Inductive step.** Suppose `xs = x :: xs'` and assume the induction hypothesis:

> For all `f g : A → K`, if `(∀ y, y ∈ xs' → f y = g y)` then `sum xs' f = sum xs' g`.

Now let `f g : A → K` satisfy `(∀ y, y ∈ x :: xs' → f y = g y)`.

1. Since `x ∈ x :: xs'`, we get
   $$hx : f x = g x.$$

2. If `y ∈ xs'`, then also `y ∈ x :: xs'`, so from the hypothesis we obtain
   $$hxs : ∀ y, y ∈ xs' → f y = g y.$$

3. Applying the induction hypothesis to `hxs` yields
   $$htail : \sum xs' f = \sum xs' g.$$
   By unfolding `sum` on a general list, this is equivalently an equality of the foldr tails:
   $$htail' : \mathrm{foldr}(f, xs') = \mathrm{foldr}(g, xs'),$$
   where we abbreviate the corresponding foldr forms.

4. By the foldr-cons equation for `sum`, we have
   $$\sum (x :: xs') f = f x + \sum xs' f,$$
   $$\sum (x :: xs') g = g x + \sum xs' g.$$
   Using `hx` and `htail`, the right-hand sides become equal, hence
   $$\sum (x :: xs') f = \sum (x :: xs') g.$$

Thus the inductive step holds, and by induction on `xs` the desired congruence property of the foldr-based sum is proved for all lists and functions.

### Lean proof body

```lean
intro A K inst xs
induction xs with
| nil =>
  intro f g hfg
  simp [sum, List.foldr_nil]
| cons x xs ih =>
  intro f g hfg

  have hx : f x = g x := by
    have hxmem : x ∈ x :: xs := by
      simp [List.mem_cons]
    exact hfg x hxmem

  have hxs : ∀ y, y ∈ xs → f y = g y := by
    intro y hy
    have hmem : y ∈ x :: xs := by
      exact List.mem_cons_of_mem x hy
    exact hfg y hmem

  have htail : sum xs f = sum xs g := ih f g hxs

  have htail' :
      List.foldr (fun x acc => f x + acc) 0 xs =
      List.foldr (fun x acc => g x + acc) 0 xs := by
    simpa [sum] using htail

  have hx' : g x = f x := Eq.symm hx

  simp [sum, List.foldr_cons, hx', htail']
```

### Proof gaps and critique

[
  {
    "gap_id": "verification_1_1",
    "description": "Unsupported Lean identifiers: acc. Lean has not run. Use identifiers in verification_contract.proof_language; Mathlib is not installed. Use Lean core tactics and valid Lean 4 syntax, or submit no certificate.",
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
    "Unsupported Lean identifiers: acc. Lean has not run. Use identifiers in verification_contract.proof_language; Mathlib is not installed. Use Lean core tactics and valid Lean 4 syntax, or submit no certificate."
  ],
  "summary": "No formal proof has been verified.",
  "benchmark_sha256": "7ba4d644346ca556f260fbabc280d59ba385b1898247b84b570a177ef7b68455",
  "target_id": "q-finite-sum-congr",
  "formal_target": "MathAILab.FiniteSumCongrGoal",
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
    "rendered_proof": "intro A K inst xs\ninduction xs with\n| nil =>\n  intro f g hfg\n  simp [sum, List.foldr_nil]\n| cons x xs ih =>\n  intro f g hfg\n\n  have hx : f x = g x := by\n    have hxmem : x \u2208 x :: xs := by\n      simp [List.mem_cons]\n    exact hfg x hxmem\n\n  have hxs : \u2200 y, y \u2208 xs \u2192 f y = g y := by\n    intro y hy\n    have hmem : y \u2208 x :: xs := by\n      exact List.mem_cons_of_mem x hy\n    exact hfg y hmem\n\n  have htail : sum xs f = sum xs g := ih f g hxs\n\n  have htail' :\n      List.foldr (fun x acc => f x + acc) 0 xs =\n      List.foldr (fun x acc => g x + acc) 0 xs := by\n    simpa [sum] using htail\n\n  have hx' : g x = f x := Eq.symm hx\n\n  simp [sum, List.foldr_cons, hx', htail']"
  },
  "repair_feedback": {
    "category": "submission",
    "proof_line": null,
    "failing_step": null,
    "enclosing_obligation": null,
    "goal": null,
    "local_context": "Unsupported Lean identifiers: acc. Lean has not run. Use identifiers in verification_contract.proof_language; Mathlib is not installed. Use Lean core tactics and valid Lean 4 syntax, or submit no certificate.",
    "message": "Unsupported Lean identifiers: acc. Lean has not run. Use identifiers in verification_contract.proof_language; Mathlib is not installed. Use Lean core tactics and valid Lean 4 syntax, or submit no certificate.",
    "suggested_lemmas": [],
    "next_action": "Repair this exact step or supply the missing hypothesis; rerun the fixed target.",
    "evidence": "Submission validation; Lean has not run"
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

### Review routing

Submitted proofs need an interface repair; SA/VA calls are deferred.

## Usage

```json
{
  "input_tokens": 29990,
  "output_tokens": 2751,
  "total_tokens": 32741,
  "metadata_missing_calls": 0
}
```

Prompts, raw model responses, simulator results, and errors are in `events.jsonl`. Iteration snapshots are in `iterations.jsonl`. Self-contained agent training records are in `agent_evaluations.jsonl`. Independent reviews are stored separately.
