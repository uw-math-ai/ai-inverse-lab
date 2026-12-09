# Mathematical research run

Run: `20261130T232355-multi-81ba4fe42f`
Mode: **multi** · Backend: **openrouter**
Status: **completed** · Stop reason: iteration_limit

> Lean certification applies only to the fixed formal target. Agent prose and simulator evidence require separate review.

## Benchmark

A noduplicate list containing x has exactly one contribution from an indicator selecting x.

## Agent evaluation by iteration

Scores use separate proof and skeptic rubrics. Provisional findings are not established progress. Lean does not validate a skeptic's diagnosis.

| Iteration | Role | Score | Evidence | Change | Tokens | Seconds |
| --- | --- | ---: | --- | --- | ---: | ---: |
| 1 | CA | 1 | provisional | baseline | 36102 | 194.120 |

## Iteration 1

### Claim

MathAILab.FiniteSumDeltaGoal

### Assumptions

- Exactly the hypotheses in MathAILab.FiniteSumDeltaGoal.

### Proposed proof

We prove the statement by induction on the list `xs`.

Fix types `A`, `K`, instances `[DecidableEq A]`, `[Lean.Grind.Field K]`, and a list `xs : List A`. We must show
`
∀ x f, xs.Nodup → x ∈ xs →
  sum xs (fun y => if y = x then f y else 0) = f x.
`
We proceed by induction on `xs`.

**Base case:** `xs = []`.

Then the goal specializes to
`
∀ x f, [].Nodup → x ∈ [] → sum [] (fun y => if y = x then f y else 0) = f x.
`
Given `x`, `f`, and assumptions `hnodup : [].Nodup` and `hmem : x ∈ []`, we know from `List.not_mem_nil` that `x ∈ []` is impossible. Thus `hmem` yields a contradiction, and from `False` we can derive any conclusion, in particular the required equality. So the base case holds.

**Inductive step:** `xs = y :: ys`.

Assume the induction hypothesis:
`
IH : ∀ x f, ys.Nodup → x ∈ ys →
  sum ys (fun y' => if y' = x then f y' else 0) = f x.
`
We must prove
`
∀ x f, (y :: ys).Nodup → x ∈ y :: ys →
  sum (y :: ys) (fun y' => if y' = x then f y' else 0) = f x.
`
Fix `x : A`, `f : A → K`, and suppose `hnodup : (y :: ys).Nodup` and `hmem : x ∈ y :: ys`.

From `List.mem_cons` we have
`
 hmem' : x = y ∨ x ∈ ys.
`
From `List.nodup_cons` applied to `hnodup`, we get
`
 hy_notin : ¬ y ∈ ys,    hnodup_tl : ys.Nodup.
`
We now distinguish two cases.

*Case 1: `x = y`.*

Assume `hxy : x = y`. First we show that the sum over the tail `ys` is zero, because no element of `ys` equals `x`.

From `hy_notin` and `hxy`, we get `hx_notin : ¬ x ∈ ys`: if `x ∈ ys`, then `y ∈ ys` by `x = y`, contradicting `hy_notin`.

Thus every `z ∈ ys` satisfies `z ≠ x`; otherwise `z = x` would imply `x ∈ ys`. We package this as
`
 hne_ys : ∀ z, z ∈ ys → z ≠ x.
`
We now prove a small auxiliary fact: for any list `ys'`, if no element of `ys'` equals `x`, then the sum with kernel `y' ↦ if y' = x then f y' else 0` is zero.

Formally, define
`
 hsum_zero_aux : ∀ (ys' : List A),
   (∀ z, z ∈ ys' → z ≠ x) →
   sum ys' (fun y' => if y' = x then f y' else 0) = 0.
`
We prove this by induction on `ys'`.

- If `ys' = []`, then
  `sum [] (fun y' => if y' = x then f y' else 0) = 0` by expanding the definition of `sum` as a right fold.

- If `ys' = z :: zs`, assume the hypothesis
  `hne : ∀ u, u ∈ z :: zs → u ≠ x`.
  Then `hz_ne : z ≠ x` follows from `hne z` and `z ∈ z :: zs`, and we get a similar property on the tail,
  `hne_tl : ∀ u, u ∈ zs → u ≠ x`, by restricting `hne` to elements of `zs`.

  By the induction hypothesis applied to `zs` and `hne_tl`, we have
  `hsum_tl : sum zs (fun y' => if y' = x then f y' else 0) = 0`.

  Expanding the definition of `sum` on a cons, we obtain
  `
  sum (z :: zs) (fun y' => if y' = x then f y' else 0)
    = (if z = x then f z else 0)
        + sum zs (fun y' => if y' = x then f y' else 0).
  `
  Since `z ≠ x`, the first term is `0`, and by `hsum_tl` the tail sum is also `0`, so the entire sum equals `0`.

Thus `hsum_zero_aux` is proved. Applying it to `ys` with `hne_ys`, we get
`
 hsum_zero : sum ys (fun y' => if y' = x then f y' else 0) = 0.
`
Next, expand the sum over `y :: ys` once:
`
 hcons_main :
   sum (y :: ys) (fun y' => if y' = x then f y' else 0) =
     (if y = x then f y else 0)
       + sum ys (fun y' => if y' = x then f y' else 0),
`
which follows directly from the definition of `sum` as a right fold.

Using `hxy` and `hsum_zero`, we simplify:
- `if y = x then f y else 0` becomes `f y`,
- `sum ys (fun y' => if y' = x then f y' else 0)` becomes `0`,
- and `f x` becomes `f y` because `x = y`.
Hence the equality
`
 sum (y :: ys) (fun y' => if y' = x then f y' else 0) = f x
`
holds in this case.

*Case 2: `x ∈ ys`.*

Assume `hxs : x ∈ ys`.

From `hy_notin : ¬ y ∈ ys` and `hxs`, we deduce `x ≠ y`; otherwise, if `x = y`, then `y ∈ ys` via `hxs`, contradicting `hy_notin`. Call this
`
 hy_ne_x : x ≠ y.
`
By symmetry we also have
`
 hyx : y ≠ x.
`
Again expand the sum on `y :: ys`:
`
 hcons_main :
   sum (y :: ys) (fun y' => if y' = x then f y' else 0) =
     (if y = x then f y else 0)
       + sum ys (fun y' => if y' = x then f y' else 0).
`
By the induction hypothesis applied to `ys`, `hnodup_tl`, and `hxs`,
`
 htail : sum ys (fun y' => if y' = x then f y' else 0) = f x.
`
Using `hyx`, the indicator at `y` vanishes: `if y = x then f y else 0 = 0`. Therefore
`
 (if y = x then f y else 0) + f x = 0 + f x = f x.
`
Combining these equalities gives
`
 sum (y :: ys) (fun y' => if y' = x then f y' else 0) = f x
`
in this case as well.

Since in both cases the desired equality holds, the inductive step is completed. Thus by induction on `xs`, the proposition holds for all nodup lists `xs` and all `x ∈ xs`, as required by `FiniteSumDeltaGoal`.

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
    have hy_notin : ¬ y ∈ ys := (List.nodup_cons.mp hnodup_cons).1
    have hnodup_tl : ys.Nodup := (List.nodup_cons.mp hnodup_cons).2
    cases hmem' with
    | inl hxy =>

        have hx_notin : ¬ x ∈ ys := by
          intro hx_in
          have hy_in : y ∈ ys := by simpa [hxy] using hx_in
          exact hy_notin hy_in
        have hne_ys : ∀ z, z ∈ ys → z ≠ x := by
          intro z hz
          intro hzx
          have hx_in : x ∈ ys := by simpa [hzx] using hz
          exact hx_notin hx_in

        have hsum_zero_aux :
            ∀ (ys' : List A),
              (∀ z, z ∈ ys' → z ≠ x) →
              sum ys' (fun y' => if y' = x then f y' else 0) = 0 := by
          intro ys'
          induction ys' with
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
              calc
                sum (z :: zs) (fun y' => if y' = x then f y' else 0)
                    = (if z = x then f z else 0)
                        + sum zs (fun y' => if y' = x then f y' else 0) := hcons
                _ = 0 + 0 := by
                  have : z ≠ x := hz_ne
                  simp [this, hsum_tl]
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
            have : (if y = x then f y else 0) = 0 := by
              simp [hyx]
            simp [this]
```

### Proof gaps and critique

[
  {
    "gap_id": "verification_1_1",
    "description": "Unsupported proof characters: '\u00ac' (U+00AC). Use the documented Lean syntax; strings and commands are not allowed.",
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
    "Unsupported proof characters: '\u00ac' (U+00AC). Use the documented Lean syntax; strings and commands are not allowed."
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
    "changes": [
      "comments_removed",
      "outer_by_removed"
    ],
    "rendered_proof": "intro A K _ _ xs\ninduction xs with\n| nil =>\n    intro x f _ hmem\n    have hFalse : False := (List.not_mem_nil x) hmem\n    exact False.elim hFalse\n| cons y ys ih =>\n    intro x f hnodup hmem\n    have hmem' : x = y \u2228 x \u2208 ys := (List.mem_cons).mp hmem\n    have hnodup_cons : (y :: ys).Nodup := hnodup\n    have hy_notin : \u00ac y \u2208 ys := (List.nodup_cons.mp hnodup_cons).1\n    have hnodup_tl : ys.Nodup := (List.nodup_cons.mp hnodup_cons).2\n    cases hmem' with\n    | inl hxy =>\n\n        have hx_notin : \u00ac x \u2208 ys := by\n          intro hx_in\n          have hy_in : y \u2208 ys := by simpa [hxy] using hx_in\n          exact hy_notin hy_in\n        have hne_ys : \u2200 z, z \u2208 ys \u2192 z \u2260 x := by\n          intro z hz\n          intro hzx\n          have hx_in : x \u2208 ys := by simpa [hzx] using hz\n          exact hx_notin hx_in\n\n        have hsum_zero_aux :\n            \u2200 (ys' : List A),\n              (\u2200 z, z \u2208 ys' \u2192 z \u2260 x) \u2192\n              sum ys' (fun y' => if y' = x then f y' else 0) = 0 := by\n          intro ys'\n          induction ys' with\n          | nil =>\n              intro _\n              unfold sum\n              simp [List.foldr_nil]\n          | cons z zs ih2 =>\n              intro hne\n              have hz_ne : z \u2260 x := hne z (List.mem_cons_self _ _)\n              have hne_tl : \u2200 z', z' \u2208 zs \u2192 z' \u2260 x :=\n                fun z' hz' => hne z' (List.mem_cons_of_mem _ hz')\n              have hsum_tl :\n                  sum zs (fun y' => if y' = x then f y' else 0) = 0 :=\n                ih2 hne_tl\n              have hcons :\n                  sum (z :: zs) (fun y' => if y' = x then f y' else 0)\n                    = (if z = x then f z else 0)\n                        + sum zs (fun y' => if y' = x then f y' else 0) := by\n                unfold sum\n                simp [List.foldr_cons]\n              calc\n                sum (z :: zs) (fun y' => if y' = x then f y' else 0)\n                    = (if z = x then f z else 0)\n                        + sum zs (fun y' => if y' = x then f y' else 0) := hcons\n                _ = 0 + 0 := by\n                  have : z \u2260 x := hz_ne\n                  simp [this, hsum_tl]\n                _ = 0 := by simp\n        have hsum_zero :\n            sum ys (fun y' => if y' = x then f y' else 0) = 0 :=\n          hsum_zero_aux ys hne_ys\n        have hcons_main :\n            sum (y :: ys) (fun y' => if y' = x then f y' else 0)\n              = (if y = x then f y else 0)\n                  + sum ys (fun y' => if y' = x then f y' else 0) := by\n          unfold sum\n          simp [List.foldr_cons]\n        calc\n          sum (y :: ys) (fun y' => if y' = x then f y' else 0)\n              = (if y = x then f y else 0)\n                  + sum ys (fun y' => if y' = x then f y' else 0) := hcons_main\n          _ = f x := by\n            simp [hxy, hsum_zero]\n    | inr hxs =>\n\n        have hcons_main :\n            sum (y :: ys) (fun y' => if y' = x then f y' else 0)\n              = (if y = x then f y else 0)\n                  + sum ys (fun y' => if y' = x then f y' else 0) := by\n          unfold sum\n          simp [List.foldr_cons]\n        have htail :\n            sum ys (fun y' => if y' = x then f y' else 0) = f x :=\n          ih x f hnodup_tl hxs\n        have hy_ne_x : x \u2260 y := by\n          intro hxy\n          have hy_in : y \u2208 ys := by simpa [hxy] using hxs\n          exact hy_notin hy_in\n        have hyx : y \u2260 x := by\n          intro hyx'\n          exact hy_ne_x hyx'.symm\n        calc\n          sum (y :: ys) (fun y' => if y' = x then f y' else 0)\n              = (if y = x then f y else 0)\n                  + sum ys (fun y' => if y' = x then f y' else 0) := hcons_main\n          _ = (if y = x then f y else 0) + f x := by\n            simpa [htail]\n          _ = f x := by\n            have : (if y = x then f y else 0) = 0 := by\n              simp [hyx]\n            simp [this]"
  },
  "repair_feedback": {
    "category": "submission",
    "proof_line": null,
    "failing_step": null,
    "enclosing_obligation": null,
    "goal": null,
    "local_context": "Unsupported proof characters: '\u00ac' (U+00AC). Use the documented Lean syntax; strings and commands are not allowed.",
    "message": "Unsupported proof characters: '\u00ac' (U+00AC). Use the documented Lean syntax; strings and commands are not allowed.",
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
  "input_tokens": 18139,
  "output_tokens": 17963,
  "total_tokens": 36102,
  "metadata_missing_calls": 0
}
```

Prompts, raw model responses, simulator results, and errors are in `events.jsonl`. Iteration snapshots are in `iterations.jsonl`. Self-contained agent training records are in `agent_evaluations.jsonl`. Independent reviews are stored separately.
