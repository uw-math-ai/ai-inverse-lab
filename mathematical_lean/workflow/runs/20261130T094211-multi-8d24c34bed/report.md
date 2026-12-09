# Mathematical research run

Run: `20261130T094211-multi-8d24c34bed`
Mode: **multi** · Backend: **openrouter**
Status: **failed** · Stop reason: stage_error

> Lean certification applies only to the fixed formal target. Agent prose and simulator evidence require separate review.

## Benchmark

For a finite known symmetric admissible weighted graph over an ordered field, a supplied valid spanning zero-forcing sequence, exact positive-time first-hit data on B through 2T-1, and known q on B: prove correctness of the explicitly defined reconstruction on recovered vertices, the squared l2 midpoint error bound on unrecovered vertices, and exact full recovery when T exceeds the forcing-sequence length.

## Agent evaluation by iteration

Scores use separate proof and skeptic rubrics. Provisional findings are not established progress. Lean does not validate a skeptic's diagnosis.

| Iteration | Role | Score | Evidence | Change | Tokens | Seconds |
| --- | --- | ---: | --- | --- | ---: | ---: |
| 1 | CA | 1 | provisional | baseline | 21225 | 132.507 |
| 1 | SA | 1 | provisional | baseline | 20615 | 52.161 |
| 1 | VA | unscored | provisional | baseline | 21824 | 33.156 |
| 2 | Repair | 1 | provisional | unchanged | 35770 | 145.313 |
| 2 | SA | unscored | call_status | unassessed | unknown | 341.505 |

### Scope and progress control

```json
{
  "scope_review": [
    {
      "gap_id": "gap_observations_to_moments_1",
      "obligation_id": "observations_to_moments",
      "disposition": "in_scope_unconfirmed",
      "reason": "Within the branch; mathematical validity still requires checking."
    },
    {
      "gap_id": "gap_forcing_invariant_1",
      "obligation_id": "forcing_invariant",
      "disposition": "in_scope_unconfirmed",
      "reason": "Within the branch; mathematical validity still requires checking."
    },
    {
      "gap_id": "gap_reconstruction_1",
      "obligation_id": "reconstruction",
      "disposition": "in_scope_unconfirmed",
      "reason": "Within the branch; mathematical validity still requires checking."
    },
    {
      "gap_id": "gap_finite_horizon_1",
      "obligation_id": "finite_horizon",
      "disposition": "in_scope_unconfirmed",
      "reason": "Within the branch; mathematical validity still requires checking."
    },
    {
      "gap_id": "gap_error_bound_global_1",
      "obligation_id": "error_bound",
      "disposition": "in_scope_unconfirmed",
      "reason": "Within the branch; mathematical validity still requires checking."
    },
    {
      "gap_id": "gap_full_recovery_clause_1",
      "obligation_id": "finite_horizon",
      "disposition": "in_scope_unconfirmed",
      "reason": "Within the branch; mathematical validity still requires checking."
    },
    {
      "gap_id": "gap_lean_certificate_main_1",
      "obligation_id": "lean_certificate",
      "disposition": "in_scope_unconfirmed",
      "reason": "Within the branch; mathematical validity still requires checking."
    },
    {
      "gap_id": "gap_scope_extension_note_1",
      "obligation_id": "scope_extension",
      "disposition": "extension_not_blocking",
      "reason": "Outside the fixed zero-forcing exact-data branch; retained for review, not a prerequisite."
    }
  ],
  "research_control": {
    "action": "repair",
    "iterations_without_verified_progress": 0,
    "reason": "No new verified result or first compiler entry; prose changes are not progress.",
    "focus": "error_bound",
    "next_step": "Work on the scoped unresolved obligation."
  }
}
```

Extension requests are retained for audit but are not proof prerequisites. Routing does not certify the remaining objections.

## Iteration 1

### Claim

Midpoint squared-error bound in an ordered field: For any ordered field K (as in MathAILab.MidpointErrorGoal) and elements a,b,t∈K with a ≤ t and t ≤ b, we have
$$(t - (a+b)/2)^2 \,\le\, ((b-a)/2)^2.$$

### Assumptions

- K is a type equipped with instances [Lean.Grind.Field K], [LE K], [LT K], [Std.IsLinearOrder K], [Std.LawfulOrderLT K], and [Lean.Grind.OrderedRing K], exactly as in MathAILab.MidpointErrorGoal.
- a,b,t : K are arbitrary elements with interval constraints a ≤ t and t ≤ b.
- The order and ring structure interact as in an ordered ring: addition preserves inequalities, and the product of two nonnegative elements is nonnegative (captured in Lean by Lean.Grind.OrderedRing.mul_nonneg).

### Proposed proof

Let K be an ordered field as in the statement, and let a,b,t∈K satisfy a ≤ t ≤ b.

Consider the product
$$(t-a)(b-t).$$
Since a ≤ t, we have $t-a ≥ 0$. Since t ≤ b, we have $b-t ≥ 0$. In an ordered ring, the product of two nonnegative elements is nonnegative, so
$$(t-a)(b-t) ≥ 0.\tag{1}$$

We now relate this product to the squared deviation from the midpoint. A straightforward algebraic computation (valid in any commutative ring of characteristic ≠ 2, in particular in our ordered field) shows that
$$(t-a)(b-t) = \Bigl(\frac{b-a}{2}\Bigr)^2 - \Bigl(t - \frac{a+b}{2}\Bigr)^2.\tag{2}$$
Indeed, expanding both sides:
\[
\begin{aligned}
(t-a)(b-t)
  &= tb - t^2 - ab + at, \\
\Bigl(\frac{b-a}{2}\Bigr)^2 - \Bigl(t - \frac{a+b}{2}\Bigr)^2
  &= \frac{(b-a)^2}{4} - \Bigl(t^2 - t(a+b) + \frac{(a+b)^2}{4}\Bigr) \\
  &= \frac{b^2 - 2ab + a^2}{4} - t^2 + t(a+b) - \frac{a^2 + 2ab + b^2}{4} \\
  &= -t^2 + t(a+b) - ab \\
  &= tb - t^2 - ab + at,
\end{aligned}
\]
which matches the left-hand side.

Combining (1) and (2), we obtain
\[
0 \le (t-a)(b-t) = \Bigl(\frac{b-a}{2}\Bigr)^2 - \Bigl(t - \frac{a+b}{2}\Bigr)^2.
\]
Thus
\[
0 \le \Bigl(\frac{b-a}{2}\Bigr)^2 - \Bigl(t - \frac{a+b}{2}\Bigr)^2,
\]
which, by rearranging terms in an ordered ring, is equivalent to
\[
\Bigl(t - \frac{a+b}{2}\Bigr)^2 \le \Bigl(\frac{b-a}{2}\Bigr)^2.
\]
This is exactly the desired midpoint squared-error bound.

### Lean proof body

```lean
No Lean proof submitted.
```

### Proof gaps and critique

[
  {
    "gap_id": "gap_observations_to_moments_1",
    "description": "The proposal does not prove that the constructed boundaryMoment from truncateData reproduces the true boundary moments of the first-hit process on B under the given data hypothesis.\n\nFormally, from the assumption\n$$\\forall n,\\ 1\\le n\\le 2T-1,\\ x,y\\in B:\\quad data\\ n\\ x\\ y = firstHit (kernel\\ w\\ q)\\ n\\ x\\ y,$$\none must show that for all relevant k and $x,y\\in B$,\n$$boundaryMoment\\ B\\ (truncateData\\ B\\ (2*T-1)\\ data)\\ k\\ x\\ y$$\ncoincides with the true k-th boundary moment of first-hit data defined in terms of $firstHit (kernel\\ w\\ q)$. This algebraic renewal step is not formalized or even sketched in Lean.",
    "severity": "fatal",
    "scope": "general_proof",
    "suggested_repair": "Develop a separate lemma (or family of lemmas) showing that, assuming the data hypothesis, the recursively defined boundaryMoment using truncateData satisfies the same renewal equations as the true boundary moments of the Markov chain driven by kernel w q, and that these equations characterize the moments uniquely. In Lean, define the true boundary-moment function using firstHit (kernel w q), prove it satisfies the same recurrence as boundaryMoment with truncateData, and then use strong induction on the moment index to show equality for all k \u2264 2T-1 (or at least for all k needed later).",
    "obligation_id": "observations_to_moments",
    "claim_excerpt": "\"boundaryMoment B (truncateData B (2*T-1) data)\" is taken as the algebraic moment system used in reconstruction, implicitly assumed to agree with the true boundary moments derived from firstHit (kernel w q).",
    "scope_justification": "HiddenQRecoveryGoal relies on boundaryMoment as the algebraic encoding of observed first-hit data. Without a proof that this encoding is correct, none of the subsequent algebraic manipulations are known to reflect the intended probabilities.",
    "source": "skeptic",
    "assessment_status": "reported",
    "source_iteration": 1
  },
  {
    "gap_id": "gap_forcing_invariant_1",
    "description": "It is not shown that propagate with a valid zero-forcing sequence maintains agreement between the reconstructed moments and the true moments at each forcing step.\n\nGiven validForcing w B forces and correct boundary moments on the current colored set C, one must prove that extendMoments and propagate recover the moments involving the new vertex v exactly, so that the updated moment family still matches the true boundary moments restricted to C\u222a{v}. This step is central to justifying that recoveredState.2 contains true moments after every forcing move.",
    "severity": "fatal",
    "scope": "general_proof",
    "suggested_repair": "State and prove an induction principle: assume for some prefix of forces that the current (C,M) produced by propagate matches the true moment matrix on C, and that (u,v) is a valid forcing step from C. Use the graph-support property encoded in validForcing and the linear identities in crossEntry/extendMoments to show that all moments involving v are uniquely determined and correctly reconstructed. Formalize this as an induction on the list forces in Lean, proving at each step that the extended M coincides with the true moment matrix when restricted to the enlarged colored set.",
    "obligation_id": "forcing_invariant",
    "claim_excerpt": "\"propagate w B (boundaryMoment B (truncateData B (2*T-1) data)) forces\" is used as the reconstructed moment state, with the implicit claim that it always agrees with the true moments when validForcing w B forces holds.",
    "scope_justification": "The correctness of recovered moments on newly forced vertices is a prerequisite both for exact recovery of q on recovered.1 and for knowing which vertices remain unrecovered for the error bound.",
    "source": "skeptic",
    "assessment_status": "reported",
    "source_iteration": 1
  },
  {
    "gap_id": "gap_reconstruction_1",
    "description": "The link between reconstructed one-step behavior at a vertex and its killing rate q(x) is not proved. For recovered vertices x\u2208recovered.1, estimate sets\n$$qhat\\ x = capacity\\ w\\ x - recovered.2\\ 1\\ x\\ x.$$\nTo conclude qhat x = q x, one must show that recovered.2 1 x x equals the true kernel diagonal (or an appropriate one-step return quantity) at x, namely\n$$recovered.2\\ 1\\ x\\ x = kernel\\ w\\ q\\ x\\ x = capacity\\ w\\ x - q\\ x.$$\nThis identification is presently missing.",
    "severity": "fatal",
    "scope": "general_proof",
    "suggested_repair": "Using the forcing-invariant lemma, first prove that for any recovered vertex x, the reconstructed moments in recovered.2 coincide with the true moments of the kernel w q. Then show, from the definitions of kernel and firstHit, that the relevant reconstructed entry (either firstHit at n=1 or an equivalent moment) at (x,x) equals capacity w x - q x. Finally, formalize in Lean that for all x \u2208 recovered.1, the estimate definition reduces to qhat x = q x. This should be a direct algebraic rearrangement once the moment identity is established.",
    "obligation_id": "reconstruction",
    "claim_excerpt": "\"(\u2200 x, x \u2208 recovered.1 \u2192 qhat x = q x)\" is required in HiddenQRecoveryGoal, but no argument is provided that capacity w x - recovered.2 1 x x coincides with q x.",
    "scope_justification": "Exact reconstruction on recovered vertices is one of the three main conjuncts of HiddenQRecoveryGoal; without it, the theorem fails even if the error bound and full-recovery clause were correct.",
    "source": "skeptic",
    "assessment_status": "reported",
    "source_iteration": 1
  },
  {
    "gap_id": "gap_finite_horizon_1",
    "description": "Although there is a separate verified arithmetic milestone (q-forcing-horizon) ensuring that with m hidden vertices and T \u2265 m+1 there are at least three moments available at each forcing step, this budget is not integrated into the main argument.\n\nHiddenQRecoveryGoal assumes only 1 \u2264 T and access to data up to time 2T-1, but the proposal does not prove that this T is sufficient for the full forcing sequence used in recoveredState (whose length is forces.take (T-1)). The relationship between forces.length, the number of hidden vertices, and the needed truncation index 2T-1 is not checked inside the full theorem.",
    "severity": "major",
    "scope": "general_proof",
    "suggested_repair": "Within the proof of HiddenQRecoveryGoal, let m be the number of non-boundary vertices eventually colored by the full validForcing sequence. Relate m to forces.length and use the q-forcing-horizon lemma to show that 2T-1 provides enough moments for every consumed step of propagation on forces.take (T-1). Then prove that when forces.length < T, the entire validForcing sequence fits within the budget, so the full set of non-boundary vertices is recovered. This requires explicit counting arguments in Lean that connect the abstract m in the milestone to the specific graph and forces in HiddenQRecoveryGoal.",
    "obligation_id": "finite_horizon",
    "claim_excerpt": "\"and known q on B: prove correctness of the explicitly defined reconstruction on recovered vertices, the squared l2 midpoint error bound on unrecovered vertices, and exact full recovery when T exceeds the forcing-sequence length.\" (finite-horizon and length constraints are used but not proved within the main theorem.)",
    "scope_justification": "Having enough observed moments is a necessary precondition for both correct propagation and the full-recovery clause. Without connecting T to forces.length, the hypotheses may be insufficient for the claimed reconstruction.",
    "source": "skeptic",
    "assessment_status": "reported",
    "source_iteration": 1
  },
  {
    "gap_id": "gap_error_bound_global_1",
    "description": "The verified MidpointErrorGoal provides only a pointwise ordered-field inequality. The proposal does not yet complete the graph-level argument that squaredError B qhat q \u2264 remainingBound w recovered.1 in HiddenQRecoveryGoal.\n\nTo use the midpoint lemma, one must show for each unrecovered vertex x (i.e. x \u2209 B and x \u2209 recovered.1) that:\n1. qhat x = capacity w x / 2 by the definition of estimate;\n2. q x lies in the interval [0, capacity w x] using the hypothesis 0 \u2264 q x \u2227 q x \u2264 capacity w x;\n3. squaredError B qhat q is the sum over all x \u2209 B of (qhat x - q x)^2, and remainingBound w recovered.1 is the sum over all x \u2209 recovered.1 of (capacity w x / 2)^2;\n4. Recovered vertices contribute zero to both sides.\n\nNone of these identifications, nor the per-vertex application of the midpoint inequality and accumulation over x, has been formalized.",
    "severity": "fatal",
    "scope": "general_proof",
    "suggested_repair": "In Lean, fix an arbitrary vertex x and perform a case split: (i) x \u2208 B, (ii) x \u2208 recovered.1 \\ B, (iii) x \u2209 B \u222a recovered.1. Show in each case that the corresponding summand in squaredError B qhat q is \u2264 the summand in remainingBound w recovered.1:\n- In case (i), both sides are 0 using knownQ x = q x.\n- In case (ii), use the reconstruction lemma to get qhat x = q x, so the squared error term is 0 and bounded by any nonnegative remainingBound term (which is 0 at x by definition).\n- In case (iii), instantiate MidpointErrorGoal with a=0, b=capacity w x, t=q x to obtain $(qhat x - q x)^2 \u2264 (capacity w x/2)^2$ since qhat x is the midpoint.\nThen argue that both squaredError and remainingBound are sums over List.finRange N, and sum the pointwise inequalities to obtain the desired global bound.",
    "obligation_id": "error_bound",
    "claim_excerpt": "\"squaredError B qhat q \u2264 remainingBound w recovered.1\" is asserted in HiddenQRecoveryGoal, but only the supporting midpoint inequality is proved; its integration with the estimator definition and the summation has not been carried out.",
    "scope_justification": "The squared-error bound is one of the three main conclusions of HiddenQRecoveryGoal. Without lifting the pointwise midpoint inequality to the graph-wide sums that define squaredError and remainingBound, this conjunct remains unproved.",
    "source": "skeptic",
    "assessment_status": "reported",
    "source_iteration": 1
  },
  {
    "gap_id": "gap_full_recovery_clause_1",
    "description": "The final conjunct of HiddenQRecoveryGoal states\n$$(forces.length < T \u2192 \u2200 x, qhat x = q x),$$\nclaiming exact full recovery when the observation horizon T exceeds the forcing-sequence length. The current work does not prove that recovered.1 equals all vertices (or at least all non-boundary vertices) under this hypothesis, nor that estimate agrees with q on every vertex in that case.\n\nIn particular, even if reconstruction on recovered.1 were established, one still needs a separate argument that when forces.length < T, propagate has processed the entire validForcing sequence and that this sequence colors all vertices (as encoded in validForcing w B forces).",
    "severity": "fatal",
    "scope": "general_proof",
    "suggested_repair": "Prove two lemmas in Lean:\n1. From validForcing w B forces, deduce that the final colored set after processing the entire list forces is the full vertex set (or that every x is either in B or is colored by some step), using the base case of validForcing which requires \u2200 x, x \u2208 C when rest = [].\n2. Show that when forces.length < T, recoveredState w B data T forces processes all entries of forces (since it uses forces.take (T-1)), so recovered.1 is exactly the final colored set from (1).\nCombining these with the reconstruction lemma, derive \u2200 x, qhat x = q x under forces.length < T by a case analysis on whether x \u2208 B or x \u2208 recovered.1.",
    "obligation_id": "finite_horizon",
    "claim_excerpt": "\"and exact full recovery when T exceeds the forcing-sequence length\" and formally: \"(forces.length < T \u2192 \u2200 x, qhat x = q x)\" in HiddenQRecoveryGoal.",
    "scope_justification": "The full-recovery clause is a key part of the theorem\u2019s guarantee. Without connecting the horizon condition forces.length < T to complete coloring and reconstruction on every vertex, this clause is unsupported.",
    "source": "skeptic",
    "assessment_status": "reported",
    "source_iteration": 1
  },
  {
    "gap_id": "gap_lean_certificate_main_1",
    "description": "There is still no Lean proof for the main target MathAILab.HiddenQRecoveryGoal. The only verified Lean artifact is the supporting milestone MathAILab.MidpointErrorGoal. Thus, no part of the combined probabilistic, algebraic, and combinatorial reasoning for hidden-q recovery has been machine-checked at the level of the full theorem.",
    "severity": "fatal",
    "scope": "general_proof",
    "suggested_repair": "Begin constructing a Lean proof of HiddenQRecoveryGoal that explicitly invokes the already-verified milestones (such as MidpointErrorGoal and the listed HiddenQMilestones where available) as lemmas. Incrementally formalize the remaining obligations identified above: observations_to_moments, forcing_invariant, reconstruction, finite_horizon, and error_bound, each as intermediate theorems in the same namespace. Once these are proved, combine them to supply a complete Lean proof term for HiddenQRecoveryGoal.",
    "obligation_id": "lean_certificate",
    "claim_excerpt": "\"Prove HiddenQRecoveryGoal, not a component or example.\" and the formal constant `def HiddenQRecoveryGoal : Prop := ...` remains without an accompanying theorem establishing it.",
    "scope_justification": "The benchmark\u2019s success criterion is a Lean-certified proof of MathAILab.HiddenQRecoveryGoal. Without any such certificate, the theorem cannot be considered verified regardless of the informal reasoning.",
    "source": "skeptic",
    "assessment_status": "reported",
    "source_iteration": 1
  },
  {
    "gap_id": "verification_1_1",
    "description": "No Lean certificate was submitted. Natural-language reasoning alone is not checked by Lean.",
    "severity": "unassessed",
    "source": "verification",
    "scope": "general_proof",
    "assessment_status": "checker_finding",
    "source_iteration": 1
  },
  {
    "gap_id": "author_1_1",
    "description": "obligation_id=observations_to_moments: The renewal-based derivation that boundaryMoment from truncateData reproduces the true boundary moments of first-hit data is not proved here. This connection is essential to link the probabilistic observations to the algebraic moment system used in reconstruction.",
    "severity": "unassessed",
    "source": "author",
    "scope": "general_proof",
    "assessment_status": "self_reported",
    "source_iteration": 1
  },
  {
    "gap_id": "author_1_2",
    "description": "obligation_id=forcing_invariant: It is not yet shown that propagate with a valid zero-forcing sequence preserves agreement with the true moments at each forcing step. Without this, we cannot guarantee correctness of recoveredState.",
    "severity": "unassessed",
    "source": "author",
    "scope": "general_proof",
    "assessment_status": "self_reported",
    "source_iteration": 1
  },
  {
    "gap_id": "author_1_3",
    "description": "obligation_id=reconstruction: The fact that estimate recovers q exactly on all vertices in recovered.1, using recovered moments and capacity, is not proved. This requires connecting the reconstructed diagonal of the transition kernel to killing rates.",
    "severity": "unassessed",
    "source": "author",
    "scope": "general_proof",
    "assessment_status": "self_reported",
    "source_iteration": 1
  },
  {
    "gap_id": "author_1_4",
    "description": "obligation_id=finite_horizon: The explicit bound on observation horizon T in terms of the forcing sequence length (and the number of hidden vertices) is not established in this proposal, apart from the separate index-budget milestone. A full proof must ensure sufficient moments are available at every step.",
    "severity": "unassessed",
    "source": "author",
    "scope": "general_proof",
    "assessment_status": "self_reported",
    "source_iteration": 1
  },
  {
    "gap_id": "author_1_5",
    "description": "obligation_id=error_bound: The present proof establishes only the pointwise midpoint inequality in an ordered field. It is not yet shown that the estimator on unrecovered vertices is exactly the midpoint of the admissible interval [0,capacity w x], nor that squaredError B qhat q equals the sum of such pointwise errors and is bounded by remainingBound w recovered.1.",
    "severity": "unassessed",
    "source": "author",
    "scope": "general_proof",
    "assessment_status": "self_reported",
    "source_iteration": 1
  },
  {
    "gap_id": "author_1_6",
    "description": "obligation_id=lean_certificate: No Lean certificate is supplied yet for the full target MathAILab.HiddenQRecoveryGoal (q-hidden-zero-forcing-v1). The current Lean proof applies only to the supporting milestone MathAILab.MidpointErrorGoal.",
    "severity": "unassessed",
    "source": "author",
    "scope": "general_proof",
    "assessment_status": "self_reported",
    "source_iteration": 1
  },
  {
    "gap_id": "author_1_7",
    "description": "scope_extension: This proposal does not address any extensions such as non-zero-forcing observation sets, noisy data, or graphs beyond the admissible finite symmetric weighted setting; these remain outside the present scope.",
    "severity": "unassessed",
    "source": "author",
    "scope": "general_proof",
    "assessment_status": "self_reported",
    "source_iteration": 1
  }
]

### Claimed repairs

[]

### Verification

```json
{
  "engine": "lean4",
  "status": "inconclusive",
  "target": "formal_proof",
  "scope": "Only the repository-owned Lean statement; prose and experimental modelling require review.",
  "independently_verified": false,
  "certificate_valid": null,
  "checks": [],
  "gaps": [
    "No Lean certificate was submitted. Natural-language reasoning alone is not checked by Lean."
  ],
  "summary": "No formal proof has been verified.",
  "benchmark_sha256": "62271456960adae0957543e538d7e498f788bc7db181e98755d9f10a2cf9cdfb",
  "target_id": "q-hidden-zero-forcing-v1",
  "formal_target": "MathAILab.HiddenQRecoveryGoal",
  "narrative_alignment": {
    "claim_text_matches": false,
    "assumptions_text_match": false,
    "semantic_equivalence": "not_assessed",
    "blocks_formal_check": false
  },
  "target_binding": "repository_owned"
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
  "lean_proof_submitted": false,
  "proof_changed": null,
  "repair_links": [],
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
  "reported_gap_count": 8,
  "actionable_gap_count": 8,
  "confirmed_gap_ids": [],
  "dismissed_gap_ids": [],
  "unreviewed_gap_ids": [
    "gap_error_bound_global_1",
    "gap_finite_horizon_1",
    "gap_forcing_invariant_1",
    "gap_full_recovery_clause_1",
    "gap_lean_certificate_main_1",
    "gap_observations_to_moments_1",
    "gap_reconstruction_1",
    "gap_scope_extension_note_1"
  ],
  "reviewed_precision": null,
  "claim_text_matches": false,
  "assumptions_text_match": false,
  "narrative_equivalence": "not_assessed",
  "testable_findings": 0
}
```

### VA evaluation

Prediction accuracy is measured against conclusive checker results; the diagnostic explanation remains unreviewed. Not comparable to the 0–3 proof rubric.

```json
{
  "predicted_status": "not_verified",
  "checker_status": "inconclusive",
  "prediction_correct": null,
  "abstained": false,
  "diagnosis_validated": false
}
```

## Usage

```json
{
  "input_tokens": 76561,
  "output_tokens": 22873,
  "total_tokens": 99434,
  "metadata_missing_calls": 1
}
```

Prompts, raw model responses, simulator results, and errors are in `events.jsonl`. Iteration snapshots are in `iterations.jsonl`. Self-contained agent training records are in `agent_evaluations.jsonl`. Independent reviews are stored separately.
