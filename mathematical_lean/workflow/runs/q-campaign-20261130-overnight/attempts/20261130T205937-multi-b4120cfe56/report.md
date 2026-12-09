# Mathematical research run

Run: `20261130T205937-multi-b4120cfe56`
Mode: **multi** · Backend: **openrouter**
Status: **completed** · Stop reason: iteration_limit

> Lean certification applies only to the fixed formal target. Agent prose and simulator evidence require separate review.

## Benchmark

Prove congruence for the exact foldr-based sum used by the executable reconstruction.

## Agent evaluation by iteration

Scores use separate proof and skeptic rubrics. Provisional findings are not established progress. Lean does not validate a skeptic's diagnosis.

| Iteration | Role | Score | Evidence | Change | Tokens | Seconds |
| --- | --- | ---: | --- | --- | ---: | ---: |
| 1 | CA | 1 | provisional | baseline | 26470 | 96.245 |

## Iteration 1

### Claim

Finite foldr-based sums over a list preserve pointwise equality of the summand functions on that list: if two functions agree on every element of a list, then their sums over that list are equal.

### Assumptions

- We work in the MathAILab setting with the definition `sum` given by
`sum xs f := xs.foldr (fun x acc => f x + acc) 0` over a type `K` with a `Lean.Grind.Field K` structure.
- No additional assumptions beyond those in `MathAILab.FiniteSumCongrGoal` are used.

### Proposed proof

We prove `FiniteSumCongrGoal`, which states:

For all types `A` and `K`, any field structure `[Lean.Grind.Field K]`, any list `xs : List A`, and any functions `f g : A → K`, if
$$\forall x,\; x \in xs \to f(x) = g(x),$$
then
$$\text{sum}\; xs\; f = \text{sum}\; xs\; g.$$
Here `sum` is defined by
$$\text{sum}\; xs\; f = xs.\text{foldr}\ (\lambda x\, acc, f(x) + acc)\ 0.$$

We proceed by induction on the list `xs`.

**Base case (`xs = []`).**

When `xs = []`, the hypothesis `(∀ x, x ∈ [] → f x = g x)` is vacuous. We must show
$$\text{sum}\; []\; f = \text{sum}\; []\; g.$$
By the definition of `sum` and the `foldr` law on the empty list,
$$\text{sum}\; []\; f = [] .\text{foldr}\ (\lambda x\, acc, f(x) + acc)\ 0 = 0,$$
and similarly
$$\text{sum}\; []\; g = [] .\text{foldr}\ (\lambda x\, acc, g(x) + acc)\ 0 = 0.$$
Thus both sides are equal to `0`, so the base case holds.

**Inductive step (`xs = x :: xs'`).**

Assume the statement holds for a list `xs' : List A`; i.e., for all `f, g : A → K`, if
$$\forall y,\; y \in xs' \to f(y) = g(y),$$
then
$$\text{sum}\; xs'\; f = \text{sum}\; xs'\; g.$$
Now consider a list of the form `x :: xs'` and functions `f, g : A → K` with the hypothesis
$$\forall y,\; y \in x :: xs' \to f(y) = g(y).$$
From this hypothesis, taking `y = x` and using that `x ∈ x :: xs'`, we obtain
$$f(x) = g(x).$$
Moreover, for any `y ∈ xs'`, we also have `y ∈ x :: xs'`, hence
$$f(y) = g(y).$$
Thus the restriction of `f` and `g` to `xs'` satisfies the premise of the induction hypothesis, so by induction we conclude
$$\text{sum}\; xs'\; f = \text{sum}\; xs'\; g.$$

Using the definition of `sum` and the `foldr` law for cons, we expand the sums over `x :: xs'`:
\[
\begin{aligned}
\text{sum}\; (x :: xs')\; f &= (x :: xs').\text{foldr}\ (\lambda t\, acc, f(t) + acc)\ 0 \\
&= f(x) + \text{sum}\; xs'\; f, \\
\text{sum}\; (x :: xs')\; g &= (x :: xs').\text{foldr}\ (\lambda t\, acc, g(t) + acc)\ 0 \\
&= g(x) + \text{sum}\; xs'\; g.
\end{aligned}
\]
Using the established equalities `f(x) = g(x)` and `sum xs' f = sum xs' g`, we substitute in the first expression:
$$f(x) + \text{sum}\; xs'\; f = g(x) + \text{sum}\; xs'\; g.$$
Therefore
$$\text{sum}\; (x :: xs')\; f = \text{sum}\; (x :: xs')\; g,$$
which completes the inductive step.

By induction on the list `xs`, the conclusion holds for all lists, functions, and fields as specified, proving `FiniteSumCongrGoal`.

### Lean proof body

```lean
intro A K _ xs
induction xs with
| nil =>
    intro f g hfg
    simp [sum, List.foldr_nil]
| cons x xs ih =>
    intro f g hfg
    have hx : f x = g x := by
      exact hfg x (List.mem_cons_self _ _)
    have hxs : ∀ y, y ∈ xs → f y = g y := by
      intro y hy
      exact hfg y (List.mem_cons_of_mem _ hy)
    have htail : sum xs f = sum xs g := ih f g hxs
    simp [sum, List.foldr_cons, hx, htail]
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
      "outer_by_removed"
    ],
    "rendered_proof": "intro A K _ xs\ninduction xs with\n| nil =>\n    intro f g hfg\n    simp [sum, List.foldr_nil]\n| cons x xs ih =>\n    intro f g hfg\n    have hx : f x = g x := by\n      exact hfg x (List.mem_cons_self _ _)\n    have hxs : \u2200 y, y \u2208 xs \u2192 f y = g y := by\n      intro y hy\n      exact hfg y (List.mem_cons_of_mem _ hy)\n    have htail : sum xs f = sum xs g := ih f g hxs\n    simp [sum, List.foldr_cons, hx, htail]"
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
  "input_tokens": 17982,
  "output_tokens": 8488,
  "total_tokens": 26470,
  "metadata_missing_calls": 0
}
```

Prompts, raw model responses, simulator results, and errors are in `events.jsonl`. Iteration snapshots are in `iterations.jsonl`. Self-contained agent training records are in `agent_evaluations.jsonl`. Independent reviews are stored separately.
