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
| 2 | c011 | failed | rejected | yes | False | 2 |
| 3 | c011 | failed | failed | yes | False | 2 |
| 4 | c011 | failed | failed | yes | False | 2 |
| 5 | c011 | failed | rejected | yes | False | 2 |

## Representative iterations

Selected deterministically: the first and last attempt for each conjecture, the first failure, and the first formalizer attempt using structured lemma applications, with up to eight detailed examples. The complete ledger above and JSON records preserve every completed attempt; interrupted loops are marked separately.

### Loop 1 Injectivity of triple composition of affine maps under nonzero scaling factors

1. **Claim and assumptions:** frozen `9e4ababf4941398a`; no statement revision during this attempt.
2. **Earlier review:** The claim precisely formalizes the injectivity of a triple composition of affine maps over an arbitrary field. Since each individual affine map is of the form x ↦ a*x + b, with a nonzero for injectivity, the product of the three scaling factors (a * c * u) being nonzero ensures the composed map is injective. The universal quantification over fields aligns with the natural-language claim and the assumptions align with injectivity criteria. The insight that injectivity is preserved through composition with nonzero scaling factors is standard but important, and the claim embodies it exactly.
3. **CA proof attempt:**

Let f(x) = (((a * c) * u) * x) + (((a * c) * v) + (a * d) + b). Since a, c, u are all nonzero in the field K, (a * c * u) ≠ 0. Hence f is an affine map whose slope is nonzero, so it's injective. If f(x) = f(y), then x = y by injectivity. The proof is a direct computation: the constant part cancels, the scaling factor is invertible. We formalize this by reducing to the injectivity lemma for affine maps (MathAILab.lemma0) with the correct parameter mapping: slope = (a * c * u), offset = ((a * c * v) + (a * d) + b). Its two nonzero hypotheses (slope and "d" parameter) can be discharged since our original (a ≠ 0, c ≠ 0, u ≠ 0) imply (a * c * u) ≠ 0 and "d" parameter matches as d. The required output x = y follows immediately from the supporting lemma.

4. **Author certificate check:** `failed`. The submitted proof did not close the frozen statement.

**Repair decision:** raw_feedback

**CA's proposed correction (unverified):** {'diagnostic': 'Unknown identifier h_acu_ne; type mismatch in direct application; lemma not applied with context sufficient for its expectations.', 'cause': 'h_acu_ne was only constructed after its usage, and parameter mappings to lemma0 were not fully matched in the context. Directly mapping the statement to lemma0 requires aligning the scalar projections—not just copying expressions. Previous argument handled parameter order and applications incorrectly.', 'change': "First, introduce variables and hypotheses. Next, derive that (a * c * u) ≠ 0 using assumptions and 'grind'. Then, rewrite the core equality h4 into the form needed for lemma0 using 'rw'. Finally, apply lemma0, supplying the correct scalar mappings and supporting proofs, with everything proven prior to the application.", 'expected_check': 'The script will rewrite h4 so it fits directly into the format for lemma0 (an affine map with nonzero scaling). Next, it will prove all needed inequalities and the final equality, and then apply lemma0, which yields x = y, closing the goal.'}

**Observed repair assessment:** {'plan_changed': True, 'diagnostic_changed': True, 'repair_intent_complete': True, 'author_verified': False, 'note': 'Plan or diagnostic changes are search activity, not proof of mathematical progress.'}

5. **Formalizer:** We introduce all variables and hypotheses. We show that (a * c * u) ≠ 0 holds by combining the nonzero hypotheses for a, c, and u using grind. Next, we rewrite the given equation h4 into the form required for the supporting lemma (MathAILab.lemma0): an equality between two affine expressions with slope (a * c * u), offset ((a * c * v + a * d) + b), and extra parameter d. After rewriting, we supply the supporting inequalities and this equation to MathAILab.lemma0, which immediately yields x = y.

6. **Final certificate:**

```lean
intro K inst a b c d x y u v h1 h2 h3 h4
have h_acu_ne : (a * c * u) ≠ 0 := by
  grind
have h_eq : ((a * c * u) * x) + ((a * c * v + a * d) + b) = ((a * c * u) * y) + ((a * c * v + a * d) + b) := by
have MathAILab_lemma0_application := MathAILab.lemma0 K (((a * c) * u)) (b) ((((a * c) * v) + (a * d))) (d) (x) (y) h_acu_ne h2 h_eq
  rw h4
exact MathAILab.lemma0 K (a * c * u) b (a * c * v + a * d) d x y h_acu_ne h2 h_eq
```

7. **Independent check:** `failed`; axiom audit not passed; compiled lemma reference `False`.

8. **Outcome:** Unresolved; diagnostics retained for the next bounded repair.

Check trace: full_plan: failed; bounded_search: failed.

Checker diagnostic excerpt:

```text
{"caption":"","data":"unsolved goals\nK : Type\ninst : Lean.Grind.Field K\na b c d x y u v : K\nh1 : a ≠ 0\nh2 : c ≠ 0\nh3 : u ≠ 0\nh4 : a * c * u * x + (a * c * v + a * d + b) = a * c * u * y + (a * c * v + a * d + b)\nh_acu_ne : a * c * u ≠ 0\n⊢ a * c * u * x + (a * c * v + a * d + b) = a * c * u * y + (a * c * v + a * d + b)","endPos":{"column":113,"line":16},"fileName":"Candidate.lean","isSilent":false,"keepFullRange":false,"kind":"Tactic.unsolvedGoals","pos":{"column":111,"line":16},"severity":"error"}
{"caption":"","data":"Application type mismatch: The argument\n  h2\nhas type\n  c ≠ 0\nbut is expected to have type\n  a * c * v + a * d ≠ 0\nin the application\n  lemma0 K (a * c * u) b (a * c * v + a * d) d x y h_acu_ne h2","endPos":{"column":129,"line":17},"fileName":"Candidate.lean","isSilent":false,"keepFullRange":false,"kind":"[anonymous]","pos":{"column":127,"line":17},"severity":"error"}
{"caption":"","data":"unsolved goals\nK : Type\ninst : Lean.Grind.Field K\na b c d x y u v : K\nh1 : a ≠ 0\nh2 : c ≠ 0\nh3 : u ≠ 0\nh4 : a * c * u * x + (a * c * v + a * d + b) = a * c * u * y + (a * c * v + a * d + b)\nh_acu_ne : a * c * u ≠ 0\nh_eq : a * c * u * x + (a * c * v + a * d + b) = a * c * u * y + (a * c * v + a * d + b)\n⊢ x = y","endPos":{"column":83,"line":19},"fileName":"Candidate.lean","isSilent":false,"keepFullRange":false,"kind":"Tactic.unsolvedGoals","pos":{"column":58,"line":12},"severity":"error"}
{"caption":"","data":"'MathAILab.candidate' depends on axioms: [propext, sorryAx, Classical.choice, Quot.sound]","endPos":{"column":6,"line":20},"fileName":"Candidate.lean","isSilent":false,"keepFullRange":false,"kind":"[anonymous]","pos":{"column":0,"line":20},"severity":"information"}
{"caption":"","data":"theorem MathAILab.candidate : MathAILab.ConjectureGo
```


### Loop 5 Injectivity of triple composition of affine maps under nonzero scaling factors

1. **Claim and assumptions:** frozen `9e4ababf4941398a`; no statement revision during this attempt.
2. **Earlier review:** The claim precisely formalizes the injectivity of a triple composition of affine maps over an arbitrary field. Since each individual affine map is of the form x ↦ a*x + b, with a nonzero for injectivity, the product of the three scaling factors (a * c * u) being nonzero ensures the composed map is injective. The universal quantification over fields aligns with the natural-language claim and the assumptions align with injectivity criteria. The insight that injectivity is preserved through composition with nonzero scaling factors is standard but important, and the claim embodies it exactly.
3. **CA proof attempt:**

We introduce all variables and hypotheses per the intro_scaffold. Set s := a * c * u. By h1, h2, h3 (all nonzero in a field) we have s ≠ 0. Our equation h4 is (s * x) + (slope part * v + offset part + b) = (s * y) + (slope part * v + offset part + b); simplifying, the terms match the required format for lemma0 if we treat the transformation as a single affine map with slope s and the appropriate offset. For lemma0, the appropriate substitution is: a₀ := a * c * u, b₀ := (a * c * v) + (a * d) + b, c₀ := 1, d₀ := 0. Each of its hypotheses is satisfied: a₀ ≠ 0 (from above), c₀ = 1 ≠ 0 in any field, and the equation becomes exactly h4. Applying lemma0 under these substitutions yields x = y, as required.

4. **Author certificate check:** `failed`. The submitted proof did not close the frozen statement.

**Repair decision:** raw_feedback

**CA's proposed correction (unverified):** {'diagnostic': "The previous proof left goals unsolved because it attempted to apply the lemma (and use hypothesis h_eq) before h_eq had actually been introduced. In Lean's logic, facts must be available before references or applications that depend on them can be performed; otherwise, applications fail and goals are left open.", 'cause': 'Lemma0 was applied before introducing its depended-on hypothesis h_eq. The result was that h_eq did not exist when attempting to pass it as a lemma argument, which crashed the elaboration. Also, the result of lemma0 was not used to close the goal directly.', 'change': 'First introduce all required facts (including h_eq) using have and individual grind/rw steps as needed. After all hypotheses needed by lemma0 exist in context, formally record the lemma application in the structured applications field. Then, close the goal using exact lem_triple_affine_inj, matching the main goal type.', 'expected_check': 'Now, the lemma is only applied after all its facts are in scope, and Lean can match the result x = y to the main goal, closing it. No unsolved goals remain.'}

**Observed repair assessment:** {'plan_changed': True, 'diagnostic_changed': True, 'repair_intent_complete': True, 'author_verified': False, 'note': 'Plan or diagnostic changes are search activity, not proof of mathematical progress.'}

5. **Formalizer:** All variables and assumptions are introduced as required. h_acu_ne is established by grind, as a, c, u ≠ 0 in the field. The equation hypothesis h4 is rewritten as h_eq in the precise lemma0 form. We apply MathAILab.lemma0 with: slope ((a * c) * u), offset ((a * c) * v) + (a * d) + b, scale 1, translation 0, and the two elements x, y. The required nonzero proof for the scale parameter is grind (1 ≠ 0 in any field). h_eq and h_acu_ne discharge the other obligations. The result from lemma0, x = y, closes the goal.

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

## Run interventions and next steps

- Three failure contexts for the same frozen three-map theorem, paired feedback conditions. Same model, typed schemas, frozen target, supporting lemma, max five loops and ten requests per arm. Alternating order. No target proof supplied. Not a cross-problem success-rate estimate.
- Condition: raw_feedback; source failure loop 13. Iteration 0 is supplied historical context, not a new proof attempt.
- The root theorem was imported from the earlier run and is freshly checked when used. Only verification of c011 in the new records counts as an experiment success.

## Usage and interpretation

Recorded input tokens: 72,142. Output tokens: 8,216. Missing usage records: 0.

A verified result means Lean checked the frozen formal statement and allowed axioms. It does not certify novelty, usefulness, or all accompanying prose. A compiled lemma reference demonstrates formal reuse, not that the lemma was mathematically indispensable or caused better performance.

The elementary topic and restricted statement language make this an initial workflow demonstration with live models. Open-ended theorem generation, arbitrary Lean declarations, mathematical-library retrieval, and hidden-q research remain outside this experiment.

## Audit files

- [Session state and candidate provenance](discovery-state.json)
- [Run summary](summary.json)
- [Original requests and responses](events.jsonl)
- [All proof iterations](iterations.jsonl)
