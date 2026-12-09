# Conjecture generation and proof experiment

## Outcome

Research brief: Incremental repair of the previously generated three-map theorem, with checked reuse.

Status: **completed**. Stop reason: `checked_reuse_demonstrated`.

**1 CA-authored drafts, 1 separate encoding versions; 2 verified statements; 1 checked reuse results.**
Imported checked results: 1. Newly verified results in this run: 1.
Proof loops started: **4 / 5**. Model requests: **7 / 10**.

The loop cap is a maximum, not a requirement to spend all 30 attempts. Draft generation and statement review are setup calls under the same global model-call cap. Every proof retry and transfer attempt consumes a proof loop. A completed orchestration step does not imply a proof succeeded.

Author and statement reviewer model: `gpt-4.1`. Formalizer: `gpt-4.1`.

This is a narrow algebra research-workflow experiment. CA chooses the mathematical claims. A statement formalizer can translate an unchanged CA claim into a new encoding version; the server renders validated polynomial relations into universally quantified field statements. No claim of mathematical novelty or hidden-potential recovery is made.

## Main findings

- Claim generation produced 1 drafts; 0 could not be expressed in the supported statement language.
- Exact rational screening rejected 0 encodings. Screening and prose-to-formula alignment must be checked before proof search.
- Lean verified 2 frozen statements. A successful formalizer or bounded tactic completion is recorded separately from the author's initial certificate.
- A follow-up proof contains a checked reference to an earlier generated theorem. This demonstrates formal reuse within this narrow experiment.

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
| c011 | Injectivity of triple composition of affine maps under nonzero scaling factors | verified | no_counterexample_found | 9e4ababf4941398a |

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
| 1 | c011 | rejected | rejected | yes | False | 2 |
| 2 | c011 | rejected | rejected | yes | False | 2 |
| 3 | c011 | failed | failed | yes | False | 2 |
| 4 | c011 | verified | verified | no | True | 1 |

## Representative iterations

Selected deterministically: the first and last attempt for each conjecture, the first failure, and the first formalizer attempt using structured lemma applications, with up to eight detailed examples. The complete ledger above and JSON records preserve every completed attempt; interrupted loops are marked separately.

### Loop 1 Injectivity of triple composition of affine maps under nonzero scaling factors

1. **Claim and assumptions:** frozen `9e4ababf4941398a`; no statement revision during this attempt.
2. **Earlier review:** The claim precisely formalizes the injectivity of a triple composition of affine maps over an arbitrary field. Since each individual affine map is of the form x ↦ a*x + b, with a nonzero for injectivity, the product of the three scaling factors (a * c * u) being nonzero ensures the composed map is injective. The universal quantification over fields aligns with the natural-language claim and the assumptions align with injectivity criteria. The insight that injectivity is preserved through composition with nonzero scaling factors is standard but important, and the claim embodies it exactly.
3. **CA proof attempt:**

We start by introducing all variables and hypotheses using the intro tactic, following the provided scaffold. The main equality hypothesis is already in the shape matching that required by lemma0 under appropriate substitutions, provided we view the triple product a * c * u as the new leading coefficient and a * c * v + a * d + b as the offset. Since a, c, and u are each nonzero (by hypotheses h1, h2, h3), their product is nonzero. Thus, the composition reduces to a single affine map with nonzero slope, so we can apply lemma0 as instructed. The only care is that lemma0 expects input of the form ((A * x) + (A * d + b)), so we confirm our expressions match this structure and substitute accordingly. The application is performed after all top-level have/intro facts are available. The final step is to conclude x = y by exact-ing the lemma result.

4. **Author certificate check:** `rejected`. Hypothesis proofs must be local names, grind, or assumption.

**Repair decision:** local_repair

**CA's proposed correction (unverified):** {'diagnostic': "Unsupported Lean identifiers: h4; have syntax error due to missing ':=' for have as used in Lean 4. Also, original direct application of lemma0 used the wrong substitution for slope and offset.", 'cause': 'Did not correctly expand the composite affine map parameters in terms of the variables and did not format have correctly for Lean 4. The hypotheses need to be provided in the exact shape required for lemma0, with proof that the triple product is nonzero and the composed expressions match.', 'change': 'Properly expand the composite affine map, collect and prove all required assumptions with precise types using have ... := by ..., and supply the lemma application only after all facts are available. Proofs inside have use grind where allowed.', 'expected_check': 'Lean should reconstruct each fact, verify all substitutions to lemma0, and confirm the proof is complete with only approved tactics and identifiers.'}

**Observed repair assessment:** {'plan_changed': True, 'diagnostic_changed': True, 'repair_intent_complete': True, 'author_verified': False, 'note': 'Plan or diagnostic changes are search activity, not proof of mathematical progress.'}

5. **Formalizer:** We introduce all variables and assumptions. We prove (a * c) ≠ 0 from h1, h2; then (a * c * u) ≠ 0 using h3 and previous fact. The main equality is algebraically expanded to match the affine form required by lemma0. All hypotheses for lemma0 are now ready in terms of local names, not raw expressions. At this point, the lemma can be invoked to deduce x = y. The result follows from the injectivity of an affine map with a nonzero coefficient over a field.

6. **Final certificate:**

```lean
No rendered certificate
```

7. **Independent check:** `rejected`; axiom audit not passed; compiled lemma reference `False`.

8. **Outcome:** Unresolved; diagnostics retained for the next bounded repair.

Check trace: incremental_obligations: obligation_pending.

**Incremental assembly (software assistance):**

- Hypothesis 1: `((a * c) * u) ≠ 0` — verified.
- Hypothesis 2: `0 ≠ 0` — unresolved.

Keep the checked facts. Prove this obligation or revise the substitution; a failed grind attempt is not a refutation.

Checker diagnostic excerpt:

```text
Hypothesis proofs must be local names, grind, or assumption.
```


### Loop 4 Injectivity of triple composition of affine maps under nonzero scaling factors

1. **Claim and assumptions:** frozen `9e4ababf4941398a`; no statement revision during this attempt.
2. **Earlier review:** The claim precisely formalizes the injectivity of a triple composition of affine maps over an arbitrary field. Since each individual affine map is of the form x ↦ a*x + b, with a nonzero for injectivity, the product of the three scaling factors (a * c * u) being nonzero ensures the composed map is injective. The universal quantification over fields aligns with the natural-language claim and the assumptions align with injectivity criteria. The insight that injectivity is preserved through composition with nonzero scaling factors is standard but important, and the claim embodies it exactly.
3. **CA proof attempt:**

We treat the triple composition as a single affine map x ↦ m * x + k with m = a * c * u, k = (a * c) * v + a * d + b, and confirm m ≠ 0 since a, c, u are nonzero. The property to be applied is that if m ≠ 0 and two such affine expressions with variable x and y are equal, then x = y. The supporting lemma0, which expresses this for a generic affine map (with slope and offset), fits exactly if we let a₀ = a * c, b₀ = b, c₀ = u, d₀ = v, x, y as in the goal. Therefore, substitute a₀ = a * c, b₀ = b, c₀ = u, d₀ = v, x₀ = x, y₀ = y and justify the hypotheses using the context and field properties. The final equality assumption matches precisely what's needed for lemma0 so by direct application we obtain x = y.

4. **Author certificate check:** `verified`. 

**Repair decision:** local_repair

**CA's proposed correction (unverified):** {'diagnostic': 'structure of lemma0 application mismatched the algebraic form', 'cause': 'previous attempts incorrectly expanded and rearranged the expression or substituted the constants for offsets and slopes in the supporting affine lemma; confusion over which variables are slope and shift led to misaligned hypotheses, failing closure.', 'change': 'match the affine structure a * c * (u * x + v) + a * d + b = a * c * (u * y + v) + a * d + b, setting a₀ = a * c, b₀ = b, c₀ = u, d₀ = v, x₀ = x, y₀ = y and apply lemma0 directly with these substitutions; discharge the two nonzero hypotheses and equality by grind and assumption as appropriate.', 'expected_check': 'All hypotheses for lemma0 (a₀ ≠ 0, c₀ ≠ 0, the stated equality) are available after the intro step; Lean should accept grind for a₀ ≠ 0 and c₀ ≠ 0 by field properties, and assumption for the equality, yielding x = y by exact h_lemma0.'}

**Observed repair assessment:** {'plan_changed': True, 'diagnostic_changed': True, 'repair_intent_complete': True, 'author_verified': True, 'note': 'Plan or diagnostic changes are search activity, not proof of mathematical progress.'}

**Previous application obligations:** {'result_name': 'h_lemma0', 'after_step': 1, 'obligations': [{'expected_type': '((a * c) * u) ≠ 0', 'relation': {'left': 'a * c * u', 'relation': 'ne', 'right': '0'}, 'supplied_proof': 'grind'}, {'expected_type': '0 ≠ 0', 'relation': {'left': '0', 'relation': 'ne', 'right': '0'}, 'supplied_proof': 'grind'}, {'expected_type': '(((((a * c) * u) * 0) * x) + ((((a * c) * u) * 0) + (((((a * c) * u) * v) + ((a * c) * d)) + (a * b)))) = (((((a * c) * u) * 0) * y) + ((((a * c) * u) * 0) + (((((a * c) * u) * v) + ((a * c) * d)) + (a * b))))', 'relation': {'left': 'a * c * u * 0 * x + (a * c * u * 0 + (a * c * u * v + a * c * d + a * b))', 'relation': 'eq', 'right': 'a * c * u * 0 * y + (a * c * u * 0 + (a * c * u * v + a * c * d + a * b))'}, 'supplied_proof': 'assumption'}], 'conclusion': ['x = y'], 'status': 'instantiated_types_only_not_verified'}

**Previous application obligations:** {'result_name': 'h_lemma0', 'after_step': 2, 'obligations': [{'expected_type': '((a * c) * u) ≠ 0', 'relation': {'left': 'a * c * u', 'relation': 'ne', 'right': '0'}, 'supplied_proof': 'grind'}, {'expected_type': '1 ≠ 0', 'relation': {'left': '1', 'relation': 'ne', 'right': '0'}, 'supplied_proof': 'grind'}, {'expected_type': '(((((a * c) * u) * 1) * x) + ((((a * c) * u) * 0) + (((((a * c) * u) * v) + ((a * c) * d)) + (a * b)))) = (((((a * c) * u) * 1) * y) + ((((a * c) * u) * 0) + (((((a * c) * u) * v) + ((a * c) * d)) + (a * b))))', 'relation': {'left': 'a * c * u * 1 * x + (a * c * u * 0 + (a * c * u * v + a * c * d + a * b))', 'relation': 'eq', 'right': 'a * c * u * 1 * y + (a * c * u * 0 + (a * c * u * v + a * c * d + a * b))'}, 'supplied_proof': 'assumption'}], 'conclusion': ['x = y'], 'status': 'instantiated_types_only_not_verified'}

5. **Formalizer:** Not called; the author attempt was retained.

6. **Final certificate:**

```lean
intro K inst a b c d x y u v h1 h2 h3 h4
have hbridge1 : (a * c) ≠ 0 := by grind
have hbridge2 : u ≠ 0 := by grind
have hbridge3 : ((((a * c) * u) * x) + (((a * c) * v) + b)) = ((((a * c) * u) * y) + (((a * c) * v) + b)) := by grind
have happlication := MathAILab.lemma0 K ((a * c)) (b) (u) (v) (x) (y) hbridge1 hbridge2 hbridge3
exact happlication
```

7. **Independent check:** `verified`; axiom audit ['propext', 'Classical.choice', 'Quot.sound']; compiled lemma reference `True`.

8. **Outcome:** Verified result retained.

Check trace: full_plan: failed; bounded_search: failed; incremental_obligations: assembled_verified.

**Incremental assembly (software assistance):**

- Hypothesis 1: `(a * c) ≠ 0` — verified.
- Hypothesis 2: `u ≠ 0` — verified.
- Hypothesis 3: `((((a * c) * u) * x) + (((a * c) * v) + b)) = ((((a * c) * u) * y) + (((a * c) * v) + b))` — verified.

The assembled certificate was checked against the original frozen target.

## Run interventions and next steps

- Single live incremental-repair pilot with full GPT-4.1, capped at five loops and ten model calls. Not a controlled success-rate comparison.
- The parent c007 theorem and frozen c011 target were imported from the original CA-generated run. The imported parent is not a new discovery in this pilot. Iteration 0 supplies original failure context; no target proof was supplied.
- Each CA/formalizer call can check one new obligation, retain checked consequences of the frozen assumptions, and assemble a proof using those facts. Assembly is software assistance and is labelled separately from unaided model reasoning.
- Outcome: c011 reached checked reuse on loop 4 after seven model requests. The original full model plan in that loop failed; incremental checked-obligation assembly produced the accepted certificate. This is software-assisted success.
- The final assembly checked (a*c) != 0, u != 0, and the instantiated equality, then applied the original parent theorem and closed the goal with exact happlication. Original requests, intermediate failures, checked facts and final certificate are retained.
- Verification-receipt integrity was corrected in this implementation: successful receipts are no longer mutated by attaching diagnostic metadata. Historical results were not rewritten.
- Limits: this pilot repairs one elementary theorem with a previously checked parent. It does not establish novelty or general autonomous research performance. Only the first model-selected application is advanced per call.

## Usage and interpretation

Recorded input tokens: 46,162. Output tokens: 4,689. Missing usage records: 0.

A verified result means Lean checked the frozen formal statement and allowed axioms. It does not certify novelty, usefulness, or all accompanying prose. A compiled lemma reference demonstrates formal reuse, not that the lemma was mathematically indispensable or caused better performance.

The elementary topic and restricted statement language make this an initial workflow demonstration with live models. Open-ended theorem generation, arbitrary Lean declarations, mathematical-library retrieval, and hidden-q research remain outside this experiment.

## Audit files

- [Session state and candidate provenance](discovery-state.json)
- [Run summary](summary.json)
- [Original requests and responses](events.jsonl)
- [All proof iterations](iterations.jsonl)
