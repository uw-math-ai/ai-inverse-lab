# Live repair comparison

Model: **gpt-4.1** for both CA and formalizer.

Three failure contexts for the same frozen three-map theorem, paired feedback conditions. Same model, typed schemas, frozen target, supporting lemma, max five loops and ten requests per arm. Alternating order. No target proof supplied. Not a cross-problem success-rate estimate.

The raw-feedback control retains the typed application schema and repair-intent fields. The treatment adds compact role-specific feedback, failed-substitution memory, strategy resets, bounded obligation probes and failed-plan caching. This tests that package, not each component separately.

| Source failure | Condition | Status | Loops | Requests | Theorem verified | Checked reuse | CA checked reuse | First reuse success | Details |
| ---: | --- | --- | ---: | ---: | --- | --- | --- | --- | --- |
| 2 | raw_feedback | completed | 4 | 7 | True | True | True | 4 | [Run report](conjecture-93cd8677f857/report.md) |
| 2 | repair_controller | completed | 5 | 10 | False | False | False | None | [Run report](conjecture-0a8308e5b671/report.md) |
| 13 | repair_controller | completed | 5 | 10 | True | False | False | None | [Run report](conjecture-1e2b017aed5e/report.md) |
| 13 | raw_feedback | completed | 5 | 10 | False | False | False | None | [Run report](conjecture-efde37c2b7b3/report.md) |
| 30 | raw_feedback | completed | 5 | 10 | False | False | False | None | [Run report](conjecture-2fe10b3f90db/report.md) |
| 30 | repair_controller | completed | 5 | 10 | True | False | False | None | [Run report](conjecture-30d86a2d271a/report.md) |

Total proof loops: **29/30**. Model requests: **57/60**, excluding model access checks.

## Interpretation

- raw_feedback: 1/3 arms verified the theorem; 1/3 achieved checked reuse; 1 had a successful author reuse certificate (possibly bounded tactic completion).
- repair_controller: 2/3 arms verified the theorem; 0/3 achieved checked reuse; 0 had a successful author reuse certificate (possibly bounded tactic completion).

## Model access

GPT-5 was requested and tested first. The API returned HTTP 404 requiring organization verification, so no GPT-5 proof experiment ran. Full GPT-4.1 passed the access check and was used for both conditions; the previous development run used GPT-4.1-mini. Access checks consisted of one rejected GPT-5 request and one successful GPT-4.1 request (205 tokens), separate from the experiment budget. Verify the organization at https://platform.openai.com/settings/organization/general before retrying GPT-5.

## Findings and next step

- The primary checked-reuse objective was achieved in 1/3 raw-feedback arms and 0/3 controller arms. This pilot does not demonstrate an improvement in reuse from the controller.
- The controller verified the target in 2/3 arms, compared with 1/3 raw-feedback arms. In both controller successes the compiled term omitted the supporting lemma, so they do not count as checked reuse. These are observations on repeated contexts for one theorem, not a general success-rate estimate.
- The successful raw-feedback arm produced an author certificate on loop 4. It instantiated the parent theorem using the product of three slopes, the combined offset, and an identity inner map. Lean checked the target and the printed proof referenced the parent theorem.
- Controller traces contain verified algebraic hypothesis probes alongside failed full proofs. The recurring remaining issues include unavailable local names and placement of applications before the needed facts are in scope. Verified consequences do not imply valid local proof references.
- Next engineering priority: make lemma applications scope-aware and validate local references at the insertion point. Then treat a verified target with missing compiled reuse as an explicit reuse-repair state, rather than ordinary proof failure. A new paired experiment should test that change without modifying this completed protocol.
- Keep the protocol fixed during each experiment. The results here are retained, including failures; no successful theorem proof was supplied by the assistant during the live comparison.

These are three repeated contexts for one elementary theorem, selected from development failures. They are not independent new theorems or a statistically reliable general success-rate estimate. Both arms use the same stronger model, so any paired difference is not due to upgrading only one arm. Comparison with the earlier mini-model run remains confounded by interface and protocol changes.

A proof may succeed on the first new attempt using the supplied historical feedback. That demonstrates recovery from that supplied failure, not learning across multiple new iterations. Compiled reuse does not establish that the lemma was necessary. Failed experiments and provider errors remain in the denominator.

## Evidence

- [Protocol](experiment.json)
- [Machine-readable results](results.json)
