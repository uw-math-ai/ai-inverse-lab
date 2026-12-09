# Proof-interface fixes and validation

## Outcome

The live model's **first attempt at the midpoint squared-error lemma passed Lean and its axiom audit** with the revised interface. This is a supporting result. **The full hidden-q reconstruction theorem is still unproved.**

## Implemented changes

- Support ordinary comments, apostrophes in local names, and `simpa ... using` through the same bounded proof gate.
- Preserve raw submissions and record comment removal, optional outer-`by` removal and the specific indentation normalization.
- Accept structured proof steps, render sibling/child indentation consistently, and reject malformed plans before Lean.
- Supply the checked Lean-core signature of `Lean.Grind.OrderedRing.mul_nonneg`; no reference solution is included in agent packets.
- Give repairs the exact failed tactic, proof line, local context, enclosing obligation and applicable checked lemma signature.
- Run Lean before SA/VA in the scoped workflow. Pure interface failures return directly to CA repair; otherwise both reviewers receive actual checking evidence.
- Label checker-informed adviser responses as advice, not blind predictions. Show the actual execution order, diagnostics and deferred-review reason in the dashboard.

## Local validation

**103 distinct focused and compatibility tests passed.** They cover accepted syntax, nested comments, proof holes, command injection, forged receipts, future fact references, false applications, structured rendering, saved proof attribution, early review routing and older workflows.

The five submitted proofs from the earlier campaign were replayed without changing their mathematical text. All five now reach Lean instead of getting stuck on the earlier syntax restrictions or indentation. They remain unverified at the missing nonnegative-product argument. The replay checks the exact same midpoint theorem specification.

Separately, replacing that one failing `grind` step in iteration 5 with an explicit application of the supplied multiplication lemma produces a verified proof. This local developer repair is distinct from the live model's independently submitted proof.

## Bounded live integration check

Run: `20261130T094211-multi-8d24c34bed`. Model: `openai/gpt-5.1` through OpenRouter; limit: two iterations.

- Iteration 1: CA submitted a raw Lean proof with comments and an outer `by`. The interface normalized the formatting; Lean verified the midpoint lemma. The proof explicitly applied `Lean.Grind.OrderedRing.mul_nonneg`. SA and VA then received and reviewed that evidence.
- Iteration 2: CA moved on to the remaining graph argument without submitting another certificate. The SA request failed through OpenRouter, so this iteration did not complete.
- Calls attempted: **5**. Completed iterations: **1**. Verified supporting lemmas retained: **1**. Numerical probes: **0** (this was a proof-interface check).
- Run status remains **failed / stage_error**, accurately reflecting the provider failure. Its original score remains **1/3, provisional** for the unproved full target. No additional retry was launched.

This is evidence that the particular proof-interface failures have been fixed, not a measured general model success rate. Renewal, moment propagation, summing the pointwise error bounds and the complete graph certificate remain open.

## Evidence

- [Live Lean-checked midpoint component](midpoint-component.lean)
- [Replay and repair audit, including compiler output](execution-audit.json)
- [Original live run report](report.md)
- [Original iteration records](iterations.jsonl)
- [Full live event log](events.jsonl)
