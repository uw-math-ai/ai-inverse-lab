# OpenRouter live smoke test and local recheck

Run: `20261130T083754-multi-f8b4bb95ad`.

## Executed workflow

| Stage | Result |
| --- | --- |
| CA ? OpenRouter `openai/gpt-5.1` | Scoped candidate, finite-horizon lemma attempt, one numerical request |
| SA ? same model | Six in-scope objections; no demand to handle general non-peeling B |
| Verification adviser ? same model | Main theorem unverified; recommends proving the midpoint squared-error inequality next |
| Simulator | One completed paper8 first-passage calculation, q=0, h=1, maximum step 9 |
| Main Lean target | No certificate submitted; remains inconclusive |
| Component Lean check during run | Failed because host and model both supplied the opening `by` |
| Local recheck after wrapper fix | The identical submitted `q-forcing-horizon` proof passed Lean and the axiom audit |

One iteration completed, three model calls, 66,470 total tokens reported by the provider. The run stopped at its one-iteration limit. Its original score remains **1/3, provisional**. The recheck used no model calls and does not change the historical result. The finite simulation is not a theorem proof. The arithmetic lemma is a previously known component, not a new graph theorem.

## What this establishes

OpenRouter can execute all three roles with the actual project packet. In this iteration the critic obeyed the narrowed scope. The full target is executable, but the CA did not attempt its certificate. One iteration cannot establish a model success rate or demonstrate live stagnation stopping; the latter is covered by local regression tests.

## Next mathematical obligation

The verification adviser proposes the ordered-field midpoint bound `(t-(a+b)/2)^2 <= ((b-a)/2)^2` for `a <= t <= b`, using the identity that the difference is `(b-t)*(t-a) >= 0`. The renewal identity and moment-propagation invariant remain larger open proof obligations. No further research iterations were launched.

## Evidence

- [Original run report](report.md)
- [Original iteration records](iterations.jsonl)
- [Local Lean recheck and source](execution-audit.json)
