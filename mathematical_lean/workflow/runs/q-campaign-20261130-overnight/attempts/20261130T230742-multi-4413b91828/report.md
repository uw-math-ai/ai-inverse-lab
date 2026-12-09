# Mathematical research run

Run: `20261130T230742-multi-4413b91828`
Mode: **multi** · Backend: **openrouter**
Status: **completed** · Stop reason: iteration_limit

> Lean certification applies only to the fixed formal target. Agent prose and simulator evidence require separate review.

## Benchmark

Prove the finite double-sum exchange needed by moment recurrences and renewal.

## Agent evaluation by iteration

Scores use separate proof and skeptic rubrics. Provisional findings are not established progress. Lean does not validate a skeptic's diagnosis.

| Iteration | Role | Score | Evidence | Change | Tokens | Seconds |
| --- | --- | ---: | --- | --- | ---: | ---: |
| 1 | CA | 1 | provisional | baseline | 32875 | 175.503 |

## Iteration 1

### Claim

MathAILab.FiniteSumSwapGoal holds: for any types A, D, any field K, any finite lists xs : List A and ys : List D, and any f : A → D → K, the finite double sums can be exchanged: sum xs (fun x => sum ys (f x)) = sum ys (fun y => sum xs (fun x => f x y)).

### Assumptions

- Exactly the hypotheses in MathAILab.FiniteSumSwapGoal.

### Proposed proof

We work with the custom finite sum
$$\mathsf{sum}\;xs\;f := xs.\mathsf{foldr}\,(\lambda x\,acc, f\,x + acc)\,0.$$
All sums are finite, so only associativity and commutativity of addition, and the linearity of this sum (given by FiniteSumLinearGoal), are used.

Fix types A, D, a field K with the given structure, lists xs : List A, ys : List D, and f : A → D → K. We prove
$$\sum_{x∈xs}\ \sum_{y∈ys} f(x,y) = \sum_{y∈ys}\ \sum_{x∈xs} f(x,y)$$
by induction on the list xs.

**Base case** xs = [].

Then by definition of the sum via foldr we have
$$\sum_{x∈[]} \sum_{y∈ys} f(x,y) = 0,$$
and
$$\sum_{y∈ys} \sum_{x∈[]} f(x,y) = \sum_{y∈ys} 0.$$ 
Using the linearity lemma for sums (FiniteSumLinearGoal) with scalar 0 and an arbitrary function, we obtain that for any list ys,
$$\sum_{y∈ys} 0 = 0.$$
Hence both sides are equal to 0, so the identity holds when xs = [].

**Inductive step** xs = x :: xs'.

Assume as induction hypothesis that for this xs', for all ys and all f,
$$\sum_{x∈xs'} \sum_{y∈ys} f(x,y) = \sum_{y∈ys} \sum_{x∈xs'} f(x,y).$$
Now consider xs = x :: xs'. By unfolding the definition of the sum on a cons list, we get
$$\sum_{x∈x::xs'} \sum_{y∈ys} f(x,y) = \sum_{y∈ys} f(x,y) + \sum_{x∈xs'} \sum_{y∈ys} f(x,y).$$
Similarly, for each fixed y,
$$\sum_{x∈x::xs'} f(x,y) = f(x,y) + \sum_{x∈xs'} f(x,y),$$
so
$$\sum_{y∈ys} \sum_{x∈x::xs'} f(x,y) = \sum_{y∈ys} \bigl(f(x,y) + \sum_{x∈xs'} f(x,y)\bigr).$$
Using the linearity of the finite sum over ys (the first conjunct of FiniteSumLinearGoal) with
$$g_1(y) = f(x,y), \quad g_2(y) = \sum_{x∈xs'} f(x,y),$$
we obtain
$$\sum_{y∈ys} \bigl(f(x,y) + \sum_{x∈xs'} f(x,y)\bigr)
  = \sum_{y∈ys} f(x,y) + \sum_{y∈ys} \sum_{x∈xs'} f(x,y).$$
By the induction hypothesis we can replace
$$\sum_{x∈xs'} \sum_{y∈ys} f(x,y)$$
with
$$\sum_{y∈ys} \sum_{x∈xs'} f(x,y).$$
Substituting this into the expression for the left-hand side, we get
$$\sum_{x∈x::xs'} \sum_{y∈ys} f(x,y)
  = \sum_{y∈ys} f(x,y) + \sum_{y∈ys} \sum_{x∈xs'} f(x,y).$$
By the linearity step above, this equals
$$\sum_{y∈ys} \bigl(f(x,y) + \sum_{x∈xs'} f(x,y)\bigr)
  = \sum_{y∈ys} \sum_{x∈x::xs'} f(x,y).$$
Thus the desired identity holds for x :: xs', completing the induction.

Therefore for all A, D, K, xs, ys, and f, the finite double sums can be exchanged as claimed.

### Lean proof body

```lean
intro A D K _ xs ys f

revert ys f
induction xs with
| nil =>
    intro ys f

    have hzero : sum ys (fun _ : D => (0 : K)) = (0 : K) := by

      have hlin := MathAILab.CheckedFiniteSumLinear (A := D) (K := K)
        ys (fun _ => (0 : K)) (fun _ => (0 : K)) (0 : K)
      have hmul := hlin.2.1

      simpa using hmul

    simp [sum, hzero]
| cons x xs ih =>
    intro ys f

    have ih' := ih ys f

    have h_add :=
      (MathAILab.CheckedFiniteSumLinear (A := D) (K := K)
        ys (fun y => f x y) (fun y => sum xs (fun x => f x y)) (0 : K)).1

    calc
      sum (x :: xs) (fun x => sum ys (f x))
          = sum ys (fun y => f x y) + sum xs (fun x => sum ys (f x)) := by
              simp [sum]
      _ = sum ys (fun y => f x y) + sum ys (fun y => sum xs (fun x => f x y)) := by

              rw [ih']
      _ = sum ys (fun y => f x y + sum xs (fun x => f x y)) := by

              simpa using (Eq.symm h_add)
      _ = sum ys (fun y => sum (x :: xs) (fun x => f x y)) := by

              simp [sum]
```

### Proof gaps and critique

[
  {
    "gap_id": "verification_1_1",
    "description": "A newly bound local name cannot introduce a new tactic. Use the documented tactic language.",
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
    "A newly bound local name cannot introduce a new tactic. Use the documented tactic language."
  ],
  "summary": "No formal proof has been verified.",
  "checked_dependencies": [
    {
      "target_id": "q-finite-sum-linear",
      "theorem_name": "MathAILab.CheckedFiniteSumLinear",
      "source_sha256": "c59b8af7a90cc46f77ae9abce535b139e6526b9d1ff016d127313effc8630057",
      "benchmark_sha256": "2edc2a02c7f10069f3071f027600e144d9f593208c6497c0db4e2a8b3377b169"
    }
  ],
  "benchmark_sha256": "76bdb1232502037bd5c49c9199ab7360421d59899be00c10671f14d5463cc934",
  "target_id": "q-finite-sum-swap",
  "formal_target": "MathAILab.FiniteSumSwapGoal",
  "narrative_alignment": {
    "claim_text_matches": false,
    "assumptions_text_match": true,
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
    "rendered_proof": "intro A D K _ xs ys f\n\nrevert ys f\ninduction xs with\n| nil =>\n    intro ys f\n\n    have hzero : sum ys (fun _ : D => (0 : K)) = (0 : K) := by\n\n      have hlin := MathAILab.CheckedFiniteSumLinear (A := D) (K := K)\n        ys (fun _ => (0 : K)) (fun _ => (0 : K)) (0 : K)\n      have hmul := hlin.2.1\n\n      simpa using hmul\n\n    simp [sum, hzero]\n| cons x xs ih =>\n    intro ys f\n\n    have ih' := ih ys f\n\n    have h_add :=\n      (MathAILab.CheckedFiniteSumLinear (A := D) (K := K)\n        ys (fun y => f x y) (fun y => sum xs (fun x => f x y)) (0 : K)).1\n\n    calc\n      sum (x :: xs) (fun x => sum ys (f x))\n          = sum ys (fun y => f x y) + sum xs (fun x => sum ys (f x)) := by\n              simp [sum]\n      _ = sum ys (fun y => f x y) + sum ys (fun y => sum xs (fun x => f x y)) := by\n\n              rw [ih']\n      _ = sum ys (fun y => f x y + sum xs (fun x => f x y)) := by\n\n              simpa using (Eq.symm h_add)\n      _ = sum ys (fun y => sum (x :: xs) (fun x => f x y)) := by\n\n              simp [sum]"
  },
  "repair_feedback": {
    "category": "submission",
    "proof_line": null,
    "failing_step": null,
    "enclosing_obligation": null,
    "goal": null,
    "local_context": "A newly bound local name cannot introduce a new tactic. Use the documented tactic language.",
    "message": "A newly bound local name cannot introduce a new tactic. Use the documented tactic language.",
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
  "assumptions_preserved": true,
  "prose_proof_submitted": true,
  "lean_proof_submitted": true,
  "proof_changed": null,
  "repair_links": [],
  "claim_text_matches": false,
  "assumptions_text_match": true
}
```

### Review routing

Submitted proofs need an interface repair; SA/VA calls are deferred.

## Usage

```json
{
  "input_tokens": 18424,
  "output_tokens": 14451,
  "total_tokens": 32875,
  "metadata_missing_calls": 0
}
```

Prompts, raw model responses, simulator results, and errors are in `events.jsonl`. Iteration snapshots are in `iterations.jsonl`. Self-contained agent training records are in `agent_evaluations.jsonl`. Independent reviews are stored separately.
