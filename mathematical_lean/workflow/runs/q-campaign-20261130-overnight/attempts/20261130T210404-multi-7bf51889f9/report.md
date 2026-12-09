# Mathematical research run

Run: `20261130T210404-multi-7bf51889f9`
Mode: **multi** · Backend: **openrouter**
Status: **completed** · Stop reason: iteration_limit

> Lean certification applies only to the fixed formal target. Agent prose and simulator evidence require separate review.

## Benchmark

Prove congruence for the exact foldr-based sum used by the executable reconstruction.

## Agent evaluation by iteration

Scores use separate proof and skeptic rubrics. Provisional findings are not established progress. Lean does not validate a skeptic's diagnosis.

| Iteration | Role | Score | Evidence | Change | Tokens | Seconds |
| --- | --- | ---: | --- | --- | ---: | ---: |
| 1 | Repair | 1 | provisional | baseline | 33963 | 41.139 |

## Iteration 1

### Claim

For any list `xs : List A` and functions `f g : A → K` into a field `K`, if `f` and `g` agree on every element of `xs`, then the foldr-based finite sums over `xs` of `f` and `g` are equal: `sum xs f = sum xs g`.

### Assumptions

- Exactly the hypotheses and definitions in `MathAILab.FiniteSumCongrGoal`.
- In particular, `sum xs f` is defined as `xs.foldr (fun x acc => f x + acc) 0` over a type `K` with a `Lean.Grind.Field K` structure.

### Proposed proof

We prove `FiniteSumCongrGoal` by induction on the list `xs`.

Recall the definition
$$\mathrm{sum}\; xs\; f = xs.\mathrm{foldr}\ (\lambda x\, acc, f(x) + acc)\ 0.$$
We must show that for all types `A`, `K`, any field structure on `K`, any list `xs : List A`, and any functions `f, g : A → K`, if
$$\forall x,\ x ∈ xs \to f(x) = g(x),$$
then
$$\mathrm{sum}\; xs\; f = \mathrm{sum}\; xs\; g.$$

**Base case (`xs = []`).**
For all `f, g : A → K`, we have
$$\mathrm{sum}\; []\; f = [].\mathrm{foldr}\ (\lambda x\, acc, f(x)+acc)\ 0 = 0,$$
and similarly `\mathrm{sum}\; []\; g = 0`, using the `foldr` law on the empty list. Thus `\mathrm{sum}\; []\; f = \mathrm{sum}\; []\; g`.

**Inductive step (`xs = x :: xs'`).**
Assume the statement holds for `xs' : List A`. Let `f, g : A → K` and suppose
$$\forall y,\ y ∈ x :: xs' \to f(y) = g(y).$$
First, since `x ∈ x :: xs'`, we obtain
$$f(x) = g(x).$$
Next, if `y ∈ xs'` then also `y ∈ x :: xs'`, so the hypothesis yields `f(y) = g(y)` for all `y ∈ xs'`. By the induction hypothesis applied to the tail `xs'`, we get
$$\mathrm{sum}\; xs'\; f = \mathrm{sum}\; xs'\; g.$$

Using the `foldr` law for a nonempty list, we expand
\[
\begin{aligned}
\mathrm{sum}\; (x :: xs')\; f
  &= (x :: xs').\mathrm{foldr}\ (\lambda t\, acc, f(t) + acc)\ 0 \\
  &= f(x) + xs'.\mathrm{foldr}\ (\lambda t\, acc, f(t) + acc)\ 0 \\
  &= f(x) + \mathrm{sum}\; xs'\; f, \\
\mathrm{sum}\; (x :: xs')\; g
  &= (x :: xs').\mathrm{foldr}\ (\lambda t\, acc, g(t) + acc)\ 0 \\
  &= g(x) + xs'.\mathrm{foldr}\ (\lambda t\, acc, g(t) + acc)\ 0 \\
  &= g(x) + \mathrm{sum}\; xs'\; g.
\end{aligned}
\]
Substituting `f(x) = g(x)` and `\mathrm{sum}\; xs'\; f = \mathrm{sum}\; xs'\; g`, we obtain
$$\mathrm{sum}\; (x :: xs')\; f = \mathrm{sum}\; (x :: xs')\; g.$$

Thus, by induction on `xs`, finite foldr-based sums preserve pointwise equality on the summation list, as required by `FiniteSumCongrGoal`.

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
        simpa using (List.mem_cons_self (a := x) (l := xs))
      exact hfg x hxmem

    have hxs : ∀ y, y ∈ xs → f y = g y := by
      intro y hy
      have hmem : y ∈ x :: xs := by
        exact List.mem_cons_of_mem x hy
      exact hfg y hmem

    have htail : sum xs f = sum xs g := ih f g hxs

    dsimp [sum] at htail

    simp [sum, List.foldr_cons, hx, htail]
```

### Proof gaps and critique

[
  {
    "gap_id": "verification_1_1",
    "description": "Unsupported Lean identifiers: l. Lean has not run. Use identifiers in verification_contract.proof_language; Mathlib is not installed. Use Lean core tactics and valid Lean 4 syntax, or submit no certificate.",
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
    "Unsupported Lean identifiers: l. Lean has not run. Use identifiers in verification_contract.proof_language; Mathlib is not installed. Use Lean core tactics and valid Lean 4 syntax, or submit no certificate."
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
      "comments_removed",
      "outer_by_removed"
    ],
    "rendered_proof": "intro A K inst xs\ninduction xs with\n| nil =>\n    intro f g hfg\n    simp [sum, List.foldr_nil]\n| cons x xs ih =>\n    intro f g hfg\n\n    have hx : f x = g x := by\n      have hxmem : x \u2208 x :: xs := by\n        simpa using (List.mem_cons_self (a := x) (l := xs))\n      exact hfg x hxmem\n\n    have hxs : \u2200 y, y \u2208 xs \u2192 f y = g y := by\n      intro y hy\n      have hmem : y \u2208 x :: xs := by\n        exact List.mem_cons_of_mem x hy\n      exact hfg y hmem\n\n    have htail : sum xs f = sum xs g := ih f g hxs\n\n    dsimp [sum] at htail\n\n    simp [sum, List.foldr_cons, hx, htail]"
  },
  "repair_feedback": {
    "category": "submission",
    "proof_line": null,
    "failing_step": null,
    "enclosing_obligation": null,
    "goal": null,
    "local_context": "Unsupported Lean identifiers: l. Lean has not run. Use identifiers in verification_contract.proof_language; Mathlib is not installed. Use Lean core tactics and valid Lean 4 syntax, or submit no certificate.",
    "message": "Unsupported Lean identifiers: l. Lean has not run. Use identifiers in verification_contract.proof_language; Mathlib is not installed. Use Lean core tactics and valid Lean 4 syntax, or submit no certificate.",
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
  "input_tokens": 29648,
  "output_tokens": 4315,
  "total_tokens": 33963,
  "metadata_missing_calls": 0
}
```

Prompts, raw model responses, simulator results, and errors are in `events.jsonl`. Iteration snapshots are in `iterations.jsonl`. Self-contained agent training records are in `agent_evaluations.jsonl`. Independent reviews are stored separately.
