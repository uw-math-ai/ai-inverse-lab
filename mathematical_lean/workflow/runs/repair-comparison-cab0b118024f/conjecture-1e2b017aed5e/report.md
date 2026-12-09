# Conjecture generation and proof experiment

## Outcome

Research brief: Repair the historically unresolved generated theorem with checked reuse.

Status: **completed**. Stop reason: `global_budget_exhausted`.

**1 CA-authored drafts, 1 separate encoding versions; 1 verified statements; 0 checked reuse results.**
Proof loops started: **5 / 5**. Model requests: **10 / 10**.

The loop cap is a maximum, not a requirement to spend all 30 attempts. Draft generation and statement review are setup calls under the same global model-call cap. Every proof retry and transfer attempt consumes a proof loop. A completed orchestration step does not imply a proof succeeded.

Author and statement reviewer model: `gpt-4.1`. Formalizer: `gpt-4.1`.

This is a narrow algebra research-workflow experiment. CA chooses the mathematical claims. A statement formalizer can translate an unchanged CA claim into a new encoding version; the server renders validated polynomial relations into universally quantified field statements. No claim of mathematical novelty or hidden-potential recovery is made.

## Main findings

- Claim generation produced 1 drafts; 0 could not be expressed in the supported statement language.
- Exact rational screening rejected 0 encodings. Screening and prose-to-formula alignment must be checked before proof search.
- Lean verified 1 frozen statements. A successful formalizer or bounded tactic completion is recorded separately from the author's initial certificate.
- Checked reuse has not been demonstrated in this run. A verified starting lemma alone does not complete the proposed research cycle.

## Workflow

```mermaid
flowchart LR
A[CA proposes conjectures] --> B[Exact rational screening]
B --> C[Skeptic statement review]
C --> D[Recorded operator review and freeze]
D --> E[CA proof attempt]
E --> F[Lean and optional formalizer]
F -->|Unresolved| E
F -->|Verified| G[Checked lemma]
G --> H[CA proposes a follow-up]
H --> B
```

Every frozen target has a content fingerprint. Proof repair cannot edit its assumptions or conclusion. Operator reviews are labelled assistant or human; an assistant review is not presented as independent human approval. Critic opinions and finite screening are separate from kernel verification.

## Generated conjectures

| ID | CA title | State | Rational screen | Frozen fingerprint |
| --- | --- | --- | --- | --- |
| c007 | Sufficient condition: Composition of injective affine maps is injective | verified | no_counterexample_found | fabafb611b12a640 |
| c011 | Injectivity of triple composition of affine maps under nonzero scaling factors | unresolved | no_counterexample_found | 9e4ababf4941398a |

### c007 Sufficient condition: Composition of injective affine maps is injective

**CA claim:** For all a,b,c,d,x,y in field K, if a != 0 and c != 0, then ((a*c)*x + (a*d + b) = (a*c)*y + (a*d + b)) implies x = y.

**Motivation:** Injectivity of an affine map f(x) = a*x + b depends on a != 0. The composition of two such maps has linear part a*c. If a and c are nonzero, the composition is injective since a*c is nonzero.

**Canonical statement:**

```lean
∀ (K : Type) [Lean.Grind.Field K] (a b c d x y : K), (a ≠ 0) → (c ≠ 0) → ((((a * c) * x) + ((a * d) + b)) = (((a * c) * y) + ((a * d) + b))) → ((x = y))
```

Screened 1024 assignments; 111 satisfied the hypotheses. Finding no counterexample does not establish a universal theorem or cover all field characteristics.

**Skeptic:** alignment `aligned`; worth pursuing `True`.

The original prose claim states that for all elements a,b,c,d,x,y in a field K, if a and c are nonzero, then equality of the affine expressions ((a*c)*x + (a*d + b)) and ((a*c)*y + (a*d + b)) implies x = y. The canonical formal statement exactly matches this, using implication chains for the assumptions and the equation in the conclusion. The assumptions and conclusion correspond exactly to the original text, with no inconsistencies or variable renamings. The logical structure is an implication chain from nonzero a and c and equal affine expressions to x = y. The encoding correctly distinguishes assumptions and conclusions and preserves the meaning. Finite rational samples did not find a counterexample, supporting correctness. Hence, the formalization is well-aligned with the original claim. The reasoning corresponds to injectivity of an affine map with linear coefficient a*c, which is nonzero if a and c are nonzero, justifying injectivity and the conclusion x = y.

**Objection:** None apparent. The claim is a standard fact about invertibility of multiplication by a nonzero scalar in a field and linear injectivity of affine maps with nonzero multipliers. There is no apparent mismatch or inconsistency or error or undue novelty claim. The screening notes that rational finite samples do not constitute a formal proof, which is appropriate, not an objection.

**Freeze review (assistant):** I checked the canonical formula against the unchanged CA prose: a and c are nonzero, equality of the two composed affine outputs is a hypothesis, and x=y is the sole conclusion. All variables range over an arbitrary nontrivial field. This fixes the earlier implication/conjunction mismatch without adding assumptions or claiming novelty. The rational screen is diagnostic only.

**Statement formalization:** a new encoding of CA draft `c004`; its original prose was retained. The claim states that for all elements a, b, c, d, x, y in a field K, if a and c are nonzero and the affine expressions ((a*c)*x + (a*d + b)) and ((a*c)*y + (a*d + b)) are equal, then x and y must be equal. This expresses the injectivity of the composed affine map with linear part a*c, where nonzero a and c ensure a*c is nonzero, allowing cancellation to conclude x = y.


### c011 Injectivity of triple composition of affine maps under nonzero scaling factors

**CA claim:** ∀ (K : Type) [Lean.Grind.Field K] (a b c d u v x y : K), (a ≠ 0) → (c ≠ 0) → (u ≠ 0) → ((((a * c * u) * x) + ((a * c * v) + (a * d) + b)) = (((a * c * u) * y) + ((a * c * v) + (a * d) + b))) → (x = y)

**Motivation:** Consider a composition of three affine maps over a field. Extending the known two-map composition injectivity criterion to three maps is natural and useful to understand longer compositions.

**Canonical statement:**

```lean
∀ (K : Type) [Lean.Grind.Field K] (a b c d x y u v : K), (a ≠ 0) → (c ≠ 0) → (u ≠ 0) → (((((a * c) * u) * x) + ((((a * c) * v) + (a * d)) + b)) = ((((a * c) * u) * y) + ((((a * c) * v) + (a * d)) + b))) → ((x = y))
```

Screened 1024 assignments; 99 satisfied the hypotheses. Finding no counterexample does not establish a universal theorem or cover all field characteristics.

**Skeptic:** alignment `aligned`; worth pursuing `True`.

The claim precisely formalizes the injectivity of a triple composition of affine maps over an arbitrary field. Since each individual affine map is of the form x ↦ a*x + b, with a nonzero for injectivity, the product of the three scaling factors (a * c * u) being nonzero ensures the composed map is injective. The universal quantification over fields aligns with the natural-language claim and the assumptions align with injectivity criteria. The insight that injectivity is preserved through composition with nonzero scaling factors is standard but important, and the claim embodies it exactly.

**Objection:** No direct objection since the claim holds in all fields and matches the natural-language intent. However, the proof depends heavily on the field properties, particularly lack of zero divisors and invertibility of nonzero elements, thus the assumption that K is a field is crucial. In more general rings, this might fail.

**Freeze review (assistant):** I checked that the expanded polynomial is the composition of affine maps with slopes a, c, u and offsets b, d, v. Its three nonzero hypotheses plus equality of outputs imply x=y, matching the CA statement; the reordered universal variable list changes no meaning. This is a distinct extension of c007. Reuse is only accepted after the compiled proof references the freshly checked parent lemma.

**Intended dependency:** `c007`. Reuse succeeds only when a freshly checked final proof's printed term references the supplied lemma.

## Iteration ledger

| Loop | Candidate | Author check | Final check | Formalizer | Compiled reuse | Model calls in loop |
| ---: | --- | --- | --- | --- | --- | ---: |
| 1 | c011 | failed | failed | yes | False | 2 |
| 2 | c011 | failed | failed | yes | False | 2 |
| 3 | c011 | failed | rejected | yes | False | 2 |
| 4 | c011 | failed | rejected | yes | False | 2 |
| 5 | c011 | failed | verified | yes | False | 2 |

## Representative iterations

Selected deterministically: the first and last attempt for each conjecture, the first failure, and the first formalizer attempt using structured lemma applications, with up to eight detailed examples. The complete ledger above and JSON records preserve every completed attempt; interrupted loops are marked separately.

### Loop 1 Injectivity of triple composition of affine maps under nonzero scaling factors

1. **Claim and assumptions:** frozen `9e4ababf4941398a`; no statement revision during this attempt.
2. **Earlier review:** The claim precisely formalizes the injectivity of a triple composition of affine maps over an arbitrary field. Since each individual affine map is of the form x ↦ a*x + b, with a nonzero for injectivity, the product of the three scaling factors (a * c * u) being nonzero ensures the composed map is injective. The universal quantification over fields aligns with the natural-language claim and the assumptions align with injectivity criteria. The insight that injectivity is preserved through composition with nonzero scaling factors is standard but important, and the claim embodies it exactly.
3. **CA proof attempt:**

We are given an equation representing the outputs of a triple composition of affine maps evaluated at x and y, under the assumption that all scaling factors a, c, and u are nonzero. By rearranging the terms, we observe that the shared offset (a * c * v + a * d + b) can be subtracted from both sides, yielding equality of (a * c * u) * x and (a * c * u) * y. Since (a * c * u) ≠ 0 (because a, c, u ≠ 0 in a field), the mapping x ↦ (a * c * u) * x is injective. Thus, from (a * c * u) * x = (a * c * u) * y, we conclude x = y. This matches the pattern of MathAILab.lemma0 when we set its slope parameter a := a * c * u and the second coefficient c := 1 (since our c-parameter in lemma0 multiplies by 1 in order to match the structure). Instead, we organize the rewritten equation to match lemma0 exactly as follows: (a * c * u) ((x) + (v + d/(c*u) + b/(a*c*u))) so that the 'b' and 'd' arguments are absorbed into an offset shift. By bypassing this complication, we instead treat the structure directly: apply lemma0 with slope parameter a' = a * c * u and b' = a * c * v + a * d + b, and offset parameter c' = 1 (since we have no further scaling), d' = 0. The assumption (a * c * u) ≠ 0 holds by field multiplication, as does c' ≠ 0. Therefore, all requirements of lemma0 are met and we obtain x = y.

4. **Author certificate check:** `failed`. The submitted proof did not close the frozen statement.

**Repair decision:** local_repair

**CA's proposed correction (unverified):** {'diagnostic': 'Unknown identifier `h_acu_ne` and mismatched application arguments to lemma0.', 'cause': 'The previously suggested application of lemma0 used an unavailable hypothesis name and potentially incorrect parameter substitution: it did not match the b, c, and d slots of lemma0 to the structure of the expression after removing the shared offset; specifically, it had an extraneous summand. This led to both the identifier error and a type mismatch for field parameters.', 'change': 'Derive a new offset elimination step (namely, build h_eq_reduced via rw h4), then apply lemma0 to the equation of the form k*x + b = k*y + b, using slope k := a*c*u (which is nonzero by assumptions), and the appropriate constant and offset arguments.', 'expected_check': "The checker should see that all the required conditions for the supporting lemma are established: slope parameter is nonzero, extra offset is zero, and the equations are structurally aligned. The goal then follows by the lemma's injectivity."}

**Observed repair assessment:** {'plan_changed': True, 'diagnostic_changed': True, 'repair_intent_complete': True, 'author_verified': False, 'note': 'Plan or diagnostic changes are search activity, not proof of mathematical progress.'}

5. **Formalizer:** We introduce all variables and assumptions. First, we observe (a * c * u) ≠ 0 by field algebra. Then, the given equation can be rewritten to (a * c * u * x + (a * c * v + a * d + b)) = (a * c * u * y + (a * c * v + a * d + b)), i.e. bringing both sides into the form needed for lemma0 with parameters: slope=a*c*u, translation=a*c*v+a*d+b, next parameter c=1, d=0. All lemma hypotheses are now established. Applying lemma0 gives x = y.

6. **Final certificate:**

```lean
intro K inst a b c d x y u v h1 h2 h3 h4
have h_acu : (a * c * u) ≠ 0 := by
  grind
have h_eq : (a * c * u * x + (a * c * v + a * d + b)) = (a * c * u * y + (a * c * v + a * d + b)) := by
have x_equals_y := MathAILab.lemma0 K (((a * c) * u)) (((((a * c) * v) + (a * d)) + b)) (1) (0) (x) (y) h_acu (by grind) h_eq
  rw h4
apply MathAILab.lemma0 K inst (a * c * u) (a * c * v + a * d + b) 1 0 x y h_acu
  grind
  exact h_eq
```

7. **Independent check:** `failed`; axiom audit not passed; compiled lemma reference `False`.

8. **Outcome:** Unresolved; diagnostics retained for the next bounded repair.

Check trace: full_plan: failed; bounded_search: failed; bounded_search: failed; bounded_search: failed.

Checker diagnostic excerpt:

```text
{"caption":"","data":"unsolved goals\nK : Type\ninst : Lean.Grind.Field K\na b c d x y u v : K\nh1 : a ≠ 0\nh2 : c ≠ 0\nh3 : u ≠ 0\nh4 : a * c * u * x + (a * c * v + a * d + b) = a * c * u * y + (a * c * v + a * d + b)\nh_acu : a * c * u ≠ 0\n⊢ a * c * u * x + (a * c * v + a * d + b) = a * c * u * y + (a * c * v + a * d + b)","endPos":{"column":105,"line":16},"fileName":"Candidate.lean","isSilent":false,"keepFullRange":false,"kind":"Tactic.unsolvedGoals","pos":{"column":103,"line":16},"severity":"error"}
{"caption":"","data":"Application type mismatch: The argument\n  h_eq\nhas type\n  a * c * u * x + (a * c * v + a * d + b) = a * c * u * y + (a * c * v + a * d + b)\nbut is expected to have type\n  a * c * u * 1 * x + (a * c * u * 0 + (a * c * v + a * d + b)) =\n    a * c * u * 1 * y + (a * c * u * 0 + (a * c * v + a * d + b))\nin the application\n  lemma0 K (a * c * u) (a * c * v + a * d + b) 1 0 x y h_acu ?m.155 h_eq","endPos":{"column":127,"line":17},"fileName":"Candidate.lean","isSilent":false,"keepFullRange":false,"kind":"[anonymous]","pos":{"column":123,"line":17},"severity":"error"}
{"caption":"","data":"unsolved goals\nK : Type\ninst : Lean.Grind.Field K\na b c d x y u v : K\nh1 : a ≠ 0\nh2 : c ≠ 0\nh3 : u ≠ 0\nh4 : a * c * u * x + (a * c * v + a * d + b) = a * c * u * y + (a * c * v + a * d + b)\nh_acu : a * c * u ≠ 0\nh_eq : a * c * u * x + (a * c * v + a * d + b) = a * c * u * y + (a * c * v + a * d + b)\n⊢ x = y","endPos":{"column":14,"line":21},"fileName":"Candidate.lean","isSilent":false,"keepFullRange":false,"kind":"Tactic.unsolvedGoals","pos":{"column":58,"line":12},"severity":"error"}
{"caption":"","data":"'MathAILab.candidate' depends on axioms: [propext, sorryAx, Classical.choice, Quot.sound]","endPos":{"column":6,"line":22},"fileName":"Candidate.lean
```


### Loop 5 Injectivity of triple composition of affine maps under nonzero scaling factors

1. **Claim and assumptions:** frozen `9e4ababf4941398a`; no statement revision during this attempt.
2. **Earlier review:** The claim precisely formalizes the injectivity of a triple composition of affine maps over an arbitrary field. Since each individual affine map is of the form x ↦ a*x + b, with a nonzero for injectivity, the product of the three scaling factors (a * c * u) being nonzero ensures the composed map is injective. The universal quantification over fields aligns with the natural-language claim and the assumptions align with injectivity criteria. The insight that injectivity is preserved through composition with nonzero scaling factors is standard but important, and the claim embodies it exactly.
3. **CA proof attempt:**

Let K be a field and a, b, c, d, x, y, u, v ∈ K with a ≠ 0, c ≠ 0, u ≠ 0, and suppose
(((((a * c) * u) * x) + ((((a * c) * v) + (a * d)) + b)) = ((((a * c) * u) * y) + ((((a * c) * v) + (a * d)) + b))).
Define s := a * c * u and t := (a * c) * v + a * d + b.
Then the equation is s * x + t = s * y + t, so s * x = s * y. Since s ≠ 0, we may cancel s and conclude x = y by field properties (injectivity of nonzero scaling).

To formally invoke MathAILab.lemma0, observe that the frozen goal reduces to the lemma for scaling factor (a * c * u), offset (a * c * v + a * d + b), slope 1, and offset 0:
Letting a₁ := a * c * u, b₁ := (a * c) * v + a * d + b, c₁ := 1, d₁ := 0, we fit our conclusion to lemma0 with the given hypotheses: a₁ ≠ 0 (follows from a, c, u nonzero), c₁ = 1 ≠ 0 (always in a field), and the required equality matches after basic algebra. The conclusion x = y then follows by applying lemma0.

4. **Author certificate check:** `failed`. The submitted proof did not close the frozen statement.

**Repair decision:** change_strategy

**CA's proposed correction (unverified):** {'diagnostic': 'Application type mismatch for 1 ≠ 0 hypothesis.', 'cause': "Previously, 'h_unit' referenced Nat instead of the field K; the supporting lemma expects the field's 1 ≠ 0, not the natural number 1 ≠ 0.", 'change': "Directly supply 'grind' as a proof for 1 ≠ 0 (the field axiom) in the application of lemma0, so Lean proves this using the field instance.", 'expected_check': 'Lean should now accept the application of lemma0, as all hypotheses are correctly discharged: a * c * u ≠ 0 via h_slope, 1 ≠ 0 by field axioms via grind, and the polynomial equality by h_rewrite. Then x = y follows directly.'}

**Observed repair assessment:** {'plan_changed': True, 'diagnostic_changed': True, 'repair_intent_complete': True, 'author_verified': False, 'note': 'Plan or diagnostic changes are search activity, not proof of mathematical progress.'}

**Previous application obligations:** {'result_name': 'lemma0_result', 'after_step': 4, 'obligations': [{'expected_type': '((a * c) * u) ≠ 0', 'relation': {'left': 'a * c * u', 'relation': 'ne', 'right': '0'}, 'supplied_proof': 'h_slope', 'probe': {'status': 'verified', 'source_sha256': '3a289d5e9e839b56b55f7f45db61ea9255745630a1b3570e231c09bca862ce7b', 'scope': 'Consequence of frozen assumptions via grind; does not validate the supplied local proof reference.', 'interpretation': 'Verified consequence'}}, {'expected_type': '1 ≠ 0', 'relation': {'left': '1', 'relation': 'ne', 'right': '0'}, 'supplied_proof': 'h_unit', 'probe': {'status': 'verified', 'source_sha256': 'c15401a569af98ed123635427d1cf167f0d97a1f7b53fac929615d0e823428b0', 'scope': 'Consequence of frozen assumptions via grind; does not validate the supplied local proof reference.', 'interpretation': 'Verified consequence'}}, {'expected_type': '(((((a * c) * u) * 1) * x) + ((((a * c) * u) * 0) + ((((a * c) * v) + (a * d)) + b))) = (((((a * c) * u) * 1) * y) + ((((a * c) * u) * 0) + ((((a * c) * v) + (a * d)) + b)))', 'relation': {'left': 'a * c * u * 1 * x + (a * c * u * 0 + (a * c * v + a * d + b))', 'relation': 'eq', 'right': 'a * c * u * 1 * y + (a * c * u * 0 + (a * c * v + a * d + b))'}, 'supplied_proof': 'h_eq', 'probe': {'status': 'verified', 'source_sha256': 'baf2157f2f457112b7e0e61c4790cafc7939356f4fd89226b11215d105387b5b', 'scope': 'Consequence of frozen assumptions via grind; does not validate the supplied local proof reference.', 'interpretation': 'Verified consequence'}}], 'conclusion': ['x = y'], 'status': 'instantiated_types_only_not_verified'}

5. **Formalizer:** The original argument tried to apply lemma0 with a polynomial equality that omitted the explicit multiplications by 1 and 0 required by the substituted variables for c = 1 and d = 0. This led to a type mismatch in the third hypothesis of lemma0. The fixed plan is to explicitly introduce the required polynomial equality as h_eq_exp, using grind to prove this fact. Then apply lemma0 with all hypotheses correctly structured for Lean's checker, finishing the conclusion with exact.

6. **Final certificate:**

```lean
intro K inst a b c d x y u v h1 h2 h3 h4
have h_slope : (a * c * u) ≠ 0 := by grind
have h_eq_exp : ((((a * c * u) * 1) * x) + ((a * c * u) * 0 + ((a * c * v) + a * d + b))) = ((((a * c * u) * 1) * y) + ((a * c * u) * 0 + ((a * c * v) + a * d + b))) := by grind
have lemma0_result := MathAILab.lemma0 K (((a * c) * u)) (((((a * c) * v) + (a * d)) + b)) (1) (0) (x) (y) h_slope (by grind) h_eq_exp
have lemma0_result := MathAILab.lemma0 K (a * c * u) ((a * c * v) + a * d + b) 1 0 x y h_slope (by grind) h_eq_exp
exact lemma0_result
```

7. **Independent check:** `verified`; axiom audit ['propext', 'Classical.choice', 'Quot.sound']; compiled lemma reference `False`.

8. **Outcome:** Verified result retained.

Check trace: full_plan: verified.

## Run interventions and next steps

- Three failure contexts for the same frozen three-map theorem, paired feedback conditions. Same model, typed schemas, frozen target, supporting lemma, max five loops and ten requests per arm. Alternating order. No target proof supplied. Not a cross-problem success-rate estimate.
- Condition: repair_controller; source failure loop 13. Iteration 0 is supplied historical context, not a new proof attempt.
- The root theorem was imported from the earlier run and is freshly checked when used. Only verification of c011 in the new records counts as an experiment success.

## Usage and interpretation

Recorded input tokens: 74,568. Output tokens: 7,068. Missing usage records: 0.

A verified result means Lean checked the frozen formal statement and allowed axioms. It does not certify novelty, usefulness, or all accompanying prose. A compiled lemma reference demonstrates formal reuse, not that the lemma was mathematically indispensable or caused better performance.

The elementary topic and restricted statement language make this an initial workflow demonstration with live models. Open-ended theorem generation, arbitrary Lean declarations, mathematical-library retrieval, and hidden-q research remain outside this experiment.

## Audit files

- [Session state and candidate provenance](discovery-state.json)
- [Run summary](summary.json)
- [Original requests and responses](events.jsonl)
- [All proof iterations](iterations.jsonl)
