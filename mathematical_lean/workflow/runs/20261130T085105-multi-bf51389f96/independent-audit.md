# Twenty-iteration-cap OpenRouter campaign

Run: `20261130T085105-multi-bf51389f96`.

## Result

The campaign used **6 of 20 iteration slots**: **5 complete CA/SA/verification-agent cycles** and one truncated CA repair. It stopped automatically for `stagnation_no_verified_progress`; the remaining slots were not spent. Elapsed wall time including the paused repair: approximately 18.9 minutes.

- Model: `openai/gpt-5.1` through OpenRouter for all three roles, medium reasoning.
- Actual model calls: **16** (cap 60); all are retained, including the truncated response.
- Tokens: **315,608 input**, **81,849 output**, **397,457 total**.
- Numerical probes: **1 executed** (cap 40). This was a forward first-passage calculation, not a reconstruction theorem test.
- New Lean-verified components: **0**. Main theorem certificates submitted: **0**.
- Original final score: **1/3, provisional**. This score does not mean that one third of the theorem was proved.

## Representative workflow by iteration

| Iteration | CA action | SA / verification advice | Actual software result | Controller |
| --- | --- | --- | --- | --- |
| 1 | Proposed a midpoint-bound proof and one numerical probe | Reviewed the local lemma and remaining graph obligations | Probe completed; proof rejected because it contained comments | Repair |
| 2 | Attempted to repair the lemma | No SA or VA call: CA output was truncated | Reached the 16,000-output-token cap; stalled at the mandatory simulator array | Failed slot retained; campaign resumed at slot 3 |
| 3 | Removed comments; omitted an unnecessary simulation | Both roles completed their reviews | Still rejected: apostrophes in local names were outside the proof gate | Repair |
| 4 | Removed apostrophes and expanded nonnegativity steps | Both roles completed their reviews | Still rejected: `using` is absent from the current syntax allowlist | Fresh strategy requested |
| 5 | Replaced `simpa ... using` with rewrite/exact steps | Both roles completed their reviews | Reached Lean; failed on indentation (`unexpected token have`) | First attempt after reset |
| 6 | Changed the final algebraic step but retained the indentation defect | Both roles completed their reviews | Lean again rejected the proof | Stop after the second unsuccessful attempt following reset |

## What worked and what did not

All completed iterations contain CA, SA and verification-agent records. Two scope-extension remarks were retained for audit and excluded from repair blockers; the active obligations stayed within the fixed zero-forcing/exact-data scope. The controller stopped spending iterations after the bounded reset failed. No failed or incomplete certificate was called verified.

The system is not yet reliable at converting these mathematical arguments into Lean proofs. Several attempts were spent on avoidable syntax/interface friction. The author repaired comments, names and a tactic keyword, but failed to repair the indentation identified by Lean. A working API connection and complete agent loop did not imply productive theorem development.

## Changes during this campaign

- Before launch, registered the exact pointwise midpoint-error statement as a supporting target. The main hidden-q theorem and assumptions were unchanged; no proof of the new lemma was supplied to the agents.
- After the truncated response, made simulations optional for algebra-only scoped repairs. Submitted simulations still undergo the original typed validation. Retained the 16,000-token call cap and used a concise-response prompt; no larger output budget was ultimately needed.
- Fixed resume accounting so truncated responses remain invalid outputs and their calls, iterations, elapsed time and tokens remain charged. Thirteen focused regression tests passed.
- Continued the same campaign at iteration 3 without resetting its 20-slot/60-call budget. All original events and completed iteration records were retained.

## Separate local diagnostic after stopping

Correcting only the indentation of the iteration-5 proof gets past the syntax error, but Lean still rejects it. The remaining failure is substantive proof construction: `grind` does not establish `0 <= (b-t)*(t-a)` from the nonnegativity of the two factors in this context. The diagnostic also reports an `IntCast K` instance-canonicalization issue. This is a limitation of the submitted proof, not a counterexample to the midpoint inequality. No extra model calls were made, no proof was accepted, and the original scores were unchanged.

## Recommended next step

Before another long campaign, improve the formalization step: validate permitted syntax and render consistent indentation before spending SA/VA calls; supply checked Lean-core lemma signatures for ordered multiplication; return the first unresolved Lean subgoal directly to the next CA repair. Require the midpoint lemma to pass before measuring progress on the larger renewal and forcing arguments.

## Evidence

- [Original full run report](report.md)
- [Original iteration records](iterations.jsonl)
- [Model calls and execution events](events.jsonl)
- [Saved summary and token accounting](summary.json)
- [Post-run indentation diagnostic](execution-audit.json)
