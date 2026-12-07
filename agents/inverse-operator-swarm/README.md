# Inverse Operator Swarm (V4)

Eight AI labs compete to solve the lab's graph inverse problem: given a graph and first-passage counts between a few observed vertices, recover the hidden vertex weights μ (Gao, Li & Yang, arXiv:2603.20710). Each lab writes methods as code. Every method is trained in an isolated job, compared with a strong exact-model solver on hard cases, and only the best few are scored, once, on a sealed test set.

## Run it

| Step | Input | Cost |
|---|---|---|
| 1. Check the platform and GPU | [`inputs/1-smoke-free.json`](inputs/1-smoke-free.json) | none |
| 2. Check model calls with 3 labs | [`inputs/2-smoke-live.json`](inputs/2-smoke-live.json) | at most $10 |
| 3. The 8-lab pilot, up to 23.5 h | [`inputs/3-pilot.json`](inputs/3-pilot.json) | at most $1,000 |

At launch, choose **doppio** as the server and tick **americano** under Subagents, because learned operators train on its GPUs. Steps 2 and 3 need a model connection. To run the orchestrator and critic on another account, tick that account and put its alias in `lead_connection`.

`max_usd` is a hard cap at list price. Each call first reserves its worst-case cost and is refused if that could pass the cap. On a subscription, the figure is a list-price equivalent, not a bill.

## How it works

1. **Benchmark.** Hard cases are ones where the exact-model fit does badly, but would do well with 100 times more walks. They are scored on fresh noise, so the baseline is not punished for bad luck.
2. **Labs.** A direct operator, B learned start + exact physics, C posterior methods, D neural correction, E structure first, F algorithm search, G transfer, H wild card. Each starts from a working method in [`starters/`](starters/).
3. **Screening, then validation.** Every idea gets 5 minutes of training. The best quarter get 20 minutes, fresh validation cases and four stress tests: fewer walks, noisy μ on B, an unseen graph family, larger graphs.
4. **Steering.** Effort moves to labs that keep improving. An orchestrator adjusts this every 12 ideas. An adversary adds problem types the best method gets wrong.
5. **Gate.** After 12 hours the run stops if nothing has beaten the baseline in accuracy or speed. Set `gate` to false to keep going.
6. **Sealed test.** Three finalists are retrained from scratch and scored once. A critic reviews the conclusions.

Model-written code runs only in jobs with no network, no account and no answers. The parent does all the scoring.

## Outputs

`report.md`, `result.json`, `best_method.py`, `best_model.pkl`, and `state.json` with every method tried. If the plan runs low, the run saves its state and stops. To continue, save the outputs as a shared dataset and start a new run with `resume_dataset` set to its name.

## What to expect

On 400 ordinary cases, the exact-model baseline had a mean error of 0.089 and a near-exact Bayesian answer 0.082. No method can do much better than that Bayesian answer, so the accuracy left to win is small. It takes about 20 s per case, so the larger prize is reaching its accuracy in milliseconds. Each report measures this ceiling again on its own test cases.

Not included: the Lean theory bridge, PDE problems, foundation-model pretraining and literature checks from the full V4 proposal.

## Develop

`python tests/test_swarm.py` runs offline in about a minute (NumPy, SciPy, scikit-learn). The CPU jobs use [`inverse-operator-swarm-worker`](../inverse-operator-swarm-worker/README.md), so publish both folders together.
