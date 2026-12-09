# Mathematical research run

Run: `20261130T012759-single-968704c727`
Mode: **single** · Backend: **openai**
Status: **failed** · Stop reason: stage_error

> Lean certification applies only to the fixed formal target. Agent prose and simulator evidence require separate review.

## Benchmark

Over a field K, if a≠0, c≠0 and a*(b*x+c)=a*(b*y+c), prove b=0 or x=y. Repair the supplied argument without adding b≠0.

## Agent evaluation by iteration

Scores use separate proof and skeptic rubrics. Provisional findings are not established progress. Lean does not validate a skeptic's diagnosis.

| Iteration | Role | Score | Evidence | Change | Tokens | Seconds |
| --- | --- | ---: | --- | --- | ---: | ---: |
| 1 | CA | unscored | call_status | baseline | unknown | 1.004 |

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
