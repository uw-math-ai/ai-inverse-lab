# Mathematical research run

Run: `20261207T041301-multi-01aeccf0c6`
Mode: **multi** · Backend: **openrouter**
Status: **failed** · Stop reason: stage_error

> Lean certification applies only to the fixed formal target. Agent prose and simulator evidence require separate review.

## Benchmark

Establish the main error bound from the observed data, applying the previously proved reconstruction result and summed midpoint bound.

## Agent evaluation by iteration

Scores use separate proof and skeptic rubrics. Provisional findings are not established progress. Lean does not validate a skeptic's diagnosis.

| Iteration | Role | Score | Evidence | Change | Tokens | Seconds |
| --- | --- | ---: | --- | --- | ---: | ---: |
| 1 | CA | 1 | provisional | baseline | 43650 | 108.602 |
| 1 | SA | 0 | call_status | baseline | 34081 | 12.371 |

## Usage

```json
{
  "input_tokens": 67195,
  "output_tokens": 10536,
  "total_tokens": 77731,
  "metadata_missing_calls": 0
}
```

Prompts, raw model responses, simulator results, and errors are in `events.jsonl`. Iteration snapshots are in `iterations.jsonl`. Self-contained agent training records are in `agent_evaluations.jsonl`. Independent reviews are stored separately.
