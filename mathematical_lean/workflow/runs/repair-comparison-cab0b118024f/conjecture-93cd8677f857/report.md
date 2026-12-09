# Conjecture generation and proof experiment

## Outcome

Research brief: Repair the historically unresolved generated theorem with checked reuse.

Status: **completed**. Stop reason: `checked_reuse_demonstrated`.

**1 CA-authored drafts, 1 separate encoding versions; 2 verified statements; 1 checked reuse results.**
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
| 2 | c011 | failed | failed | yes | False | 2 |
| 3 | c011 | failed | failed | yes | False | 2 |
| 4 | c011 | verified | verified | no | True | 1 |

## Representative iterations

Selected deterministically: the first and last attempt for each conjecture, the first failure, and the first formalizer attempt using structured lemma applications, with up to eight detailed examples. The complete ledger above and JSON records preserve every completed attempt; interrupted loops are marked separately.

### Loop 1 Injectivity of triple composition of affine maps under nonzero scaling factors

1. **Claim and assumptions:** frozen `9e4ababf4941398a`; no statement revision during this attempt.
2. **Earlier review:** The claim precisely formalizes the injectivity of a triple composition of affine maps over an arbitrary field. Since each individual affine map is of the form x ↦ a*x + b, with a nonzero for injectivity, the product of the three scaling factors (a * c * u) being nonzero ensures the composed map is injective. The universal quantification over fields aligns with the natural-language claim and the assumptions align with injectivity criteria. The insight that injectivity is preserved through composition with nonzero scaling factors is standard but important, and the claim embodies it exactly.
3. **CA proof attempt:**

We introduce all universal variables and hypotheses. To reduce the triple composition, set s := a * c * u and t := (a * c * v) + (a * d) + b. Then the statement becomes: s * x + t = s * y + t ⇒ x = y, provided s ≠ 0. We supply this structure to the supporting lemma at the first (single-)affine level. Thus, we substitute a := a * c * u, d := (a * c * v) + (a * d) + b, c := 1, b := 0, which fits the lemma's expected form. We show a * c * u ≠ 0 using the field, then apply the lemma as specified. The result is x = y.

4. **Author certificate check:** `rejected`. Hypothesis proofs must be local names, grind, or assumption.

**Repair decision:** raw_feedback

**CA's proposed correction (unverified):** {'diagnostic': "unexpected token 'have'; expected ':=' or '|' and 'unsolved goals' showing that the previous proof was not syntactically valid and left goals open.", 'cause': "The 'have' tactic in Lean 4 must specify either ':=' or ':= by ...', and the attempted lemma application had argument misalignment with the supporting lemma's variable order (b/d confusion). Also, the application did not map the composed triple-affine form to the single-affine form appropriately.", 'change': "Rewrite all hypotheses using 'have ... := by ...' syntax; properly match the structure of the triple affine map to the supporting lemma by letting a := a * c * u, d := (a * c * v) + (a * d) + b, c := 1, b := 0, as this brings the composed form to the lemma's expected input, and supply proof obligations in order.", 'expected_check': 'All supporting facts are introduced with valid syntax, hypothesis obligations for lemma0 are satisfied, and its result applies directly to the goal. The Lean goal x = y is closed via exact hxy and Lean accepts the certificate.'}

**Observed repair assessment:** {'plan_changed': True, 'diagnostic_changed': True, 'repair_intent_complete': True, 'author_verified': False, 'note': 'Plan or diagnostic changes are search activity, not proof of mathematical progress.'}

5. **Formalizer:** After introducing all variables and hypotheses, we derive that a * c ≠ 0 from a ≠ 0 and c ≠ 0, and then that a * c * u ≠ 0 from the previous result and u ≠ 0, via field properties. The given equality is restated in h7. To conclude x = y, we subtract the right-hand offsets and divide by the nonzero scalar a * c * u using grind, which applies the relevant field injectivity reasoning.

6. **Final certificate:**

```lean
No rendered certificate
```

7. **Independent check:** `rejected`; axiom audit not passed; compiled lemma reference `False`.

8. **Outcome:** Unresolved; diagnostics retained for the next bounded repair.

Checker diagnostic excerpt:

```text
Hypothesis proofs must be local names, grind, or assumption.
```


### Loop 4 Injectivity of triple composition of affine maps under nonzero scaling factors

1. **Claim and assumptions:** frozen `9e4ababf4941398a`; no statement revision during this attempt.
2. **Earlier review:** The claim precisely formalizes the injectivity of a triple composition of affine maps over an arbitrary field. Since each individual affine map is of the form x ↦ a*x + b, with a nonzero for injectivity, the product of the three scaling factors (a * c * u) being nonzero ensures the composed map is injective. The universal quantification over fields aligns with the natural-language claim and the assumptions align with injectivity criteria. The insight that injectivity is preserved through composition with nonzero scaling factors is standard but important, and the claim embodies it exactly.
3. **CA proof attempt:**

We introduce all variables and field instance via the given scaffold. We use grind to deduce that the product a * c is nonzero, then that a * c * u is nonzero. We set h7 to be the given output equality, matching the left and right sides as (a * c * u) * x + ((a * c * v) + (a * d) + b). To match MathAILab.lemma0, whose affine right-hand structure is ((a * c) * x) + ((a * d) + b), we seek to instantiate its slope and offset terms by grouping field expressions accordingly. We set: a' = a*c*u, b' = (a*c*v) + (a*d) + b, c' = 1, d' = 0, which reduces the argument formulas to ((a * c * u) * 1) * x + ((a * c * u) * 0 + b') = ((a * c * u) * 1) * y + ((a * c * u) * 0 + b'), or, after field normalization, the same as the context equality (by grind). We introduce this normalized equality as h8 using grind from h7. The three lemma0 hypotheses are now: a' ≠ 0 (i.e., a * c * u ≠ 0), c' ≠ 0 (i.e., 1 ≠ 0, which grind proves), and h8—the equality. The structured application of lemma0 closes x = y, which is the goal. We conclude with exact.

4. **Author certificate check:** `verified`. 

**Repair decision:** raw_feedback

**CA's proposed correction (unverified):** {'diagnostic': "Previous attempts failed because the application of lemma0 required the field equality to be exactly of the form ((a * c * u) * 1 * x) + ((a * c * u) * 0 + b') = ..., while the available hypotheses used more direct factors ((a * c * u) * x + ...). Lean typechecks strictly and required a normalization lemma before the application.", 'cause': "The equality in the context was not structurally identical to the lemma's hypothesis; as a result, direct application failed typechecking. Lean does not automatically field-simplify at the meta-level in lemma applications.", 'change': "Insert a grind-normalization step (as h8) to restate the equality in the precise structural form required by lemma0, showing that multiplying by 1 and adding 0 does not change its value, then apply lemma0 with these exact arguments. All facts are introduced as 'have' before lemma application. This ensures match of the expected lemma pattern.", 'expected_check': 'Lean finds each of the three required hypotheses for lemma0 established at the application site, typechecking the lemma call and allowing the proof to complete with exact.'}

**Observed repair assessment:** {'plan_changed': True, 'diagnostic_changed': True, 'repair_intent_complete': True, 'author_verified': True, 'note': 'Plan or diagnostic changes are search activity, not proof of mathematical progress.'}

5. **Formalizer:** Not called; the author attempt was retained.

6. **Final certificate:**

```lean
intro K inst a b c d x y u v h1 h2 h3 h4
have h5 : a * c ≠ 0 := by grind
have h6 : a * c * u ≠ 0 := by grind
have h7 : (a * c * u) * x + ((a * c * v) + (a * d) + b) = (a * c * u) * y + ((a * c * v) + (a * d) + b) := by exact h4
have h8 : (a * c * u) * 1 * x + ((a * c * u) * 0 + ((a * c * v) + (a * d) + b)) = (a * c * u) * 1 * y + ((a * c * u) * 0 + ((a * c * v) + (a * d) + b)) := by grind
have hxyeq := MathAILab.lemma0 K (((a * c) * u)) (((((a * c) * v) + (a * d)) + b)) (1) (0) (x) (y) h6 (by grind) h8
exact MathAILab.lemma0 K (a * c * u) ((a * c * v) + (a * d) + b) 1 0 x y h6 (by grind) h8
```

7. **Independent check:** `verified`; axiom audit ['propext', 'Classical.choice', 'Quot.sound']; compiled lemma reference `True`.

8. **Outcome:** Verified result retained.

Check trace: full_plan: verified.

## Run interventions and next steps

- Three failure contexts for the same frozen three-map theorem, paired feedback conditions. Same model, typed schemas, frozen target, supporting lemma, max five loops and ten requests per arm. Alternating order. No target proof supplied. Not a cross-problem success-rate estimate.
- Condition: raw_feedback; source failure loop 2. Iteration 0 is supplied historical context, not a new proof attempt.
- The root theorem was imported from the earlier run and is freshly checked when used. Only verification of c011 in the new records counts as an experiment success.

## Usage and interpretation

Recorded input tokens: 43,338. Output tokens: 5,477. Missing usage records: 0.

A verified result means Lean checked the frozen formal statement and allowed axioms. It does not certify novelty, usefulness, or all accompanying prose. A compiled lemma reference demonstrates formal reuse, not that the lemma was mathematically indispensable or caused better performance.

The elementary topic and restricted statement language make this an initial workflow demonstration with live models. Open-ended theorem generation, arbitrary Lean declarations, mathematical-library retrieval, and hidden-q research remain outside this experiment.

## Audit files

- [Session state and candidate provenance](discovery-state.json)
- [Run summary](summary.json)
- [Original requests and responses](events.jsonl)
- [All proof iterations](iterations.jsonl)
