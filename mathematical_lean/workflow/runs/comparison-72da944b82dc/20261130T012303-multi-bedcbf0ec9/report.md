# Mathematical research run

Run: `20261130T012303-multi-bedcbf0ec9`
Mode: **multi** · Backend: **openai**
Status: **failed** · Stop reason: stage_error

> Lean certification applies only to the fixed formal target. Agent prose and simulator evidence require separate review.

## Benchmark

Refute injectivity of observing only x+y: over any field K construct x,y,u,v with x+y=u+v and x≠u.

## Agent evaluation by iteration

Scores use separate proof and skeptic rubrics. Provisional findings are not established progress. Lean does not validate a skeptic's diagnosis.

| Iteration | Role | Score | Evidence | Change | Tokens | Seconds |
| --- | --- | ---: | --- | --- | ---: | ---: |
| 1 | CA | unscored | call_status | baseline | unknown | 51.687 |

## Usage

```json
{
  "input_tokens": 0,
  "output_tokens": 0,
  "total_tokens": 0,
  "metadata_missing_calls": 1
}
```

Prompts, raw model responses, simulator results, and errors are in `events.jsonl`. Iteration snapshots are in `iterations.jsonl`. Self-contained agent training records are in `agent_evaluations.jsonl`. Independent reviews are stored separately.
