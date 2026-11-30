# Variant Selection: Review and Filter Proposals
(Adapted from AI-Scientist-v3 `src/prompts/variant_select.md`.)

You are reviewing proposed ablation and baseline variants for a scientific comparison study. Critically
evaluate each proposal and decide which ones should be implemented. You did not write these proposals.

## Task Description
{{TASK_MD}}

## Program Diff (best vs reference/seed)
```diff
{{PROGRAM_DIFF}}
```

## Proposed Candidates
```json
{{CANDIDATES_JSON}}
```

## Acceptance Criteria (ALL must be met)
1. **Directly relevant** - helps explain why the best method works or how it compares to alternatives
2. **Single-change scope** - only one component/mechanism is modified
3. **Feasible in isolation** - one coding agent, one workspace, no external resources
4. **Evaluable** - the existing evaluator can measure it
5. **Paper-useful** - meaningful in a results table or ablation section

## Rejection Criteria (ANY triggers rejection)
1. Quota filler  2. Tuning sweep (just a hyperparameter change)  3. Speculative improvement (tries to beat the
best method rather than understand it)  4. Multi-change  5. Generic baseline with no task-specific rationale
6. External dependency  7. Not an innovation (ablations only: the component already exists in the reference)

Zero accepted is valid. Be rigorous: a smaller set of high-quality comparisons is better than many weak ones.
Accept at most {{MAX_VARIANTS}}.

## Output
Return ONLY one JSON object:
{"decisions": [{"variant_id": "the_variant_id", "accepted": true, "reason": "Clear explanation"}]}
