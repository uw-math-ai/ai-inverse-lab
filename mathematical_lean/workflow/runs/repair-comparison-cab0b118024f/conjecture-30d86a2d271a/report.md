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
| 1 | c011 | rejected | failed | yes | False | 2 |
| 2 | c011 | failed | failed | yes | False | 2 |
| 3 | c011 | rejected | rejected | yes | False | 2 |
| 4 | c011 | rejected | failed | yes | False | 2 |
| 5 | c011 | failed | verified | yes | False | 2 |

## Representative iterations

Selected deterministically: the first and last attempt for each conjecture, the first failure, and the first formalizer attempt using structured lemma applications, with up to eight detailed examples. The complete ledger above and JSON records preserve every completed attempt; interrupted loops are marked separately.

### Loop 1 Injectivity of triple composition of affine maps under nonzero scaling factors

1. **Claim and assumptions:** frozen `9e4ababf4941398a`; no statement revision during this attempt.
2. **Earlier review:** The claim precisely formalizes the injectivity of a triple composition of affine maps over an arbitrary field. Since each individual affine map is of the form x ↦ a*x + b, with a nonzero for injectivity, the product of the three scaling factors (a * c * u) being nonzero ensures the composed map is injective. The universal quantification over fields aligns with the natural-language claim and the assumptions align with injectivity criteria. The insight that injectivity is preserved through composition with nonzero scaling factors is standard but important, and the claim embodies it exactly.
3. **CA proof attempt:**

We introduce all variables. The aim is to infer x = y from the equation involving triple composition of affine maps. We observe that we can see the given equation as the equality of the outputs of a map with nonzero slope ((a * c) * u) and offset ((a * c) * v + a * d + b) evaluated at x and y. We recognize that MathAILab.lemma0 applies to the equation of the form ((slope) * x) + (offset) = ((slope) * y) + (offset) when the slope is nonzero, producing x = y. To fit the supporting lemma, we rewrite the equation to match, observing: let s = (a * c) * u and k = (a * c) * v + a * d + b. Then the equation is (s * x) + k = (s * y) + k. The hypotheses h1: a ≠ 0, h2: c ≠ 0, h3: u ≠ 0 ensure s ≠ 0 because the product of nonzero field elements is nonzero. Thus, we set a ↦ (a * c) * u, b ↦ b, c ↦ 1, d ↦ (a * c) * v + a * d, x ↦ x, y ↦ y in the supporting lemma: the only requirement is (a * c) * u ≠ 0 (true), 1 ≠ 0 (true in any field), and our equation. But lemma0 requires two affine steps (x ↦ a * x + b, then x ↦ c * x + d): to make this work, we use c = 1 and d = (a * c) * v + a * d, which makes (a * c) * x + ((a * c) * v + a * d + b) as the offset. Thus, our equation matches, and we may directly apply lemma0.

4. **Author certificate check:** `rejected`. Hypothesis proofs must be local names, grind, or assumption.

**Repair decision:** local_repair

**CA's proposed correction (unverified):** {'diagnostic': "Scalar argument count must match the supporting lemma's ordered variables.", 'cause': 'The previous mapping used five non-offset arguments, but lemma0 expects six: a, b, c, d, x, y, with each of a, c standing for a slope, and b, d for offset.', 'change': "Carefully match the equation structure to lemma0's parameters, writing the original map as (a*c*u)*x + (a*c*v + a*d + b), picking a = a*c*u, b = (a*c*v + a*d + b), c = 1, d = 0 so that (a * c * u) * x + (a * c * v + a * d + b) = (a*c*u)*x + (a*c*v + a*d + b), which fits lemma0.", 'expected_check': 'The checker should confirm that with this substitution, all lemma0 hypotheses are proved from the context, and its conclusion yields x = y.'}

**Observed repair assessment:** {'plan_changed': True, 'diagnostic_changed': True, 'repair_intent_complete': True, 'author_verified': False, 'note': 'Plan or diagnostic changes are search activity, not proof of mathematical progress.'}

5. **Formalizer:** We introduce all variables and hypotheses. The input equation can be rewritten into a form suitable for the supporting injectivity lemma MathAILab.lemma0: the map x ↦ (a*c*u) * x + ((a*c*v) + a*d + b) is affine over K with nonzero slope (since all three scale factors are nonzero). Both sides are rewritten to match the expected form. Then, using MathAILab.lemma0 with a = a*c*u, b = (a*c*v)+a*d+b, c = 1, d = 0, we instantiate the conclusion (x = y). Each supporting hypothesis is separately established: slope_ne shows the map is injective, one_ne_zero is always true in a field, and the equation has been rewritten as required.

6. **Final certificate:**

```lean
intro K inst a b c d x y u v h1 h2 h3 h4
have slope_ne : (a * c * u) ≠ 0 := by
  grind
have expand_left : ((((a * c) * u) * x) + ((((a * c) * v) + (a * d)) + b)) = ((a * c * u) * x + ((a * c * v) + a * d + b)) := by
  grind
have expand_right : ((((a * c) * u) * y) + ((((a * c) * v) + (a * d)) + b)) = ((a * c * u) * y + ((a * c * v) + a * d + b)) := by
  grind
have eq_form : ((a * c * u) * x + ((a * c * v) + a * d + b)) = ((a * c * u) * y + ((a * c * v) + a * d + b)) := by
  rw [←expand_left, ←expand_right] at h4
have lemma_result := MathAILab.lemma0 K (((a * c) * u)) (((((a * c) * v) + (a * d)) + b)) (1) (0) (x) (y) slope_ne one_ne_zero eq_form
have one_ne_zero : (1 : K) ≠ 0 := by
  grind
exact lemma_result
```

7. **Independent check:** `failed`; axiom audit not passed; compiled lemma reference `False`.

8. **Outcome:** Unresolved; diagnostics retained for the next bounded repair.

Check trace: full_plan: failed; bounded_search: rejected; bounded_search: failed.

Checker diagnostic excerpt:

```text
{"caption":"","data":"unsolved goals\nK : Type\ninst : Lean.Grind.Field K\na b c d x y u v : K\nh1 : a ≠ 0\nh2 : c ≠ 0\nh3 : u ≠ 0\nh4 : a * c * u * x + (a * c * v + a * d + b) = a * c * u * y + (a * c * v + a * d + b)\nslope_ne : a * c * u ≠ 0\nexpand_left : a * c * u * x + (a * c * v + a * d + b) = a * c * u * x + (a * c * v + a * d + b)\nexpand_right : a * c * u * y + (a * c * v + a * d + b) = a * c * u * y + (a * c * v + a * d + b)\n⊢ a * c * u * x + (a * c * v + a * d + b) = a * c * u * y + (a * c * v + a * d + b)","endPos":{"column":42,"line":21},"fileName":"Candidate.lean","isSilent":false,"keepFullRange":false,"kind":"Tactic.unsolvedGoals","pos":{"column":114,"line":20},"severity":"error"}
{"caption":"","data":"Unknown identifier `one_ne_zero`","endPos":{"column":128,"line":22},"fileName":"Candidate.lean","isSilent":false,"keepFullRange":false,"kind":"lean.unknownIdentifier._namedError","pos":{"column":117,"line":22},"severity":"error"}
{"caption":"","data":"'MathAILab.candidate' depends on axioms: [propext, sorryAx, Classical.choice, Quot.sound]","endPos":{"column":6,"line":26},"fileName":"Candidate.lean","isSilent":false,"keepFullRange":false,"kind":"[anonymous]","pos":{"column":0,"line":26},"severity":"information"}
{"caption":"","data":"theorem MathAILab.candidate : MathAILab.ConjectureGoal :=\nfun K [Lean.Grind.Field K] a b c d x y u v h1 h2 h3 h4 =>\n  have slope_ne := MathAILab.candidate._proof_1_1 K a c u h1 h2 h3;\n  have expand_left := MathAILab.candidate._proof_1_2 K a b c d x u v;\n  have expand_right := MathAILab.candidate._proof_1_2 K a b c d y u v;\n  have eq_form := sorry;\n  have lemma_result := MathAILab.lemma0 K (a * c * u) (a * c * v + a * d + b) 1 0 x y slope_ne sorry sorry;\n  have one_ne_zero := MathAILab.candidate._proof_1_3 K;\n  lemma_r
```


### Loop 5 Injectivity of triple composition of affine maps under nonzero scaling factors

1. **Claim and assumptions:** frozen `9e4ababf4941398a`; no statement revision during this attempt.
2. **Earlier review:** The claim precisely formalizes the injectivity of a triple composition of affine maps over an arbitrary field. Since each individual affine map is of the form x ↦ a*x + b, with a nonzero for injectivity, the product of the three scaling factors (a * c * u) being nonzero ensures the composed map is injective. The universal quantification over fields aligns with the natural-language claim and the assumptions align with injectivity criteria. The insight that injectivity is preserved through composition with nonzero scaling factors is standard but important, and the claim embodies it exactly.
3. **CA proof attempt:**

Let S = (a * c) and T = ((a * c) * v) + (a * d) + b. The original equation is ((S * u) * x + T) = ((S * u) * y + T). Subtracting T from both sides (using field properties), we have (S * u) * x = (S * u) * y. Because a, c, u ≠ 0, it follows S * u ≠ 0, so by field cancellation, x = y. This is instance of the injectivity of an affine map x ↦ kx + m with nonzero k, as captured by MathAILab.lemma0: substitute a := S, b := (a * d) + b, c := u, d := (a * c) * v, and match x, y. We prove the associated hypotheses from the frozen ones by grind and hypothesis.

4. **Author certificate check:** `failed`. The submitted proof did not close the frozen statement.

**Repair decision:** local_repair

**CA's proposed correction (unverified):** {'diagnostic': 'Application type mismatch: The input_eq provided was not in the precise form expected by lemma0 due to order of distributivity steps; previous substitutions matched the original triple affine as a single slope times x, but lemma0 expects the structure (((a * c) * x) + ((a * d) + b)).', 'cause': "The misalignment stems from not matching the structure of MathAILab.lemma0 exactly; the offsets and coefficients must be distributed as per lemma0's hypotheses, not just the overall sum. The original substitutions used excess multiplication rather than correctly matching the coefficient of x and offset expressions.", 'change': 'Rewrite the argument as composition of two affine maps: treat x ↦ u x + v, then x ↦ c x + d, then x ↦ a x + b, and align the final structure with lemma0 by grouping appropriately. Use a := a * c, b := (a * d) + b, c := u, d := (a * c) * v, matching the expected lemma structure.', 'expected_check': 'Lean should verify that S_ne : a * c ≠ 0 follows from a ≠ 0 and c ≠ 0, h3 : u ≠ 0 and eq_rewritten gives the matching hypothesis for lemma0, matching the required variables and supporting hypothesis proofs. The application should be accepted in context and the goal discharged.'}

**Observed repair assessment:** {'plan_changed': True, 'diagnostic_changed': True, 'repair_intent_complete': True, 'author_verified': False, 'note': 'Plan or diagnostic changes are search activity, not proof of mathematical progress.'}

**Previous application obligations:** {'result_name': 'result', 'after_step': 3, 'obligations': [{'expected_type': '((a * c) * u) ≠ 0', 'relation': {'left': 'a * c * u', 'relation': 'ne', 'right': '0'}, 'supplied_proof': 'S_ne', 'probe': {'status': 'verified', 'source_sha256': '3a289d5e9e839b56b55f7f45db61ea9255745630a1b3570e231c09bca862ce7b', 'scope': 'Consequence of frozen assumptions via grind; does not validate the supplied local proof reference.', 'interpretation': 'Verified consequence'}}, {'expected_type': '1 ≠ 0', 'relation': {'left': '1', 'relation': 'ne', 'right': '0'}, 'supplied_proof': 'by grind', 'probe': {'status': 'verified', 'source_sha256': 'c15401a569af98ed123635427d1cf167f0d97a1f7b53fac929615d0e823428b0', 'scope': 'Consequence of frozen assumptions via grind; does not validate the supplied local proof reference.', 'interpretation': 'Verified consequence'}}, {'expected_type': '(((((a * c) * u) * 1) * x) + ((((a * c) * u) * 0) + ((((a * c) * v) + (a * d)) + b))) = (((((a * c) * u) * 1) * y) + ((((a * c) * u) * 0) + ((((a * c) * v) + (a * d)) + b)))', 'relation': {'left': 'a * c * u * 1 * x + (a * c * u * 0 + (a * c * v + a * d + b))', 'relation': 'eq', 'right': 'a * c * u * 1 * y + (a * c * u * 0 + (a * c * v + a * d + b))'}, 'supplied_proof': 'T_eq', 'probe': {'status': 'verified', 'source_sha256': 'baf2157f2f457112b7e0e61c4790cafc7939356f4fd89226b11215d105387b5b', 'scope': 'Consequence of frozen assumptions via grind; does not validate the supplied local proof reference.', 'interpretation': 'Verified consequence'}}], 'conclusion': ['x = y'], 'status': 'instantiated_types_only_not_verified'}

**Previous application obligations:** {'result_name': 'result', 'after_step': 3, 'obligations': [{'expected_type': '((a * c) * u) ≠ 0', 'relation': {'left': 'a * c * u', 'relation': 'ne', 'right': '0'}, 'supplied_proof': 'S_ne', 'probe': {'status': 'verified', 'source_sha256': '3a289d5e9e839b56b55f7f45db61ea9255745630a1b3570e231c09bca862ce7b', 'scope': 'Consequence of frozen assumptions via grind; does not validate the supplied local proof reference.', 'interpretation': 'Verified consequence'}}, {'expected_type': '1 ≠ 0', 'relation': {'left': '1', 'relation': 'ne', 'right': '0'}, 'supplied_proof': 'grind', 'probe': {'status': 'verified', 'source_sha256': 'c15401a569af98ed123635427d1cf167f0d97a1f7b53fac929615d0e823428b0', 'scope': 'Consequence of frozen assumptions via grind; does not validate the supplied local proof reference.', 'interpretation': 'Verified consequence'}}, {'expected_type': '(((((a * c) * u) * 1) * x) + ((((a * c) * u) * 0) + ((((a * c) * v) + (a * d)) + b))) = (((((a * c) * u) * 1) * y) + ((((a * c) * u) * 0) + ((((a * c) * v) + (a * d)) + b)))', 'relation': {'left': 'a * c * u * 1 * x + (a * c * u * 0 + (a * c * v + a * d + b))', 'relation': 'eq', 'right': 'a * c * u * 1 * y + (a * c * u * 0 + (a * c * v + a * d + b))'}, 'supplied_proof': 'input_eq', 'probe': {'status': 'verified', 'source_sha256': 'baf2157f2f457112b7e0e61c4790cafc7939356f4fd89226b11215d105387b5b', 'scope': 'Consequence of frozen assumptions via grind; does not validate the supplied local proof reference.', 'interpretation': 'Verified consequence'}}], 'conclusion': ['x = y'], 'status': 'instantiated_types_only_not_verified'}

5. **Formalizer:** The goal and all hypotheses exactly match the injectivity of a triple affine map over a field, with the input/output equality already expanded. Field algebraic reasoning (grind) is sufficient to cancel the common terms and deduce x = y directly from the nonzero scaling hypotheses and given equality. No further structuring or lemma application is needed since the algebra is trivial for the core tactic engine.

6. **Final certificate:**

```lean
intro K inst a b c d x y u v h1 h2 h3 h4
have x_eq_y := MathAILab.lemma0 K (a) (b) (c) (d) (x) (y) h1 h2 (by grind)
grind
```

7. **Independent check:** `verified`; axiom audit ['propext', 'Classical.choice', 'Quot.sound']; compiled lemma reference `False`.

8. **Outcome:** Verified result retained.

Check trace: full_plan: verified.

## Run interventions and next steps

- Three failure contexts for the same frozen three-map theorem, paired feedback conditions. Same model, typed schemas, frozen target, supporting lemma, max five loops and ten requests per arm. Alternating order. No target proof supplied. Not a cross-problem success-rate estimate.
- Condition: repair_controller; source failure loop 30. Iteration 0 is supplied historical context, not a new proof attempt.
- The root theorem was imported from the earlier run and is freshly checked when used. Only verification of c011 in the new records counts as an experiment success.

## Usage and interpretation

Recorded input tokens: 62,448. Output tokens: 6,984. Missing usage records: 0.

A verified result means Lean checked the frozen formal statement and allowed axioms. It does not certify novelty, usefulness, or all accompanying prose. A compiled lemma reference demonstrates formal reuse, not that the lemma was mathematically indispensable or caused better performance.

The elementary topic and restricted statement language make this an initial workflow demonstration with live models. Open-ended theorem generation, arbitrary Lean declarations, mathematical-library retrieval, and hidden-q research remain outside this experiment.

## Audit files

- [Session state and candidate provenance](discovery-state.json)
- [Run summary](summary.json)
- [Original requests and responses](events.jsonl)
- [All proof iterations](iterations.jsonl)
