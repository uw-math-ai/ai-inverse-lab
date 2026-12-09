# Mathematical research run

Run: `20261130T233442-multi-3ce31baf87`
Mode: **multi** · Backend: **openrouter**
Status: **completed** · Stop reason: iteration_limit

> Lean certification applies only to the fixed formal target. Agent prose and simulator evidence require separate review.

## Benchmark

Prove containment for any forcing list; this is a structural property independent of numerical correctness.

## Agent evaluation by iteration

Scores use separate proof and skeptic rubrics. Provisional findings are not established progress. Lean does not validate a skeptic's diagnosis.

| Iteration | Role | Score | Evidence | Change | Tokens | Seconds |
| --- | --- | ---: | --- | --- | ---: | ---: |
| 1 | CA | 1 | provisional | baseline | 26143 | 111.903 |

## Iteration 1

### Claim

For any parameters N, K, w, C, M and any forcing list forces, every vertex x that is initially in C remains in the vertex list produced by propagate w C M forces; i.e. x ∈ C implies x ∈ (propagate w C M forces).1.

### Assumptions

- Exactly the hypotheses in MathAILab.PropagateContainsGoal.

### Proposed proof

We argue by structural induction on the forcing list `forces`. The proof is carried out for a fixed `N`, `K`, field structure on `K`, and weight matrix `w`.

Define the predicate

$$P(forces) :\equiv \forall (C : List (Fin N)) (M : Nat → Matrix N K) (x : Fin N),\ x ∈ C → x ∈ (propagate w C M forces).1.$$

Our goal for fixed `w` is precisely `P(forces)` for arbitrary `forces`, `C`, `M`, and `x`.

**Base case (`forces = []`).**

By definition,
$$\text{propagate } w\ C\ M\ [] = (C, M),$$
so its first component is just `C`. Thus for any `C`, `M`, and `x`, the goal
$$x ∈ (propagate w C M []).1$$
reduces to
$$x ∈ C,$$
which is exactly our assumption. Hence `P([])` holds.

**Inductive step.**

Assume `P(rest)` holds for some list `rest : List (Fin N × Fin N)`. We must prove `P((u,v) :: rest)` for an arbitrary pair `(u,v)`.

Take arbitrary `C : List (Fin N)`, `M : Nat → Matrix N K`, and `x : Fin N` with `x ∈ C`. The definition of `propagate` gives
$$\text{propagate } w\ C\ M\ ((u,v)::rest) = \text{propagate } w\ (v::C)\ (extendMoments w C M u v)\ rest.$$
Hence the target membership
$$x ∈ (propagate w C M ((u,v)::rest)).1$$
becomes
$$x ∈ (propagate w (v::C) (extendMoments w C M u v) rest).1.$$

Since `x ∈ C`, we also have `x ∈ v :: C` (membership in a list is preserved when we add a new head). By the induction hypothesis `P(rest)`, applied with the updated list `v :: C`, the updated moments `extendMoments w C M u v`, and the same `x`, we obtain
$$x ∈ (propagate w (v::C) (extendMoments w C M u v) rest).1,$$
which is exactly the required conclusion for the step case.

Thus `P(rest)` implies `P((u,v)::rest)`, so by induction `P(forces)` holds for all forcing lists `forces`. Unfolding the definition of `P`, we obtain exactly the statement of `MathAILab.PropagateContainsGoal`.

### Lean proof body

```lean
intro N K inst w

have h :
    ∀ (forces : List (Fin N × Fin N))
      (C : List (Fin N)) (M : Nat → Matrix N K)
      (x : Fin N),
      x ∈ C → x ∈ (propagate w C M forces).1 := by
  intro forces
  induction forces with
  | nil =>
      intro C M x hx

      simpa [propagate] using hx
  | cons a forces ih =>
      rcases a with ⟨u, v⟩
      intro C M x hx

      have hx' : x ∈ v :: C := by
        exact List.mem_cons_of_mem v hx

      have hrec : x ∈ (propagate w (v :: C) (extendMoments w C M u v) forces).1 :=
        ih (v :: C) (extendMoments w C M u v) x hx'

      simpa [propagate] using hrec

intro C M forces x hx
exact h forces C M x hx
```

### Proof gaps and critique

[
  {
    "gap_id": "verification_1_1",
    "description": "Unsupported proof characters: '\u00d7' (U+00D7). Use the documented Lean syntax; strings and commands are not allowed.",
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
    "Unsupported proof characters: '\u00d7' (U+00D7). Use the documented Lean syntax; strings and commands are not allowed."
  ],
  "summary": "No formal proof has been verified.",
  "benchmark_sha256": "140b3d29ab3f7fdebb64332324d89ca65c9dd93db04cd020f1a9d06610226a6c",
  "target_id": "q-propagate-contains",
  "formal_target": "MathAILab.PropagateContainsGoal",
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
    "rendered_proof": "intro N K inst w\n\nhave h :\n    \u2200 (forces : List (Fin N \u00d7 Fin N))\n      (C : List (Fin N)) (M : Nat \u2192 Matrix N K)\n      (x : Fin N),\n      x \u2208 C \u2192 x \u2208 (propagate w C M forces).1 := by\n  intro forces\n  induction forces with\n  | nil =>\n      intro C M x hx\n\n      simpa [propagate] using hx\n  | cons a forces ih =>\n      rcases a with \u27e8u, v\u27e9\n      intro C M x hx\n\n      have hx' : x \u2208 v :: C := by\n        exact List.mem_cons_of_mem v hx\n\n      have hrec : x \u2208 (propagate w (v :: C) (extendMoments w C M u v) forces).1 :=\n        ih (v :: C) (extendMoments w C M u v) x hx'\n\n      simpa [propagate] using hrec\n\nintro C M forces x hx\nexact h forces C M x hx"
  },
  "repair_feedback": {
    "category": "submission",
    "proof_line": null,
    "failing_step": null,
    "enclosing_obligation": null,
    "goal": null,
    "local_context": "Unsupported proof characters: '\u00d7' (U+00D7). Use the documented Lean syntax; strings and commands are not allowed.",
    "message": "Unsupported proof characters: '\u00d7' (U+00D7). Use the documented Lean syntax; strings and commands are not allowed.",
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
  "input_tokens": 18119,
  "output_tokens": 8024,
  "total_tokens": 26143,
  "metadata_missing_calls": 0
}
```

Prompts, raw model responses, simulator results, and errors are in `events.jsonl`. Iteration snapshots are in `iterations.jsonl`. Self-contained agent training records are in `agent_evaluations.jsonl`. Independent reviews are stored separately.
