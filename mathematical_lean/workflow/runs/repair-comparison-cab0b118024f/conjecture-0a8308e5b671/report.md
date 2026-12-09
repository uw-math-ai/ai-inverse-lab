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
| 3 | c011 | failed | failed | yes | False | 2 |
| 4 | c011 | failed | failed | yes | False | 2 |
| 5 | c011 | failed | failed | yes | False | 2 |

## Representative iterations

Selected deterministically: the first and last attempt for each conjecture, the first failure, and the first formalizer attempt using structured lemma applications, with up to eight detailed examples. The complete ledger above and JSON records preserve every completed attempt; interrupted loops are marked separately.

### Loop 1 Injectivity of triple composition of affine maps under nonzero scaling factors

1. **Claim and assumptions:** frozen `9e4ababf4941398a`; no statement revision during this attempt.
2. **Earlier review:** The claim precisely formalizes the injectivity of a triple composition of affine maps over an arbitrary field. Since each individual affine map is of the form x ↦ a*x + b, with a nonzero for injectivity, the product of the three scaling factors (a * c * u) being nonzero ensures the composed map is injective. The universal quantification over fields aligns with the natural-language claim and the assumptions align with injectivity criteria. The insight that injectivity is preserved through composition with nonzero scaling factors is standard but important, and the claim embodies it exactly.
3. **CA proof attempt:**

We introduce all variables and the field instance. The key observation is that the composed affine map is still affine, with scaling factor a * c * u, which is nonzero since a, c, u are all nonzero. Thus, injectivity is given by the supporting lemma. We first show (a * c * u) ≠ 0 using the field property. Then, we rewrite the given equation into the standard affine form required by lemma0 by collecting like terms and rearranging:

((a * c * u) * x) + ((a * c * v) + (a * d) + b) = ((a * c * u) * y) + ((a * c * v) + (a * d) + b)

Now all inputs match lemma0: slope a * c * u, offset (a * c * v) + (a * d) + b, and the required nonzero hypotheses. So we apply lemma0 with these substitutions to deduce x = y.

4. **Author certificate check:** `failed`. The submitted proof did not close the frozen statement.

**Repair decision:** local_repair

**CA's proposed correction (unverified):** {'diagnostic': 'The previous attempt used invalid variables and unclear lemma matching, causing parsing and proof failures.', 'cause': "The lemma0 application did not correctly match the structure required, and used unsupported variables. The equation was not properly put in standard affine form for lemma0's use.", 'change': 'Rewrite the target equation in the form required by lemma0 (using a * c * u and the appropriate offset), and supply the supporting hypotheses and proper substitutions in the applications block, referencing the correct hypotheses.', 'expected_check': 'Lean should accept the introducted variables and proofs, check that (a * c * u) ≠ 0, match the equation form for lemma0, confirm all hypotheses are provided, and that the result deduces x = y as claimed.'}

**Observed repair assessment:** {'plan_changed': True, 'diagnostic_changed': True, 'repair_intent_complete': True, 'author_verified': False, 'note': 'Plan or diagnostic changes are search activity, not proof of mathematical progress.'}

5. **Formalizer:** Introduce all variables and assumptions. Compute the composed slope's nonzeroness by grind using field properties. Recognize the supplied equality fits the affine format needed for the supporting lemma. Apply the lemma for injectivity of the affine map to conclude x = y. The correct references are maintained for all steps and application obligations.

6. **Final certificate:**

```lean
intro K inst a b c d x y u v h1 h2 h3 h4
have h_mul_nonzero : (a * c * u) ≠ 0 := by grind
have lemma0_result := MathAILab.lemma0 K (((a * c) * u)) (((((a * c) * v) + (a * d)) + b)) (1) (0) (x) (y) h_mul_nonzero (by grind) h_affine_eq
have h_affine_eq : ((a * c * u) * x + ((a * c * v) + (a * d) + b) = (a * c * u) * y + ((a * c * v) + (a * d) + b)) := by exact h4
exact lemma0_result
```

7. **Independent check:** `failed`; axiom audit not passed; compiled lemma reference `False`.

8. **Outcome:** Unresolved; diagnostics retained for the next bounded repair.

Check trace: full_plan: failed; bounded_search: rejected; bounded_search: failed.

Checker diagnostic excerpt:

```text
{"caption":"","data":"Unknown identifier `h_affine_eq`","endPos":{"column":145,"line":15},"fileName":"Candidate.lean","isSilent":false,"keepFullRange":false,"kind":"lean.unknownIdentifier._namedError","pos":{"column":134,"line":15},"severity":"error"}
{"caption":"","data":"'MathAILab.candidate' depends on axioms: [propext, sorryAx, Classical.choice, Quot.sound]","endPos":{"column":6,"line":18},"fileName":"Candidate.lean","isSilent":false,"keepFullRange":false,"kind":"[anonymous]","pos":{"column":0,"line":18},"severity":"information"}
{"caption":"","data":"theorem MathAILab.candidate : MathAILab.ConjectureGoal :=\nfun K [Lean.Grind.Field K] a b c d x y u v h1 h2 h3 h4 =>\n  have h_mul_nonzero := MathAILab.candidate._proof_1_1 K a c u h1 h2 h3;\n  have lemma0_result :=\n    MathAILab.lemma0 K (a * c * u) (a * c * v + a * d + b) 1 0 x y h_mul_nonzero (MathAILab.candidate._proof_1_2 K)\n      sorry;\n  have h_affine_eq := h4;\n  lemma0_result","endPos":{"column":6,"line":19},"fileName":"Candidate.lean","isSilent":false,"keepFullRange":false,"kind":"[anonymous]","pos":{"column":0,"line":19},"severity":"information"}

```


### Loop 5 Injectivity of triple composition of affine maps under nonzero scaling factors

1. **Claim and assumptions:** frozen `9e4ababf4941398a`; no statement revision during this attempt.
2. **Earlier review:** The claim precisely formalizes the injectivity of a triple composition of affine maps over an arbitrary field. Since each individual affine map is of the form x ↦ a*x + b, with a nonzero for injectivity, the product of the three scaling factors (a * c * u) being nonzero ensures the composed map is injective. The universal quantification over fields aligns with the natural-language claim and the assumptions align with injectivity criteria. The insight that injectivity is preserved through composition with nonzero scaling factors is standard but important, and the claim embodies it exactly.
3. **CA proof attempt:**

We wish to prove that under the assumptions a ≠ 0, c ≠ 0, u ≠ 0, the equation ((a * c * u) * x + ((a * c * v) + (a * d) + b)) = ((a * c * u) * y + ((a * c * v) + (a * d) + b)) implies x = y. The core strategy is to match this to the form handled by lemma0: (α * β) * x + (α * δ + γ) = (α * β) * y + (α * δ + γ), and deduce injectivity. In order to do so, notice that our triple-composed affine map may be expressed as a single affine map with slope s = a * c * u (with s ≠ 0 by the assumptions), and offset t = a * c * v + a * d + b. For lemma0 we require two nonzero scalars; we take a' = a * c, c' = u, d' = v, b' = a * d + b. In that form, the lemma hypothesis equation is ((a * c) * u) * x + ((a * c) * v + a * d + b) = ((a * c) * u) * y + ((a * c) * v + a * d + b), which matches our actual equality by associativity of multiplication and addition. Each of a * c ≠ 0 (from a ≠ 0, c ≠ 0) and u ≠ 0 holds, and the equality hypothesis is exactly as required. Thus, calling lemma0 with this substitution yields x = y as claimed.

4. **Author certificate check:** `failed`. The submitted proof did not close the frozen statement.

**Repair decision:** local_repair

**CA's proposed correction (unverified):** {'diagnostic': "Previous substitutions failed for lemma0 because the equation did not match the lemma's hypothesis pattern due to reordered or missing multiplications and additions, and the proof referenced unknown identifiers.", 'cause': "Earlier substitutions inserted extra '1' and '0' for c and d. The correct matching to lemma0 is (a' = a*c, b' = a*d+b, c' = u, d' = v, x, y), so the equation must be precisely ((a*c)*u)*x + ((a*c)*v + a*d + b) = ((a*c)*u)*y + ((a*c)*v + a*d + b), which matches after expansion with associativity.", 'change': "Restate the equality in the lemma0 pattern and introduce h_ac_ne_zero as (a*c) ≠ 0, then call lemma0 with the correct scalar substitution. Use grind to prove the equation and nonzeroness. Do not introduce extra '1' or '0' terms.", 'expected_check': 'The checker should confirm that all three hypotheses for lemma0 are discharged with the referenced facts, and that the lemma application yields x = y.'}

**Observed repair assessment:** {'plan_changed': True, 'diagnostic_changed': True, 'repair_intent_complete': True, 'author_verified': False, 'note': 'Plan or diagnostic changes are search activity, not proof of mathematical progress.'}

**Previous application obligations:** {'result_name': 'lemma0_result', 'after_step': 3, 'obligations': [{'expected_type': '((a * c) * u) ≠ 0', 'relation': {'left': 'a * c * u', 'relation': 'ne', 'right': '0'}, 'supplied_proof': 'h_s_ne_zero', 'probe': {'status': 'verified', 'source_sha256': '3a289d5e9e839b56b55f7f45db61ea9255745630a1b3570e231c09bca862ce7b', 'scope': 'Consequence of frozen assumptions via grind; does not validate the supplied local proof reference.', 'interpretation': 'Verified consequence'}}, {'expected_type': '1 ≠ 0', 'relation': {'left': '1', 'relation': 'ne', 'right': '0'}, 'supplied_proof': 'h_one_ne_zero', 'probe': {'status': 'verified', 'source_sha256': 'c15401a569af98ed123635427d1cf167f0d97a1f7b53fac929615d0e823428b0', 'scope': 'Consequence of frozen assumptions via grind; does not validate the supplied local proof reference.', 'interpretation': 'Verified consequence'}}, {'expected_type': '(((((a * c) * u) * 1) * x) + ((((a * c) * u) * 0) + ((((a * c) * v) + (a * d)) + b))) = (((((a * c) * u) * 1) * y) + ((((a * c) * u) * 0) + ((((a * c) * v) + (a * d)) + b)))', 'relation': {'left': 'a * c * u * 1 * x + (a * c * u * 0 + (a * c * v + a * d + b))', 'relation': 'eq', 'right': 'a * c * u * 1 * y + (a * c * u * 0 + (a * c * v + a * d + b))'}, 'supplied_proof': 'h_expanded_eq', 'probe': {'status': 'verified', 'source_sha256': 'baf2157f2f457112b7e0e61c4790cafc7939356f4fd89226b11215d105387b5b', 'scope': 'Consequence of frozen assumptions via grind; does not validate the supplied local proof reference.', 'interpretation': 'Verified consequence'}}], 'conclusion': ['x = y'], 'status': 'instantiated_types_only_not_verified'}

**Previous application obligations:** {'result_name': 'lemma0_result', 'after_step': 3, 'obligations': [{'expected_type': '((a * c) * u) ≠ 0', 'relation': {'left': 'a * c * u', 'relation': 'ne', 'right': '0'}, 'supplied_proof': 'h_s_ne_zero', 'probe': {'status': 'verified', 'source_sha256': '3a289d5e9e839b56b55f7f45db61ea9255745630a1b3570e231c09bca862ce7b', 'scope': 'Consequence of frozen assumptions via grind; does not validate the supplied local proof reference.', 'interpretation': 'Verified consequence'}}, {'expected_type': '1 ≠ 0', 'relation': {'left': '1', 'relation': 'ne', 'right': '0'}, 'supplied_proof': 'h_oneK_ne_zero', 'probe': {'status': 'verified', 'source_sha256': 'c15401a569af98ed123635427d1cf167f0d97a1f7b53fac929615d0e823428b0', 'scope': 'Consequence of frozen assumptions via grind; does not validate the supplied local proof reference.', 'interpretation': 'Verified consequence'}}, {'expected_type': '(((((a * c) * u) * 1) * x) + ((((a * c) * u) * 0) + ((((a * c) * v) + (a * d)) + b))) = (((((a * c) * u) * 1) * y) + ((((a * c) * u) * 0) + ((((a * c) * v) + (a * d)) + b)))', 'relation': {'left': 'a * c * u * 1 * x + (a * c * u * 0 + (a * c * v + a * d + b))', 'relation': 'eq', 'right': 'a * c * u * 1 * y + (a * c * u * 0 + (a * c * v + a * d + b))'}, 'supplied_proof': 'h_structured_eq', 'probe': {'status': 'verified', 'source_sha256': 'baf2157f2f457112b7e0e61c4790cafc7939356f4fd89226b11215d105387b5b', 'scope': 'Consequence of frozen assumptions via grind; does not validate the supplied local proof reference.', 'interpretation': 'Verified consequence'}}], 'conclusion': ['x = y'], 'status': 'instantiated_types_only_not_verified'}

5. **Formalizer:** After introducing all variables and frozen hypotheses, we use grind to restructure the central equality into exactly the form expected by lemma0. We also prove (a * c) ≠ 0 by grind from a ≠ 0 and c ≠ 0. These, and the assumption u ≠ 0, satisfy the requirements of lemma0, which after substitution outputs x = y as required.

6. **Final certificate:**

```lean
intro K inst a b c d x y u v h1 h2 h3 h4
have h4_shaped : ((((a * c) * u) * x) + (((a * c) * v) + ((a * d) + b))) = ((((a * c) * u) * y) + (((a * c) * v) + ((a * d) + b))) := by grind
have lemma0_result := MathAILab.lemma0 K ((a * c)) (((a * d) + b)) (u) (v) (x) (y) h_ac_ne_zero h3 h4_shaped
have h_ac_ne_zero : (a * c) ≠ 0 := by grind
exact lemma0_result
```

7. **Independent check:** `failed`; axiom audit not passed; compiled lemma reference `False`.

8. **Outcome:** Unresolved; diagnostics retained for the next bounded repair.

Check trace: full_plan: failed; bounded_search: rejected; bounded_search: failed.

Checker diagnostic excerpt:

```text
{"caption":"","data":"Unknown identifier `h_ac_ne_zero`","endPos":{"column":97,"line":15},"fileName":"Candidate.lean","isSilent":false,"keepFullRange":false,"kind":"lean.unknownIdentifier._namedError","pos":{"column":85,"line":15},"severity":"error"}
{"caption":"","data":"'MathAILab.candidate' depends on axioms: [propext, sorryAx, Classical.choice, Quot.sound]","endPos":{"column":6,"line":18},"fileName":"Candidate.lean","isSilent":false,"keepFullRange":false,"kind":"[anonymous]","pos":{"column":0,"line":18},"severity":"information"}
{"caption":"","data":"theorem MathAILab.candidate : MathAILab.ConjectureGoal :=\nfun K [Lean.Grind.Field K] a b c d x y u v h1 h2 h3 h4 =>\n  have h4_shaped := MathAILab.candidate._proof_1_1 K a b c d x y u v h4;\n  have lemma0_result := MathAILab.lemma0 K (a * c) (a * d + b) u v x y sorry h3 h4_shaped;\n  have h_ac_ne_zero := MathAILab.candidate._proof_1_2 K a c h1 h2;\n  lemma0_result","endPos":{"column":6,"line":19},"fileName":"Candidate.lean","isSilent":false,"keepFullRange":false,"kind":"[anonymous]","pos":{"column":0,"line":19},"severity":"information"}

```

## Run interventions and next steps

- Three failure contexts for the same frozen three-map theorem, paired feedback conditions. Same model, typed schemas, frozen target, supporting lemma, max five loops and ten requests per arm. Alternating order. No target proof supplied. Not a cross-problem success-rate estimate.
- Condition: repair_controller; source failure loop 2. Iteration 0 is supplied historical context, not a new proof attempt.
- The root theorem was imported from the earlier run and is freshly checked when used. Only verification of c011 in the new records counts as an experiment success.

## Usage and interpretation

Recorded input tokens: 65,398. Output tokens: 6,140. Missing usage records: 0.

A verified result means Lean checked the frozen formal statement and allowed axioms. It does not certify novelty, usefulness, or all accompanying prose. A compiled lemma reference demonstrates formal reuse, not that the lemma was mathematically indispensable or caused better performance.

The elementary topic and restricted statement language make this an initial workflow demonstration with live models. Open-ended theorem generation, arbitrary Lean declarations, mathematical-library retrieval, and hidden-q research remain outside this experiment.

## Audit files

- [Session state and candidate provenance](discovery-state.json)
- [Run summary](summary.json)
- [Original requests and responses](events.jsonl)
- [All proof iterations](iterations.jsonl)
