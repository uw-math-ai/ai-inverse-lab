# Mathematical research run

Run: `20261130T205333-multi-ca5af2acd2`
Mode: **multi** · Backend: **openrouter**
Status: **completed** · Stop reason: iteration_limit

> Lean certification applies only to the fixed formal target. Agent prose and simulator evidence require separate review.

## Benchmark

Unfold the positive-time first-hit and killed-kernel definitions at time one. This proves an identity for every vertex, with no reconstruction premise.

## Agent evaluation by iteration

Scores use separate proof and skeptic rubrics. Provisional findings are not established progress. Lean does not validate a skeptic's diagnosis.

| Iteration | Role | Score | Evidence | Change | Tokens | Seconds |
| --- | --- | ---: | --- | --- | ---: | ---: |
| 1 | CA | 1 | provisional | baseline | 21819 | 38.539 |

## Iteration 1

### Claim

KernelDiagonalGoal: for any size N, ordered field K, weights w, killing rates q, and vertex x, the one-step first-hit mass at x for the killed kernel equals capacity w x - q x.

### Assumptions

- Exactly the hypotheses in MathAILab.KernelDiagonalGoal: N : Nat, K : Type, [Lean.Grind.Field K], w : Matrix N K, q : Fin N → K, x : Fin N.

### Proposed proof

Fix N, K, w, q, and x.

Let P := kernel w q. By the definition of firstHit, for any kernel P we have at time one
$$
firstHit P 1 x x = P x x,
$$
since 1 = 0+1 and the recurrence specifies that
$$
firstHit P (0+1) x y = P x y.
$$

Applying this with P = kernel w q gives
$$
firstHit (kernel w q) 1 x x = kernel w q x x.
$$
By the definition of the killed kernel,
$$
kernel w q x x =
  \begin{cases}
    capacity w x - q x & \text{if } x = x,\\
    w x x & \text{otherwise,}
  \end{cases}
$$
and since x = x, the conditional simplifies to
$$
kernel w q x x = capacity w x - q x.
$$
Combining the two equalities, we obtain
$$
firstHit (kernel w q) 1 x x = capacity w x - q x,
$$
as required.

### Lean proof body

```lean
intro N K _ w q x
simp [HiddenQ.firstHit, HiddenQ.kernel]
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
    "rendered_proof": "intro N K _ w q x\nsimp [HiddenQ.firstHit, HiddenQ.kernel]"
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
  "input_tokens": 17981,
  "output_tokens": 3838,
  "total_tokens": 21819,
  "metadata_missing_calls": 0
}
```

Prompts, raw model responses, simulator results, and errors are in `events.jsonl`. Iteration snapshots are in `iterations.jsonl`. Self-contained agent training records are in `agent_evaluations.jsonl`. Independent reviews are stored separately.
