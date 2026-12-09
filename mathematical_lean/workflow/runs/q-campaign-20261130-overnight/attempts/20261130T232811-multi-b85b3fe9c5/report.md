# Mathematical research run

Run: `20261130T232811-multi-b85b3fe9c5`
Mode: **multi** · Backend: **openrouter**
Status: **completed** · Stop reason: iteration_limit

> Lean certification applies only to the fixed formal target. Agent prose and simulator evidence require separate review.

## Benchmark

A noduplicate list containing x has exactly one contribution from an indicator selecting x.

## Agent evaluation by iteration

Scores use separate proof and skeptic rubrics. Provisional findings are not established progress. Lean does not validate a skeptic's diagnosis.

| Iteration | Role | Score | Evidence | Change | Tokens | Seconds |
| --- | --- | ---: | --- | --- | ---: | ---: |
| 1 | Repair | 1 | provisional | baseline | 37511 | 273.265 |

## Iteration 1

### Claim

MathAILab.FiniteSumDeltaGoal: for a noduplicate list containing x, the finite sum of the indicator picking out x gives exactly f x.

### Assumptions

- Exactly the hypotheses in MathAILab.FiniteSumDeltaGoal.

### Proposed proof

We prove the statement by induction on the list `xs`.

**Base case.** Suppose `xs = []`. Let `x : A`, `f : A → K`, and assume `[] .Nodup` and `x ∈ []`. But `x ∈ []` is impossible, so from `False` we can conclude any equality, in particular
$$
  \sum_{y \in []} (\text{if } y = x \text{ then } f\,y \text{ else } 0) = f\,x.
$$
Formally, the left-hand side is `0` by unfolding `sum`, and the hypothesis `x ∈ []` yields a contradiction, from which the goal follows.

**Inductive step.** Suppose `xs = y :: ys` and the induction hypothesis is:
for all `x f`, if `ys.Nodup` and `x ∈ ys`, then
$$
  \sum_{z \in ys} (\text{if } z = x \text{ then } f\,z \text{ else } 0) = f\,x.
$$
Now fix `x : A`, `f : A → K`, and assume `(y :: ys).Nodup` and `x ∈ y :: ys`.
From `x ∈ y :: ys` we get `x = y ∨ x ∈ ys`. Also, from `(y :: ys).Nodup` we obtain that `y ∉ ys` and `ys.Nodup`.

We split into two cases.

1. **Case `x = y`.** From `y ∉ ys` and `x = y` we deduce `x ∉ ys`. Hence every element `z` of `ys` satisfies `z ≠ x`. We prove a small auxiliary lemma: for any list `ysAux` such that every `z ∈ ysAux` satisfies `z ≠ x`, the sum
$$
  \sum_{z \in ysAux} (\text{if } z = x \text{ then } f\,z \text{ else } 0)
$$
vanishes. This is proved by induction on `ysAux`, using the definition of `sum` and the fact that each head element is not equal to `x`, so its contribution is `0`, while the tail sum is `0` by the induction hypothesis.

Applying this auxiliary lemma to `ys` shows that the tail contribution is zero:
$$
  \sum_{z \in ys} (\text{if } z = x \text{ then } f\,z \text{ else } 0) = 0.
$$
On the other hand, for the head we have `y = x`, so its contribution is `f x`. Using the definition of `sum` for a cons list, we obtain
$$
  \sum_{z \in y::ys} (\text{if } z = x \text{ then } f\,z \text{ else } 0)
  = (\text{if } y = x \text{ then } f\,y \text{ else } 0)
    + \sum_{z \in ys} (\text{if } z = x \text{ then } f\,z \text{ else } 0)
  = f x + 0 = f x.
$$

2. **Case `x ∈ ys`.** Here the head `y` is different from `x` (otherwise `x = y` and we would be in the previous case). Thus the head contribution is `0`:
$$
  (\text{if } y = x \text{ then } f\,y \text{ else } 0) = 0.
$$
Since `ys.Nodup` and `x ∈ ys`, we can apply the induction hypothesis to `ys` to obtain
$$
  \sum_{z \in ys} (\text{if } z = x \text{ then } f\,z \text{ else } 0) = f x.
$$
Using again the definition of `sum` on a cons list, we conclude
$$
  \sum_{z \in y::ys} (\text{if } z = x \text{ then } f\,z \text{ else } 0)
  = (\text{if } y = x \text{ then } f\,y \text{ else } 0)
    + \sum_{z \in ys} (\text{if } z = x \text{ then } f\,z \text{ else } 0)
  = 0 + f x = f x.
$$

Thus in all cases, for a nodup list `xs` containing `x`, the finite sum of the indicator selecting `x` equals `f x`, as required.

### Lean proof body

```lean
intro A K _ _ xs
induction xs with
| nil =>
    intro x f _ hmem
    have hFalse : False := (List.not_mem_nil x) hmem
    exact False.elim hFalse
| cons y ys ih =>
    intro x f hnodup hmem
    have hmem' : x = y ∨ x ∈ ys := (List.mem_cons).mp hmem
    have hnodup_cons : (y :: ys).Nodup := hnodup
    have hy_notin : y ∉ ys := (List.nodup_cons.mp hnodup_cons).1
    have hnodup_tl : ys.Nodup := (List.nodup_cons.mp hnodup_cons).2
    cases hmem' with
    | inl hxy =>
        have hx_notin : x ∉ ys := by
          intro hx_in
          have hy_in : y ∈ ys := by simpa [hxy] using hx_in
          exact hy_notin hy_in
        have hne_ys : ∀ z, z ∈ ys → z ≠ x := by
          intro z hz
          intro hzx
          have hx_in : x ∈ ys := by simpa [hzx] using hz
          exact hx_notin hx_in
        have hsum_zero_aux :
            ∀ (ysAux : List A),
              (∀ z, z ∈ ysAux → z ≠ x) →
              sum ysAux (fun y' => if y' = x then f y' else 0) = 0 := by
          intro ysAux
          induction ysAux with
          | nil =>
              intro _
              unfold sum
              simp [List.foldr_nil]
          | cons z zs ih2 =>
              intro hne
              have hz_ne : z ≠ x := hne z (List.mem_cons_self _ _)
              have hne_tl : ∀ z', z' ∈ zs → z' ≠ x :=
                fun z' hz' => hne z' (List.mem_cons_of_mem _ hz')
              have hsum_tl :
                  sum zs (fun y' => if y' = x then f y' else 0) = 0 :=
                ih2 hne_tl
              have hcons :
                  sum (z :: zs) (fun y' => if y' = x then f y' else 0)
                    = (if z = x then f z else 0)
                        + sum zs (fun y' => if y' = x then f y' else 0) := by
                unfold sum
                simp [List.foldr_cons]
              have hz_ne2 : z ≠ x := hz_ne
              calc
                sum (z :: zs) (fun y' => if y' = x then f y' else 0)
                    = (if z = x then f z else 0)
                        + sum zs (fun y' => if y' = x then f y' else 0) := hcons
                _ = 0 + 0 := by
                  simp [hz_ne2, hsum_tl]
                _ = 0 := by simp
        have hsum_zero :
            sum ys (fun y' => if y' = x then f y' else 0) = 0 :=
          hsum_zero_aux ys hne_ys
        have hcons_main :
            sum (y :: ys) (fun y' => if y' = x then f y' else 0)
              = (if y = x then f y else 0)
                  + sum ys (fun y' => if y' = x then f y' else 0) := by
          unfold sum
          simp [List.foldr_cons]
        calc
          sum (y :: ys) (fun y' => if y' = x then f y' else 0)
              = (if y = x then f y else 0)
                  + sum ys (fun y' => if y' = x then f y' else 0) := hcons_main
          _ = f x := by
            simp [hxy, hsum_zero]
    | inr hxs =>
        have hcons_main :
            sum (y :: ys) (fun y' => if y' = x then f y' else 0)
              = (if y = x then f y else 0)
                  + sum ys (fun y' => if y' = x then f y' else 0) := by
          unfold sum
          simp [List.foldr_cons]
        have htail :
            sum ys (fun y' => if y' = x then f y' else 0) = f x :=
          ih x f hnodup_tl hxs
        have hy_ne_x : x ≠ y := by
          intro hxy
          have hy_in : y ∈ ys := by simpa [hxy] using hxs
          exact hy_notin hy_in
        have hyx : y ≠ x := by
          intro hyx'
          exact hy_ne_x hyx'.symm
        calc
          sum (y :: ys) (fun y' => if y' = x then f y' else 0)
              = (if y = x then f y else 0)
                  + sum ys (fun y' => if y' = x then f y' else 0) := hcons_main
          _ = (if y = x then f y else 0) + f x := by
            simpa [htail]
          _ = f x := by
            have hzero : (if y = x then f y else 0) = 0 := by
              simp [hyx]
            simp [hzero]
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
  "benchmark_sha256": "dd9c821d807a00231b800c2bcc737a8ab0b730b277b2ca121957e5c9ca84ced8",
  "target_id": "q-finite-sum-delta",
  "formal_target": "MathAILab.FiniteSumDeltaGoal",
  "narrative_alignment": {
    "claim_text_matches": false,
    "assumptions_text_match": true,
    "semantic_equivalence": "not_assessed",
    "blocks_formal_check": false
  },
  "target_binding": "repository_owned",
  "proof_input": {
    "input_format": "text",
    "changes": [],
    "rendered_proof": "intro A K _ _ xs\ninduction xs with\n| nil =>\n    intro x f _ hmem\n    have hFalse : False := (List.not_mem_nil x) hmem\n    exact False.elim hFalse\n| cons y ys ih =>\n    intro x f hnodup hmem\n    have hmem' : x = y \u2228 x \u2208 ys := (List.mem_cons).mp hmem\n    have hnodup_cons : (y :: ys).Nodup := hnodup\n    have hy_notin : y \u2209 ys := (List.nodup_cons.mp hnodup_cons).1\n    have hnodup_tl : ys.Nodup := (List.nodup_cons.mp hnodup_cons).2\n    cases hmem' with\n    | inl hxy =>\n        have hx_notin : x \u2209 ys := by\n          intro hx_in\n          have hy_in : y \u2208 ys := by simpa [hxy] using hx_in\n          exact hy_notin hy_in\n        have hne_ys : \u2200 z, z \u2208 ys \u2192 z \u2260 x := by\n          intro z hz\n          intro hzx\n          have hx_in : x \u2208 ys := by simpa [hzx] using hz\n          exact hx_notin hx_in\n        have hsum_zero_aux :\n            \u2200 (ysAux : List A),\n              (\u2200 z, z \u2208 ysAux \u2192 z \u2260 x) \u2192\n              sum ysAux (fun y' => if y' = x then f y' else 0) = 0 := by\n          intro ysAux\n          induction ysAux with\n          | nil =>\n              intro _\n              unfold sum\n              simp [List.foldr_nil]\n          | cons z zs ih2 =>\n              intro hne\n              have hz_ne : z \u2260 x := hne z (List.mem_cons_self _ _)\n              have hne_tl : \u2200 z', z' \u2208 zs \u2192 z' \u2260 x :=\n                fun z' hz' => hne z' (List.mem_cons_of_mem _ hz')\n              have hsum_tl :\n                  sum zs (fun y' => if y' = x then f y' else 0) = 0 :=\n                ih2 hne_tl\n              have hcons :\n                  sum (z :: zs) (fun y' => if y' = x then f y' else 0)\n                    = (if z = x then f z else 0)\n                        + sum zs (fun y' => if y' = x then f y' else 0) := by\n                unfold sum\n                simp [List.foldr_cons]\n              have hz_ne2 : z \u2260 x := hz_ne\n              calc\n                sum (z :: zs) (fun y' => if y' = x then f y' else 0)\n                    = (if z = x then f z else 0)\n                        + sum zs (fun y' => if y' = x then f y' else 0) := hcons\n                _ = 0 + 0 := by\n                  simp [hz_ne2, hsum_tl]\n                _ = 0 := by simp\n        have hsum_zero :\n            sum ys (fun y' => if y' = x then f y' else 0) = 0 :=\n          hsum_zero_aux ys hne_ys\n        have hcons_main :\n            sum (y :: ys) (fun y' => if y' = x then f y' else 0)\n              = (if y = x then f y else 0)\n                  + sum ys (fun y' => if y' = x then f y' else 0) := by\n          unfold sum\n          simp [List.foldr_cons]\n        calc\n          sum (y :: ys) (fun y' => if y' = x then f y' else 0)\n              = (if y = x then f y else 0)\n                  + sum ys (fun y' => if y' = x then f y' else 0) := hcons_main\n          _ = f x := by\n            simp [hxy, hsum_zero]\n    | inr hxs =>\n        have hcons_main :\n            sum (y :: ys) (fun y' => if y' = x then f y' else 0)\n              = (if y = x then f y else 0)\n                  + sum ys (fun y' => if y' = x then f y' else 0) := by\n          unfold sum\n          simp [List.foldr_cons]\n        have htail :\n            sum ys (fun y' => if y' = x then f y' else 0) = f x :=\n          ih x f hnodup_tl hxs\n        have hy_ne_x : x \u2260 y := by\n          intro hxy\n          have hy_in : y \u2208 ys := by simpa [hxy] using hxs\n          exact hy_notin hy_in\n        have hyx : y \u2260 x := by\n          intro hyx'\n          exact hy_ne_x hyx'.symm\n        calc\n          sum (y :: ys) (fun y' => if y' = x then f y' else 0)\n              = (if y = x then f y else 0)\n                  + sum ys (fun y' => if y' = x then f y' else 0) := hcons_main\n          _ = (if y = x then f y else 0) + f x := by\n            simpa [htail]\n          _ = f x := by\n            have hzero : (if y = x then f y else 0) = 0 := by\n              simp [hyx]\n            simp [hzero]"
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

### Repair evaluation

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
  "input_tokens": 20005,
  "output_tokens": 17506,
  "total_tokens": 37511,
  "metadata_missing_calls": 0
}
```

Prompts, raw model responses, simulator results, and errors are in `events.jsonl`. Iteration snapshots are in `iterations.jsonl`. Self-contained agent training records are in `agent_evaluations.jsonl`. Independent reviews are stored separately.
