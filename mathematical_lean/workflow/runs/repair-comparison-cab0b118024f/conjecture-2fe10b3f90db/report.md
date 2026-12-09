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
| 1 | c011 | rejected | rejected | yes | False | 2 |
| 2 | c011 | failed | rejected | yes | False | 2 |
| 3 | c011 | rejected | rejected | yes | False | 2 |
| 4 | c011 | rejected | failed | yes | False | 2 |
| 5 | c011 | failed | rejected | yes | False | 2 |

## Representative iterations

Selected deterministically: the first and last attempt for each conjecture, the first failure, and the first formalizer attempt using structured lemma applications, with up to eight detailed examples. The complete ledger above and JSON records preserve every completed attempt; interrupted loops are marked separately.

### Loop 1 Injectivity of triple composition of affine maps under nonzero scaling factors

1. **Claim and assumptions:** frozen `9e4ababf4941398a`; no statement revision during this attempt.
2. **Earlier review:** The claim precisely formalizes the injectivity of a triple composition of affine maps over an arbitrary field. Since each individual affine map is of the form x ↦ a*x + b, with a nonzero for injectivity, the product of the three scaling factors (a * c * u) being nonzero ensures the composed map is injective. The universal quantification over fields aligns with the natural-language claim and the assumptions align with injectivity criteria. The insight that injectivity is preserved through composition with nonzero scaling factors is standard but important, and the claim embodies it exactly.
3. **CA proof attempt:**

Introduce all variables and hypotheses. First, note that h1 : a ≠ 0, h2 : c ≠ 0, and h3 : u ≠ 0 imply that the product (a * c * u) ≠ 0, as the product of nonzero elements in a field is nonzero. Next, observe that the given equality can be rewritten as:

    ((a * c * u) * x + ((a * c * v) + (a * d) + b)) = ((a * c * u) * y + ((a * c * v) + (a * d) + b)),

which matches the form required to apply MathAILab.lemma0 (with a replaced by a * c * u, c by 1, d by (a * c * v) + (a * d), and b by b). All required hypotheses for lemma0 in this instantiation are satisfied: (a * c * u) ≠ 0 (shown above), 1 ≠ 0 (holds in any field), and the equality is our hypothesis h4. Therefore, by lemma0, x = y.

4. **Author certificate check:** `rejected`. Only the documented tactic body is allowed; comments, strings and commands are rejected.

**Repair decision:** raw_feedback

**CA's proposed correction (unverified):** {'diagnostic': 'Previous attempt failed because it attempted to use lemma0 with mismatched arguments/substitutions and gave duplicate or unclear names.', 'cause': "The main error was confusing the two 'slope' parameters for lemma0 and their joined algebraic meaning, and possibly not evaluating the new required distinct substitutions and hypotheses proof obligations in context. Additionally, Lean feedback on non-unique lemma result name syntax was not heeded.", 'change': 'Recalculate the appropriate substitutions to lemma0 so that the original equality fits its expected form. Produce and name necessary intermediate hypotheses and scalar expressions stepwise. Ensure all hypotheses for the lemma application are proven and the substitution is sound. Give a distinct simple name for the lemma result, and set up for exact conclusion.', 'expected_check': 'Each lemma hypothesis—nonzero factors for the coefficient and for 1, and the equality—is proven in the relevant local context; the application of lemma0 completes the argument, and exact lemma_result closes the proof.'}

**Observed repair assessment:** {'plan_changed': True, 'diagnostic_changed': True, 'repair_intent_complete': True, 'author_verified': False, 'note': 'Plan or diagnostic changes are search activity, not proof of mathematical progress.'}

5. **Formalizer:** Introduce all variables and hypotheses. Combine the nonzero constraints h1, h2, h3 to establish that the product (a * c * u) ≠ 0, and establish 1 ≠ 0 for use in lemma0. Recognize that the given equality is of the form required by lemma0, identifying a := a * c * u, c := 1, d := a * c * v + a * d, and b as b. Verify all lemma hypotheses in context. Apply lemma0 with these substitutions to yield x = y.

6. **Final certificate:**

```lean
intro K inst a b c d x y u v h1 h2 h3 h4
have alpha_ne : a * c * u ≠ 0 := by
  grind
have one_ne_zero : (1 : K) ≠ 0 := by
  grind
have lemma_result := MathAILab.lemma0 K (((a * c) * u)) (b) (1) ((((a * c) * v) + (a * d))) (x) (y) alpha_ne one_ne_zero h4
have d' : K := a * c * v + a * d
exact lemma_result
```

7. **Independent check:** `rejected`; axiom audit not passed; compiled lemma reference `False`.

8. **Outcome:** Unresolved; diagnostics retained for the next bounded repair.

Check trace: full_plan: rejected; bounded_search: failed; bounded_search: rejected.

Checker diagnostic excerpt:

```text
Only the documented tactic body is allowed; comments, strings and commands are rejected.
```


### Loop 5 Injectivity of triple composition of affine maps under nonzero scaling factors

1. **Claim and assumptions:** frozen `9e4ababf4941398a`; no statement revision during this attempt.
2. **Earlier review:** The claim precisely formalizes the injectivity of a triple composition of affine maps over an arbitrary field. Since each individual affine map is of the form x ↦ a*x + b, with a nonzero for injectivity, the product of the three scaling factors (a * c * u) being nonzero ensures the composed map is injective. The universal quantification over fields aligns with the natural-language claim and the assumptions align with injectivity criteria. The insight that injectivity is preserved through composition with nonzero scaling factors is standard but important, and the claim embodies it exactly.
3. **CA proof attempt:**

We introduce all variables as required by the statement. Given the equality of the composed affine expressions, we first use field algebra (grind) to isolate the linear parts, recognizing that the same offset occurs on both sides. This produces (a * c * u) * x = (a * c * u) * y. The product of nonzero elements is nonzero (grind justifies this). We now apply the supporting lemma (MathAILab.lemma0), substituting slope a' := a * c * u, offset b' := (a * c * v) + a * d + b, additional slope c' := 1, additional offset d' := 0, to the equality above (rewritten so both sides are in precisely the required form). Concluding with exact yields x = y because injectivity holds for all nonzero slopes as shown in the lemma.

4. **Author certificate check:** `failed`. The submitted proof did not close the frozen statement.

**Repair decision:** raw_feedback

**CA's proposed correction (unverified):** {'diagnostic': "Previous proof failed because: (1) The equality given by h4 was not in the syntactic form expected by lemma0. (2) Directly grinding produced only (a * c * u) * x = (a * c * u) * y, which does not match lemma0's required summation form. (3) The hypothesis proofs for the lemma application were nonlocal or impermissible syntactically.", 'cause': "MathAILab.lemma0 expects the equality structured as: (a' * c')*x + (a'*d' + b') = (a'*c')*y + (a'*d'+b'). The proof did not generate such an equality directly from h4, nor did it establish it as a named local fact. Also, missing or misapplied local names led to Lean errors when applying the lemma. The previous application substituted zeroes and ones for various offsets/slopes (e.g., b=0,c=1,d=0) without carefully matching the offsets in the original statement.", 'change': "Insert an explicit equality (offset_eq) restating h4 in the precise syntactic form lemma0 expects, using rw h4 to rewrite the goal. Use this as a direct hypothesis for the lemma. Supply the sum offset (a * c * v)+(a * d)+b as b' for the lemma. Use local names (prod_nonzero, grind, offset_eq) as hypothesis proofs. Carefully check variable substitutions to match both the structure and variable roles in lemma0.", 'expected_check': "Lean will verify that offset_eq has the precise form lemma0 requires, the substitutions for (a', b', c', d', x, y) are valid, the hypotheses (prod_nonzero, c'≠0, equality) match needing grind only for c'≠0 because 1≠0, and that the conclusion x=y is reached as wanted."}

**Observed repair assessment:** {'plan_changed': True, 'diagnostic_changed': True, 'repair_intent_complete': True, 'author_verified': False, 'note': 'Plan or diagnostic changes are search activity, not proof of mathematical progress.'}

5. **Formalizer:** First, introduce all quantified variables and hypotheses. Next, establish that the product (a * c * u) is nonzero using field properties via grind. Then, by simplifying both sides of the given equality and removing the common offset, we get (a * c * u) * x = (a * c * u) * y. Now, apply MathAILab.lemma0 with the composed slope, offset, and the values for c'=1, d'=0, after confirming requirements: a'=(a * c * u) ≠ 0 (prod_nonzero), c'=1 ≠ 0 (via grind), and the needed equality, for which we simply rewrite the original hypothesis to get the required syntactic form using rw. Each hypothesis proof for lemma0 is now a permitted tactic or local name. This concludes x = y as required.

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
- Condition: raw_feedback; source failure loop 30. Iteration 0 is supplied historical context, not a new proof attempt.
- The root theorem was imported from the earlier run and is freshly checked when used. Only verification of c011 in the new records counts as an experiment success.

## Usage and interpretation

Recorded input tokens: 54,293. Output tokens: 7,721. Missing usage records: 0.

A verified result means Lean checked the frozen formal statement and allowed axioms. It does not certify novelty, usefulness, or all accompanying prose. A compiled lemma reference demonstrates formal reuse, not that the lemma was mathematically indispensable or caused better performance.

The elementary topic and restricted statement language make this an initial workflow demonstration with live models. Open-ended theorem generation, arbitrary Lean declarations, mathematical-library retrieval, and hidden-q research remain outside this experiment.

## Audit files

- [Session state and candidate provenance](discovery-state.json)
- [Run summary](summary.json)
- [Original requests and responses](events.jsonl)
- [All proof iterations](iterations.jsonl)
