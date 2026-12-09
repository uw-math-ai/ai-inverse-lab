# Mathematical research run

Run: `20261209T024203-multi-d6bb3e3caf`
Mode: **multi** · Backend: **openrouter**
Status: **failed** · Stop reason: stage_error

> Lean certification applies only to the fixed formal target. Agent prose and simulator evidence require separate review.

## Benchmark

Prove the renewal convolution: the ordinary moment of order n+1 is the sum of first-hit masses at positive times times ordinary return moments. The zero ordinary moment is a delta, while firstHit at zero is zero.

## Agent evaluation by iteration

Scores use separate proof and skeptic rubrics. Provisional findings are not established progress. Lean does not validate a skeptic's diagnosis.

| Iteration | Role | Score | Evidence | Change | Tokens | Seconds |
| --- | --- | ---: | --- | --- | ---: | ---: |
| 1 | CA | 0 | call_status | baseline | 46065 | 310.595 |

## Usage

```json
{
  "input_tokens": 30065,
  "output_tokens": 16000,
  "total_tokens": 46065,
  "metadata_missing_calls": 0
}
```

Prompts, raw model responses, simulator results, and errors are in `events.jsonl`. Iteration snapshots are in `iterations.jsonl`. Self-contained agent training records are in `agent_evaluations.jsonl`. Independent reviews are stored separately.
