# Conjecture generation and proof experiment

## Outcome

Research brief: Explore when composing two affine maps over an arbitrary field preserves injectivity. Propose useful sufficient conditions, investigate necessity, and identify a supporting result that can be reused. Generate the claims yourself; no target theorem or proof is supplied.

Status: **completed**. Stop reason: `global_budget_exhausted`.

**10 CA-authored drafts, 1 separate encoding versions; 1 verified statements; 0 checked reuse results.**
Proof loops started: **30 / 30**. Model requests: **72 / 90**.

The loop cap is a maximum, not a requirement to spend all 30 attempts. Draft generation and statement review are setup calls under the same global model-call cap. Every proof retry and transfer attempt consumes a proof loop. A completed orchestration step does not imply a proof succeeded.

Author and statement reviewer model: `gpt-4.1-mini`. Formalizer: `gpt-4.1-mini`.

This is a narrow algebra research-workflow experiment. CA chooses the mathematical claims. A statement formalizer can translate an unchanged CA claim into a new encoding version; the server renders validated polynomial relations into universally quantified field statements. No claim of mathematical novelty or hidden-potential recovery is made.

## Main findings

- Claim generation produced 10 drafts; 3 could not be expressed in the supported statement language.
- Exact rational screening rejected 3 encodings. Screening and prose-to-formula alignment must be checked before proof search.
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
| c001 | Sufficient condition for injectivity of composition of affine maps via linear parts | screen_refuted | counterexample | not frozen |
| c002 | Necessity of nonzero linear parts for composition injectivity | revision_requested | no_counterexample_found | not frozen |
| c003 | Supporting lemma: Injectivity criterion for affine maps | invalid_draft | not run | not frozen |
| c004 | Sufficient condition: Composition of injective affine maps is injective | screen_refuted | counterexample | not frozen |
| c005 | Necessity of nonzero linear coefficients for injective composition | screen_refuted | counterexample | not frozen |
| c006 | Supporting lemma: Injectivity criterion for affine maps | invalid_draft | not run | not frozen |
| c007 | Sufficient condition: Composition of injective affine maps is injective | verified | no_counterexample_found | fabafb611b12a640 |
| c008 | Sufficient condition for composition injectivity via linear nonzero factors | revision_requested | no_counterexample_found | not frozen |
| c009 | Necessity of nonzero linear coefficients for injective composition | awaiting_statement_review | no_counterexample_found | not frozen |
| c010 | Supporting lemma: Injectivity criterion for affine maps | invalid_draft | not run | not frozen |
| c011 | Injectivity of triple composition of affine maps under nonzero scaling factors | unresolved | no_counterexample_found | 9e4ababf4941398a |

### c001 Sufficient condition for injectivity of composition of affine maps via linear parts

**CA claim:** If two affine maps over a field K, defined by f(x) = a * x + b and g(x) = c * x + d, are both injective, then their composition h(x) = f(g(x)) is also injective.

**Motivation:** Over an arbitrary field, affine maps f(x) = a * x + b are injective if and only if a is nonzero. Composition of two such injective maps intuitively preserves injectivity because the product of two nonzero scalars is nonzero.

**Canonical statement:**

```lean
∀ (K : Type) [Lean.Grind.Field K] (a b c d x y : K), (a ≠ 0) → (c ≠ 0) → (((((a * c) * x) + ((a * d) + b)) ≠ (((a * c) * y) + ((a * d) + b))))
```

**Counterexample:** {'a': '-2', 'b': '-2', 'c': '-2', 'd': '-2', 'x': '-2', 'y': '-2'}. All assumptions hold and a conclusion fails under exact rational arithmetic. This is a rational falsification witness, not a Lean-certified refutation.

**Skeptic:** alignment `aligned`; worth pursuing `True`.

The claim precisely captures that the composition of two injective affine maps over a field remains injective, supported by the condition that the linear coefficients a and c are nonzero, a standard and well-known fact. The universal quantified statement correctly reflects this property. This aligns well with the brief to identify sufficient conditions and investigate necessity for injectivity preservation under composition.

**Objection:** The screen's counterexample with a = c = -2 does not invalidate the claim; with both nonzero a and c, the composition is indeed injective. Rather, the counterexample seems ill-formed or misinterpreted, as setting all parameters and variables to the same value does not demonstrate a failure of injectivity. A more precise objection could arise if the field is trivial or the affine maps degenerate, but within the standard field context and stated assumptions, no valid counterexample exists.

**Revision feedback (assistant):** The prose theorem is plausible, but the encoded statement asserts unequal outputs even when x=y. The exact witness refutes the encoding. Repair the missing logical premise or use the equality-implies-equal-inputs definition; do not dismiss the screening result.


### c002 Necessity of nonzero linear parts for composition injectivity

**CA claim:** If the composition h(x) = f(g(x)) of two affine maps f(x) = a * x + b and g(x) = c * x + d over a field K is injective, then both a and c are nonzero.

**Motivation:** Since injectivity of an affine map corresponds to its linear coefficient being nonzero, the composition's linear coefficient a*c must be nonzero; this implies both a and c are nonzero to avoid losing injectivity.

**Canonical statement:**

```lean
∀ (K : Type) [Lean.Grind.Field K] (a b c d x y : K), ((((a * c) * x) + ((a * d) + b)) ≠ (((a * c) * y) + ((a * d) + b))) → ((a ≠ 0) ∧ (c ≠ 0))
```

Screened 1024 assignments; 638 satisfied the hypotheses. Finding no counterexample does not establish a universal theorem or cover all field characteristics.

**Skeptic:** alignment `aligned`; worth pursuing `True`.

The natural-language claim states a property of composition of two affine maps over an arbitrary field, specifically, that if the composition is injective, then both linear coefficients are nonzero. The formal universally quantified statement correctly captures this: for any elements a,b,c,d,x,y of the field K, if the composition h(x) = f(g(x)) = a*c*x + a*d + b is injective (so h(x) ≠ h(y) whenever x ≠ y), then a ≠ 0 and c ≠ 0. This matches the common algebraic fact that an affine map over a field is injective if and only if its linear coefficient is nonzero, and that the linear part of the composition is a*c. The assumptions and conclusions are well-aligned. The claim is relevant for the brief, nontrivial since it pinpoints necessity conditions when composing affine maps preserves injectivity, and the assumptions are the minimum needed (field structure, definition of affine maps).

**Objection:** The screening tool cannot prove validity over all fields, and potential pathological or trivial fields might challenge the universal quantification (e.g., the trivial field where 0=1). However, by the definition of a field, zero divisors do not exist and 0 ≠ 1, so the reasoning is sound. No concrete counterexample exists over a true field. No objection to the claim as it stands.

**Revision feedback (assistant):** The encoded theorem says two distinct output values force both slopes nonzero. This is a useful separation lemma, but its prose instead assumes global injectivity. Generate a new candidate whose prose describes precisely the encoded hypothesis. Do not claim equivalence of those hypotheses without an additional argument.


### c003 Supporting lemma: Injectivity criterion for affine maps

**CA claim:** An affine map f(x) = m * x + n over any field K is injective if and only if m is nonzero.

**Motivation:** This fundamental lemma provides a direct injectivity test for affine maps which can be used to analyze composition injectivity by breaking down into linear parts and translations.

**Canonical statement:**

```lean
Invalid statement language
```

Screened 0 assignments; 0 satisfied the hypotheses. Finding no counterexample does not establish a universal theorem or cover all field characteristics.

**Skeptic:** alignment `not assessed`; worth pursuing `not assessed`.

Use polynomial expressions with +, -, *, parentheses, and permitted variables.

**Revision feedback (assistant):** The expression language cannot contain f(x), m, n, or an equality inside a left/right expression. Use only permitted scalar variables and polynomial expressions. State one precise direction of the injectivity criterion with the needed hypotheses.


### c004 Sufficient condition: Composition of injective affine maps is injective

**CA claim:** For all a,b,c,d,x,y in field K, if a != 0 and c != 0, then ((a*c)*x + (a*d + b) = (a*c)*y + (a*d + b)) implies x = y.

**Motivation:** Injectivity of an affine map f(x) = a*x + b depends on a != 0. The composition of two such maps has linear part a*c. If a and c are nonzero, the composition is injective since a*c is nonzero.

**Canonical statement:**

```lean
∀ (K : Type) [Lean.Grind.Field K] (a b c d x y : K), (a ≠ 0) → (c ≠ 0) → (((((a * c) * x) + ((a * d) + b)) = (((a * c) * y) + ((a * d) + b))) ∧ (x = y))
```

**Counterexample:** {'a': '-2', 'b': '-1/2', 'c': '1/2', 'd': '1/2', 'x': '1', 'y': '2'}. All assumptions hold and a conclusion fails under exact rational arithmetic. This is a rational falsification witness, not a Lean-certified refutation.

**Skeptic:** alignment `mismatch`; worth pursuing `True`.

The claim attempts to express the injectivity of the composition of two affine maps over a field K given that the linear coefficients a and c are nonzero. The mathematical content is correct: if both a and c are nonzero elements in a field, their product is nonzero, ensuring injectivity of the composition. However, the provided universally quantified statement is malformed: it asserts that if ((a*c)*x + (a*d + b)) equals ((a*c)*y + (a*d + b)), then x = y, which matches the core injectivity condition, but then the conclusion also includes x = y as a conjunct, making the formula nonsensical since the implication essentially states that if equation E holds then x=y and x=y. Furthermore, the 'conclusions' array has both the equality of images and x=y as elements, as if both are conclusions; equality of images is the premise, not a conclusion. This is likely a mis-specification of the claim. The canonical readback is similarly flawed, containing a conjunction of equality expression and equality of inputs asserted together, instead of implication. Thus the draft claim does not match the intended universal quantification of an implication that captures injectivity of the affine composition. This constitutes a mismatch in alignment.

**Objection:** The key objection is that the claim statement is incorrectly formulated as a conjunction (premise and conclusion stated together) rather than as an implication. Specifically, the formula should be: For all a,b,c,d,x,y ∈ K, (a ≠ 0 ∧ c ≠ 0) → (((a*c)*x + (a*d + b) = (a*c)*y + (a*d + b)) → x = y). Instead, the provided claim conjoins the equality of images and equality of preimages in the conclusion side, which is logically incorrect and potentially unsound. Thus, the claim as stated is a logical mismatch and cannot be considered a true universally quantified field statement.


### c005 Necessity of nonzero linear coefficients for injective composition

**CA claim:** For all a,b,c,d,x,y in field K, if ((a*c)*x + (a*d + b) = (a*c)*y + (a*d + b)) implies x = y, then a != 0 and c != 0.

**Motivation:** If the composition is injective, then a*c must be nonzero. This implies both a and c are nonzero in a field, since zero times anything is zero.

**Canonical statement:**

```lean
∀ (K : Type) [Lean.Grind.Field K] (a b c d x y : K), ((((a * c) * x) + ((a * d) + b)) = (((a * c) * y) + ((a * d) + b))) → (x ≠ y) → ((a ≠ 0) ∧ (c ≠ 0))
```

**Counterexample:** {'a': '2', 'b': '-2', 'c': '0', 'd': '-2', 'x': '2', 'y': '1'}. All assumptions hold and a conclusion fails under exact rational arithmetic. This is a rational falsification witness, not a Lean-certified refutation.

**Skeptic:** alignment `mismatch`; worth pursuing `True`.

The claim attempts to assert that injectivity of the composed affine map implies a and c are nonzero. However, the universally quantified statement as given does not match that: it states that if equality of the composed values implies x = y, then a and c are nonzero. But its quantification over all variables including both x and y simultaneously is problematic. Moreover, the screening test found a counterexample over the rationals where a is nonzero but c = 0 and yet the equality implies x = y does not hold, disproving the claimed statement. Hence, the natural-language claim about necessity is weaker or requires more careful formulation, such as restricting to all x,y with x ≠ y rather than logical structure used here. The nonzero product a*c is necessary for injectivity, but the components a and c can be nonzero separately, and the precise logical setup is important for the claim's correctness.

**Objection:** The screening counterexample with a=2, c=0, etc., shows the composition degenerates, contradicting the implication as stated. The quantification and implications in the claim appear logically misarranged or weaker than needed to conclude a≠0 and c≠0 from the given equality condition. The claim's statement fails in exactly one known counterexample instance and hence is invalid as universally quantified over the field.


### c006 Supporting lemma: Injectivity criterion for affine maps

**CA claim:** For all m,n,x,y in field K, if m != 0 and m*x + n = m*y + n, then x = y.

**Motivation:** This fundamental injectivity criterion for affine maps underpins the analysis of composition injectivity by focusing on the linear factor being nonzero.

**Canonical statement:**

```lean
Invalid statement language
```

Screened 0 assignments; 0 satisfied the hypotheses. Finding no counterexample does not establish a universal theorem or cover all field characteristics.

**Skeptic:** alignment `not assessed`; worth pursuing `not assessed`.

Only variables a,b,c,d,x,y,u,v, integers 0..9, unary minus, +, -, and * are allowed.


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


### c008 Sufficient condition for composition injectivity via linear nonzero factors

**CA claim:** For all a,b,c,d,x,y in field K, if a ≠ 0 and c ≠ 0, then equality of the composed affine maps' outputs implies equality of inputs, i.e. (((a*c)*x + (a*d + b)) = ((a*c)*y + (a*d + b))) → x = y.

**Motivation:** This directly encodes injectivity of the composition h(x) = f(g(x)) = (a*c)*x + (a*d + b). Injectivity holds iff a*c ≠ 0 which follows from a ≠ 0 and c ≠ 0 in a field.

**Canonical statement:**

```lean
∀ (K : Type) [Lean.Grind.Field K] (a b c d x y : K), (a ≠ 0) → (c ≠ 0) → ((((a * c) * x) + ((a * d) + b)) = (((a * c) * y) + ((a * d) + b))) → ((x = y))
```

Screened 1024 assignments; 111 satisfied the hypotheses. Finding no counterexample does not establish a universal theorem or cover all field characteristics.

**Skeptic:** alignment `aligned`; worth pursuing `True`.

The claim precisely states a universally quantified implication over a field: if a and c are nonzero in the field, then equality of the composed affine functions evaluated at x and y implies x = y. This is a direct characterization of injectivity for affine maps, leveraging the invertibility of nonzero elements in fields. The assumptions are minimal and well-stated, and the conclusion matches exactly the natural-language interpretation. The motivation and proof idea are standard, and the claim is useful in understanding when compositions of affine maps are injective over arbitrary fields.

**Objection:** No substantive objection: the statement is correct as is, and the conditions a ≠ 0 and c ≠ 0 are known necessary and sufficient to guarantee injectivity of the linear factor in such affine maps over fields. The only subtlety is that this fails in non-fields, but the claim explicitly quantifies over fields, so no counterexample arises within the stated domain.

**Revision feedback (assistant):** The canonical statement is an exact duplicate of verified c007. Repeating it with a new title is not a new theorem or a meaningful reuse milestone. Retain it as a rejected research direction.

**Intended dependency:** `c007`. Reuse succeeds only when a freshly checked final proof's printed term references the supplied lemma.


### c009 Necessity of nonzero linear coefficients for injective composition

**CA claim:** For all a,b,c,d,x,y in field K, if h(x) = (a*c)*x + (a*d + b) is injective, then a ≠ 0 and c ≠ 0.

**Motivation:** Injectivity of an affine map implies its linear coefficient is nonzero. Since the composition's linear coefficient is a*c, a*c ≠ 0 implies both a ≠ 0 and c ≠ 0 over a field.

**Canonical statement:**

```lean
∀ (K : Type) [Lean.Grind.Field K] (a b c d x y : K), ((((a * c) * x) + ((a * d) + b)) ≠ (((a * c) * y) + ((a * d) + b))) → ((a ≠ 0) ∧ (c ≠ 0))
```

Screened 1024 assignments; 638 satisfied the hypotheses. Finding no counterexample does not establish a universal theorem or cover all field characteristics.

**Skeptic:** alignment `aligned`; worth pursuing `True`.

The claim precisely matches the universally quantified statement asserting that injectivity of the composed affine map h(x) = (a*c)*x + (a*d + b) implies that both linear coefficients a and c are nonzero in an arbitrary field K. This aligns well with standard algebraic facts: over fields, nonzero linear coefficient is necessary for injectivity of affine maps, and the composition linear coefficient is the product a*c. The assumptions are proper, and the claim is nontrivial since it identifies a necessary condition for injectivity of the composition. No counterexamples exist over fields because zero product implies zero factor and hence failure of injectivity.

**Objection:** No objection. The claim is standard and universally true over fields due to the lack of zero divisors and the definition of injectivity in affine functions.

**Intended dependency:** `c007`. Reuse succeeds only when a freshly checked final proof's printed term references the supplied lemma.


### c010 Supporting lemma: Injectivity criterion for affine maps

**CA claim:** For all m,n,x,y in field K, if m ≠ 0 and (m*x + n) = (m*y + n), then x = y.

**Motivation:** Fundamental criterion for injectivity of affine maps: the linear coefficient must be nonzero for the map to be injective.

**Canonical statement:**

```lean
Invalid statement language
```

Screened 0 assignments; 0 satisfied the hypotheses. Finding no counterexample does not establish a universal theorem or cover all field characteristics.

**Skeptic:** alignment `not assessed`; worth pursuing `not assessed`.

Only variables a,b,c,d,x,y,u,v, integers 0..9, unary minus, +, -, and * are allowed.

**Intended dependency:** `c007`. Reuse succeeds only when a freshly checked final proof's printed term references the supplied lemma.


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
| 1 | c007 | rejected | verified | yes | False | 2 |
| 2 | c011 | rejected | failed | yes | False | 2 |
| 3 | c011 | failed | rejected | yes | False | 2 |
| 4 | c011 | failed | failed | yes | False | 2 |
| 5 | c011 | failed | failed | yes | False | 2 |
| 6 | c011 | failed | failed | yes | False | 2 |
| 7 | c011 | rejected | failed | yes | False | 2 |
| 8 | c011 | rejected | rejected | yes | False | 2 |
| 9 | c011 | failed | failed | yes | False | 2 |
| 10 | c011 | failed | failed | yes | False | 2 |
| 11 | c011 | failed | failed | yes | False | 2 |
| 12 | c011 | failed | failed | yes | False | 2 |
| 13 | c011 | failed | failed | yes | False | 2 |
| 14 | c011 | failed | failed | yes | False | 2 |
| 15 | c011 | failed | rejected | yes | False | 2 |
| 16 | c011 | rejected | rejected | yes | False | 2 |
| 17 | c011 | failed | failed | yes | False | 2 |
| 18 | c011 | failed | failed | yes | False | 2 |
| 19 | c011 | failed | rejected | yes | False | 2 |
| 20 | c011 | rejected | rejected | yes | False | 2 |
| 21 | c011 | rejected | rejected | yes | False | 2 |
| 22 | c011 | rejected | rejected | yes | False | 2 |
| 23 | c011 | rejected | rejected | yes | False | 2 |
| 24 | c011 | rejected | rejected | yes | False | 2 |
| 25 | — | No completed record | Interrupted or in progress; see event log | — | Not established | See event log |
| 26 | c011 | rejected | rejected | yes | False | 2 |
| 27 | c011 | rejected | rejected | yes | False | 2 |
| 28 | c011 | rejected | rejected | yes | False | 2 |
| 29 | c011 | rejected | rejected | yes | False | 2 |
| 30 | c011 | rejected | rejected | yes | False | 2 |

## Representative iterations

Selected deterministically: the first and last attempt for each conjecture, the first failure, and the first formalizer attempt using structured lemma applications, with up to eight detailed examples. The complete ledger above and JSON records preserve every completed attempt; interrupted loops are marked separately.

### Loop 1 Sufficient condition: Composition of injective affine maps is injective

1. **Claim and assumptions:** frozen `fabafb611b12a640`; no statement revision during this attempt.
2. **Earlier review:** The original prose claim states that for all elements a,b,c,d,x,y in a field K, if a and c are nonzero, then equality of the affine expressions ((a*c)*x + (a*d + b)) and ((a*c)*y + (a*d + b)) implies x = y. The canonical formal statement exactly matches this, using implication chains for the assumptions and the equation in the conclusion. The assumptions and conclusion correspond exactly to the original text, with no inconsistencies or variable renamings. The logical structure is an implication chain from nonzero a and c and equal affine expressions to x = y. The encoding correctly distinguishes assumptions and conclusions and preserves the meaning. Finite rational samples did not find a counterexample, supporting correctness. Hence, the formalization is well-aligned with the original claim. The reasoning corresponds to injectivity of an affine map with linear coefficient a*c, which is nonzero if a and c are nonzero, justifying injectivity and the conclusion x = y.
3. **CA proof attempt:**

K inst a b c d x y h1 h2 h3

4. **Author certificate check:** `rejected`. Unsupported Lean identifiers: add_left_inj, h3, mul_left_cancel, ne.mul. Lean has not run. Use identifiers in verification_contract.proof_language; Mathlib is not installed. Use Lean core tactics and valid Lean 4 syntax, or submit no certificate.

5. **Formalizer:** Introduce all variables and assumptions. Show that the product a*c is nonzero using the fact that both a and c are nonzero in a field. Rewrite the given equality by cancelling the common additive term a*d + b on both sides, obtaining equality of (a*c)*x and (a*c)*y. Use field properties to cancel the nonzero factor (a*c) on the left to deduce x = y. This proves the desired implication.

6. **Final certificate:**

```lean
intro K inst a b c d x y h1 h2 h3
grind
```

7. **Independent check:** `verified`; axiom audit ['propext', 'Classical.choice', 'Quot.sound']; compiled lemma reference `False`.

8. **Outcome:** Verified result retained.

Check trace: full_plan: rejected; bounded_search: verified.


### Loop 2 Injectivity of triple composition of affine maps under nonzero scaling factors

1. **Claim and assumptions:** frozen `9e4ababf4941398a`; no statement revision during this attempt.
2. **Earlier review:** The claim precisely formalizes the injectivity of a triple composition of affine maps over an arbitrary field. Since each individual affine map is of the form x ↦ a*x + b, with a nonzero for injectivity, the product of the three scaling factors (a * c * u) being nonzero ensures the composed map is injective. The universal quantification over fields aligns with the natural-language claim and the assumptions align with injectivity criteria. The insight that injectivity is preserved through composition with nonzero scaling factors is standard but important, and the claim embodies it exactly.
3. **CA proof attempt:**

K inst a b c d x y u v h1 h2 h3 h4

4. **Author certificate check:** `rejected`. Unsupported Lean identifiers: h4. Lean has not run. Use identifiers in verification_contract.proof_language; Mathlib is not installed. Use Lean core tactics and valid Lean 4 syntax, or submit no certificate.

5. **Formalizer:** We first introduce all variables and hypotheses into the context. Then, using the assumptions that a ≠ 0 and c ≠ 0, we establish that their product (a * c) is nonzero, which is needed to apply MathAILab.lemma0. Next, we assert the given equality of the composed affine functions. By applying MathAILab.lemma0 with the combined scaling factor (a * c), the combined offset (((a * c) * v) + (a * d)), and b, along with the variables x and y, we reduce the equality of triple-composed affine maps to the equality of a simpler affine map. The lemma then allows us to conclude that x = y, proving the required injectivity.

6. **Final certificate:**

```lean
intro K inst a b c d x y u v h1 h2 h3 h4
have h_mul_nonzero : (a * c) ≠ 0
have h_eq : (((a * c) * u) * x) + ((((a * c) * v) + (a * d)) + b) = (((a * c) * u) * y) + ((((a * c) * v) + (a * d)) + b)
apply MathAILab.lemma0 K inst (a * c) (((a * c) * v) + (a * d)) b x y
  assumption
  assumption
  apply h4
```

7. **Independent check:** `failed`; axiom audit not passed; compiled lemma reference `False`.

8. **Outcome:** Unresolved; diagnostics retained for the next bounded repair.

Check trace: full_plan: failed; bounded_search: failed; bounded_search: failed.

Checker diagnostic excerpt:

```text
{"caption":"","data":"unexpected token 'have'; expected ':=' or '|'","endPos":{"column":6,"line":15},"fileName":"Candidate.lean","isSilent":false,"keepFullRange":true,"kind":"[anonymous]","pos":{"column":34,"line":14},"severity":"error"}
{"caption":"","data":"Missing cases:\n","endPos":{"column":34,"line":14},"fileName":"Candidate.lean","isSilent":false,"keepFullRange":false,"kind":"[anonymous]","pos":{"column":7,"line":14},"severity":"error"}
{"caption":"","data":"unsolved goals\nK : Type\ninst : Lean.Grind.Field K\na b c d x y u v : K\nh1 : a ≠ 0\nh2 : c ≠ 0\nh3 : u ≠ 0\nh4 : a * c * u * x + (a * c * v + a * d + b) = a * c * u * y + (a * c * v + a * d + b)\nh_mul_nonzero : a * c ≠ 0\n⊢ x = y","endPos":{"column":34,"line":14},"fileName":"Candidate.lean","isSilent":false,"keepFullRange":false,"kind":"Tactic.unsolvedGoals","pos":{"column":58,"line":12},"severity":"error"}
{"caption":"","data":"'MathAILab.candidate' depends on axioms: [sorryAx]","endPos":{"column":6,"line":20},"fileName":"Candidate.lean","isSilent":false,"keepFullRange":false,"kind":"[anonymous]","pos":{"column":0,"line":20},"severity":"information"}
{"caption":"","data":"theorem MathAILab.candidate : MathAILab.ConjectureGoal :=\nfun K [Lean.Grind.Field K] a b c d x y u v h1 h2 h3 h4 =>\n  have h_mul_nonzero := nomatch ;\n  sorry","endPos":{"column":6,"line":21},"fileName":"Candidate.lean","isSilent":false,"keepFullRange":false,"kind":"[anonymous]","pos":{"column":0,"line":21},"severity":"information"}

```


### Loop 8 Injectivity of triple composition of affine maps under nonzero scaling factors

1. **Claim and assumptions:** frozen `9e4ababf4941398a`; no statement revision during this attempt.
2. **Earlier review:** The claim precisely formalizes the injectivity of a triple composition of affine maps over an arbitrary field. Since each individual affine map is of the form x ↦ a*x + b, with a nonzero for injectivity, the product of the three scaling factors (a * c * u) being nonzero ensures the composed map is injective. The universal quantification over fields aligns with the natural-language claim and the assumptions align with injectivity criteria. The insight that injectivity is preserved through composition with nonzero scaling factors is standard but important, and the claim embodies it exactly.
3. **CA proof attempt:**

K inst a b c d x y u v h1 h2 h3 h4

4. **Author certificate check:** `rejected`. Scalar argument count must match the supporting lemma's ordered variables.

5. **Formalizer:** Introduce all variables including the field instance. Using field properties and nonzero assumptions on a, c, and u, deduce that a * c and (a * c) * u are nonzero via grind. Then apply the known lemma MathAILab.lemma0 which establishes injectivity of single affine maps composed by scaling and shift, substituting scale by (a * c) * u and relevant offsets. This reduces the triple affine equation equality to the lemma's hypothesis, concluding x = y.

6. **Final certificate:**

```lean
No rendered certificate
```

7. **Independent check:** `rejected`; axiom audit not passed; compiled lemma reference `False`.

8. **Outcome:** Unresolved; diagnostics retained for the next bounded repair.

Checker diagnostic excerpt:

```text
Scalar argument count must match the supporting lemma's ordered variables.
```


### Loop 30 Injectivity of triple composition of affine maps under nonzero scaling factors

1. **Claim and assumptions:** frozen `9e4ababf4941398a`; no statement revision during this attempt.
2. **Earlier review:** The claim precisely formalizes the injectivity of a triple composition of affine maps over an arbitrary field. Since each individual affine map is of the form x ↦ a*x + b, with a nonzero for injectivity, the product of the three scaling factors (a * c * u) being nonzero ensures the composed map is injective. The universal quantification over fields aligns with the natural-language claim and the assumptions align with injectivity criteria. The insight that injectivity is preserved through composition with nonzero scaling factors is standard but important, and the claim embodies it exactly.
3. **CA proof attempt:**

intro K inst a b c d x y u v h1 h2 h3 h4
have hac_ne : a * c ≠ 0 := by grind
have hacu_ne : (a * c) * u ≠ 0 := by grind


4. **Author certificate check:** `rejected`. Scalar argument count must match the supporting lemma's ordered variables.

5. **Formalizer:** We first introduce all variables and hypotheses. Using field properties and the fact that a, c, and u are nonzero, we deduce that both a * c and (a * c) * u are nonzero. The given equality is then of the form of the affine map considered in MathAILab.lemma0 but with slope (a * c) * u and offset ((a * c) * v + a * d) + b. Applying MathAILab.lemma0 with these substitutions and supplying the nonzero condition (a * c) * u ≠ 0 along with the original hypotheses, we conclude that x = y, proving the injectivity statement.

6. **Final certificate:**

```lean
No rendered certificate
```

7. **Independent check:** `rejected`; axiom audit not passed; compiled lemma reference `False`.

8. **Outcome:** Unresolved; diagnostics retained for the next bounded repair.

Checker diagnostic excerpt:

```text
Lemma result names must be distinct simple local names.
```

## Run interventions and next steps

- This was an assisted development run, not a controlled comparison: the implementation and prompts changed between attempt batches. Engine source hashes and original requests are preserved in events.jsonl.
- The assistant reviewed and froze two statements, requested corrections to rejected drafts, and requested a focused extension after the general proposal batches repeated earlier claims. These are supervisory interventions, not autonomous CA decisions.
- Loop 1 verified the two-map injectivity claim through the formalizer and bounded tactic completion. The original author certificate did not pass. The stored proof introduces the hypotheses and uses grind.
- Loops 2-7 attempted the three-map follow-up with raw lemma calls. Structured applications were introduced for loops 8-13. Guidance about parameter matching, local scope and avoiding duplicate raw calls was strengthened from loop 14 onward. No target-specific substitution or completed follow-up proof was supplied by the assistant.
- Loop 25 was interrupted by a provider connection error. It consumed a reserved loop; the resumed run used only loops 26-30. There are 29 completed iteration records and 30 consumed loop slots.
- The main proof-search failures were incorrect slope/offset substitutions, references to facts before their introduction, and invalid structured result names or argument counts. Later attempts repeated interface errors despite feedback; more retries alone did not produce progress.
- Next priority: generate lemma-application schemas from the checked signature, with exact argument counts and validated local-name fields; expose each instantiated proof obligation separately so failed substitutions can be repaired locally.
- Next priority: detect repeated diagnostic/substitution patterns and reset the strategy or route to a stronger formalizer within the existing budget. Evaluate this on a fresh, fixed-protocol run rather than interpreting this development run as an ablation.
- Next priority: retain separate statement-encoding review and exact counterexample screening. The skeptic initially approved a mismatched encoding despite a rational counterexample, so its confidence cannot replace these gates.
- Validation: 36 focused discovery/guided/verification tests passed, followed by 9 discovery tests after the exact-cap stop-label correction. The dashboard was restarted and inspected with the generated-conjecture run.

## Usage and interpretation

Recorded input tokens: 292,673. Output tokens: 24,512. Missing usage records: 1.

A verified result means Lean checked the frozen formal statement and allowed axioms. It does not certify novelty, usefulness, or all accompanying prose. A compiled lemma reference demonstrates formal reuse, not that the lemma was mathematically indispensable or caused better performance.

The elementary topic and restricted statement language make this an initial workflow demonstration with live models. Open-ended theorem generation, arbitrary Lean declarations, mathematical-library retrieval, and hidden-q research remain outside this experiment.

## Audit files

- [Session state and candidate provenance](discovery-state.json)
- [Run summary](summary.json)
- [Original requests and responses](events.jsonl)
- [All proof iterations](iterations.jsonl)
