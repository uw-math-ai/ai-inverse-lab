# ML research harness V3 (orchestrator and critic at tier astra, other agents at sol)

This agent runs the lab's **V3 study-centred research harness** (`mlharness`, pipeline `v3`, from
`ML Agent Building/Automated ML Research Harness`; see `Version Builds/v3/V3_ARCHITECTURE.md`) on the
Research Agent Workplace. The `mlharness/` folder is a copy of the harness package. It has a handful of
small platform patches, listed below, and is otherwise unchanged. The runtime image supplies NumPy, SciPy,
scikit-learn and PyYAML.

A V3 research program works like this:

- An **orchestrator** decomposes the research questions and spawns **researchers**.
- Researchers register **studies** with matched arms, typed claims and diagnostics. They can commission
  bounded **specialists** for coding, analysis and retrieval, including TheoremSearch literature queries.
- An independent **critic** reviews each study and the final synthesis. Its blocking objections downgrade
  claims.
- Every arm passes the implementation gate and runs in an isolated subprocess.
- Each claim gets a verdict from paired-bootstrap evidence: supported, contradicted, inconclusive or
  untestable.
- The best executed arm, or an ensemble, is exported and certified with repeat, reload and partition checks.
  Only then is it evaluated **once** on the held-out split.
- `report.md` is built from the persisted evidence bundle.

This agent is CPU only. [`ml-research-v3-gpu`](../ml-research-v3-gpu/README.md) is the same agent with
PyTorch experiments sent to GPU subagents on americano.

## Tier policy: orchestrator and critic at astra, other roles at sol

In the V3 ablation, each role used its own model:

- orchestrator: Fable 5.1
- researcher and critic: Opus 5.5
- specialist: Sonnet 5.5
- every `<role>_escalated` variant: Fable 5.1 at high effort

On the platform a run has one connection. This agent uses two plan tiers:

| Roles | Tier | How |
|---|---|---|
| `orchestrator`, `orchestrator_escalated`, `critic`, `critic_escalated` | `astra` | Each call is a short **astra subagent** (`swarm.spawn(..., connection="auto", tier="astra")`), which runs [`astra_call.py`](astra_call.py) on an approved astra plan. |
| `researcher`, `specialist` and their `_escalated` variants | `sol` | The run's own connection. |

- The manifest sets `"tier": "sol"` and `"swarm": {"max_children": 2, "max_total": 200}`. The run's own
  connection must be on tier `sol`. On any other tier the agent refuses before making a model call and
  exits with code 3.
- **At launch, tick an astra account under Subagents.** If none is approved, the first astra spawn is
  rejected. Routing then switches off, and the orchestrator and critic use the sol connection for the rest
  of the run, which the run logs. If an astra call fails (an error in the subagent, an unreadable reply or a
  timeout), that call is retried once on sol. After 3 failures in a row, astra routing switches off.
- The `lead_tier` input set to `sol` keeps every role on the sol connection, as in the earlier all-sol
  runs (and their ablation numbers). `astra_connection` names a specific astra account instead of `auto`.
- In `program.roles`, `{"backend": "none"}` still switches a role off, as in the no-critic ablation. A role
  that is switched off is never sent to astra. Per-role model or effort settings are ignored, and the run
  logs a note under `platform_notes`.
- Every model call recorded in `evidence_bundle.json → role_events` carries the `plan_tier` it **actually**
  ran at. Astra calls also carry `subagent` (the child ID). A lead call that fell back carries
  `plan_tier: "sol"` and `astra_fallback` (the reason).
- The astra subagent reports its tokens to the astra plan. The parent reports only its own sol calls.

**What `result.json` reports about the routing:**

- `tier_policy`: the planned tier of each role (`astra`, `sol`, `off`, or `offline` with `llm: none`) and
  the astra account used.
- `role_calls_by_tier`: for each role, the number of calls that ran at each plan tier, e.g.
  `{"critic": {"astra": 3}, "researcher": {"sol": 4}}`.
- `tier_routing`: every lead-role call (`dispatches`: call number, role, child ID, status, seconds, server,
  route `astra_subagent` or `sol_fallback`, plan tier, model, fallback reason), the totals by route, and
  whether routing was switched off and why.

`run.log` ends with the same summary: calls per role and tier, then the astra calls by route.

## Researching an autodata instance (`autodata` input)

The [`autodata-inverse-llm`](../autodata-inverse-llm/README.md) agent makes inverse-problem instances (vertex
centrality μ from first-passage times on an observed set B) that are verified hard for a weak solver and
solvable for a strong one. With the `autodata` input, this agent connects to it:

1. Before the program starts, it spawns `autodata-inverse-llm` (or the free `autodata-inverse`) as a
   **subagent**, with `autodata.inputs` passed through unchanged as that agent's own inputs. Anything that
   agent's form accepts can be set here, with no code change: scenarios, rounds, gates, solvers, limits,
   strategy, custom scenarios.
2. It waits for the subagent and reads the accepted instances from its `dataset.jsonl`.
3. It picks one instance: `autodata.item_id`, or else the one with the largest strong-minus-weak score gap.
4. It turns that instance into the simulator
   [`examples/autodata_fpt_simulator.py`](examples/autodata_fpt_simulator.py): the same graph W, set B,
   killing q, dt, horizon T and N walks per pair.

The V3 program then learns the inverse map r′ → μ on the unobserved vertices for that configuration, with
the exact forward operator available as `context.forward`. The default preset becomes `autodata_fpt`
([`specs/autodata_fpt.yaml`](specs/autodata_fpt.yaml)), and `spec` / `spec_yaml` merge over it as usual.

| `autodata` field | Default | Meaning |
|---|---|---|
| `agent` | `autodata-inverse-llm` | `autodata-inverse-llm`: a model proposes the instances. `autodata-inverse`: the free rule-based challenger, with no model calls. |
| `inputs` | `{"scenario_ids": ["paper9_grid"], "max_rounds": 8}` | The autodata agent's own inputs, in `mode` `run`. |
| `connection` | `auto` | The account for the LLM subagent. `auto` lets the router pick an approved **sol** plan. |
| `server` | this run's server | The server for the subagent. |
| `time_budget_seconds` | 1800 | The subagent's time budget (120–7200). It is also capped at half of this run's time, and it counts against this run's wall budget. |
| `item` | none | One `dataset.jsonl` line from an earlier autodata run. It skips the subagent. It needs `arrays` W, mu_true, B, q, dt, T and N; `counts` and `r_exact` may be dropped to keep the input small. |
| `item_id` | largest gap | The accepted item to use. |
| `spread` | 2 | Each sample draws μ on the unobserved vertices uniformly within this factor of the instance's μ, above the floor that keeps the kernel stochastic. |
| `noise` | `multinomial` | `multinomial`: r′ = counts / N, as in autodata. `exact`: noise-free r. |

Sample inputs:

- [`inputs/autodata-llm.json`](inputs/autodata-llm.json): the LLM challenger with V3 on the platform
  connection;
- [`inputs/autodata-free-offline.json`](inputs/autodata-free-offline.json): no model calls anywhere.

**At launch, for the LLM agent, tick a sol account under Subagents** (or name one in
`autodata.connection`). Without one, the spawn is rejected and the run stops with
`status: autodata_failed`. It never silently falls back to another simulator. The subagent reports its
model usage to its own plan.

Outputs added: `autodata_report.md`, `autodata_result.json`, `autodata_rounds.jsonl` and
`autodata_dataset.jsonl` (if under 5 MB) from the subagent; `autodata_item.json`, the chosen instance; and
`result.json → autodata`, which records the child's status, item, scores, features and targets.

The simulator reproduces `agents/shared/autodata_core/forward.py` to about 1e-16. It computes each row
bit-identically whatever batch the row is in, which the export certificate's partition check needs. The
feature count is T·|B|², so `run.py` scales the data splits down when they would exceed 6 million feature
values.

## Inputs (all optional)

| Field | Default | Meaning |
|---|---|---|
| `preset` | `v3_example` | `v3_example`: [`specs/v3_example.yaml`](specs/v3_example.yaml), the registered ridge study.<br>`heat_v3_smoke`: the ablation's small live check.<br>`heat_v3_ablation`: the V3 ablation benchmark, arm `v3_full`: data seed 5, 3000/750/750 split, 760 worker-seconds, 120 s per experiment, 6 workers, TheoremSearch on.<br>`heat_v3_ablation_offline`: the same benchmark, arm `v3_offline`. |
| `llm` | `platform` with a connection, else `none` | `platform`: researchers and specialists call the run's connection at tier sol, and the orchestrator and critic call astra subagents. Model charges apply. It needs a connection; without one the run exits 2.<br>`none`: the V3 offline policy, with no model calls and no connection needed. |
| `lead_tier` | `astra` | `astra`: orchestrator and critic calls run on astra subagents.<br>`sol`: every role uses the run's sol connection. |
| `astra_connection` | `auto` | The account alias for the astra subagents. `auto` lets the router pick an approved astra plan. |
| `spec` / `spec_yaml` | none | V3 spec fields with the same layout as `specs/*.yaml`, as an object or as YAML text. They are deep-merged over the preset; a `simulator` given here replaces the preset's. |
| `time_budget_seconds` | spec `budget.wall_seconds` | Upper bound on wall time. It is always capped below the 4 h run timeout. |
| `memory_records` | none | Lines of an earlier run's `memory.jsonl`, to seed research memory. |
| `method_packages` | none | Lines of an earlier run's `method_packages.jsonl`, usable as `method_package` arms. |
| `autodata` | none | Research an instance made by the autodata agents. See the section above. |

Sample inputs are in [`inputs/`](inputs/):

- `v3-example-offline.json`: the offline example, with no model calls;
- `heat-smoke-platform.json`: the smoke check;
- `heat-ablation-full.json`: the `v3_full` arm;
- `heat-ablation-no-critic.json`, `heat-ablation-no-forward.json`, `heat-ablation-no-literature.json`: the
  other ablation arms, expressed as spec overrides;
- `gpu-torch-study-offline.json`: a registered torch-versus-ridge study, for the GPU variant.

For example:

```json
{"preset": "heat_v3_ablation", "llm": "platform", "spec": {"program": {"roles": {"critic": {"backend": "none"}, "critic_escalated": {"backend": "none"}}}}}
```

The platform applies the following to every spec:

- `pipeline` must be `v3`.
- `hardware.remote` (SSH to AMATH) is removed. Choose the server at launch instead.
- `hardware.gpus` is set to 0, because the agent itself runs on a CPU server.
- `hardware.workers` is capped at the server's CPUs and at 6. Each runner process needs about 150 MiB, and
  a job's memory is capped at 2,048 MiB. `auto` keeps the harness's own rule, under the same cap.
- `evaluation.exposure_registry` and `memory.path` are replaced by paths in the run's state directory.
- `literature` is left as the spec sets it. The job has internet access, so TheoremSearch
  (`api.theoremsearch.com`) works through the platform's egress proxy.

Simulators are the harness's own: `python` with
[`examples/heat_diffusion_simulator.py`](examples/heat_diffusion_simulator.py), `graph_fpt`, `friedman`,
`regression` and `classification`. Library methods are the harness's scikit-learn set. `torch_mlp` is only
offered in the GPU variant.

## Outputs

| File | Contents |
|---|---|
| `report.md` | Factual V3 report: the exported method, its certificate, the studies and claim verdicts, critic objections, contract, costs and limits. |
| `result.json` | Summary: status, stop reason, final metrics, study verdicts, role calls and tokens, `tier_policy`, `role_calls_by_tier`, `tier_routing` (every orchestrator/critic call and the tier it ran at), `platform_notes`, `literature`, and `gpu_subagents` in the GPU variant. |
| `evidence_bundle.json` | The canonical scientific record: program, studies, arm results, agents, role events, protocol and final result. |
| `research_trace_v3.json`, `program_evaluation.json` | Program decisions; descriptive program metrics. |
| `artifacts.jsonl`, `harness.log`, `spec.json`, `status.json`, `v3_result.json`, `v3_final.json` | Provenance ledger, log, compiled spec, status, result, and final selection. |
| `model.pkl`, `manifest.json`, `model_card.md`, `test_pred.npy`, `member*.py`, `simulator_*.py` | The exported model and everything needed to reload it. |
| `memory.jsonl`, `method_packages.jsonl` | Research memory and executable method packages, which can be passed back in as inputs. |

To load the exported model:

```python
import sys; sys.path.insert(0, "agents/ml-research-v3")
from mlharness.export import load_model
model = load_model("model.pkl")      # keep manifest.json and member*.py next to it
```

A `torch_mlp` export from the GPU variant also needs PyTorch to load. The model is stored on the CPU.

If the output would exceed 45 MiB, `artifacts.jsonl` is copied last and is the file that gets dropped. Full
LLM-driven ablation runs used about 17 MB of ledger.

## Platform settings and cost

- **Connection:** optional. It is needed for `llm: platform`, but not for `llm: none`. Supported providers:
  - `claude`: Claude Code CLI, no tools.
  - `codex`: Codex CLI, read-only, no shell.
  - `openrouter`
  - `openai`

  Each is invoked as in section 5 of `agents/instructions.md`. The model is the connection's
  (`AGENT_MODEL`); otherwise the provider's default is used.
- **Network:** `internet`. It is used for model calls and TheoremSearch queries. The experiments run
  in the harness's sandbox, which blocks network modules in agent-written code.
- **Tier:** `sol` for the run's connection (researchers and specialists), and `astra` for the orchestrator
  and critic through subagents. Tick an astra account under **Subagents** at launch.
- **Charges:** with `llm: platform`, yes. There is roughly one call per orchestrator action, researcher
  turn, critic review and specialist task. The total is capped by `budget.llm_calls`; the ablation preset
  allows up to 80. Orchestrator and critic calls are charged to the astra plan, and the rest to the sol plan.
  Each astra call also starts one short subagent container. Tokens, including prompt-cache tokens, and
  reported cost go to the platform through `agents/shared/platform_usage.py`, by each run for its own plan. With `llm: none` there are no model calls. TheoremSearch is free.
- **Handoff:** when the plan reaches its threshold, the program stops before its next action and makes no
  further model calls. It still exports, certifies and reports from the evidence it has, then writes
  `HANDOFF.md` and exits 0. The program also stops early enough to keep wall time for the certified export.
- **Resources:** no CPU cap (the manifest leaves `cpu` out), 2,048 MiB, 4 h timeout. The VPS has 1 CPU, so
  the workers run one at a time there. `v3_example` and `heat_v3_smoke` take a few minutes on the VPS.
  **Run the ablation presets on doppio.**
- **Datasets:** none; data is simulated in the run. **Swarm:** used for the astra subagents and, with the
  `autodata` input, one autodata subagent before the program starts (at most 2 at a time, 200 per run).
- **Dependencies:** what `research-agent-runtime:v1` provides: Python 3.12, NumPy, SciPy, scikit-learn,
  PyYAML, and the `claude`/`codex` CLIs. Also `agents/shared/platform_usage.py`.

## Changes to the harness package

Each change is marked `[agents/ml-research-v3]` in the code.

| File | Change |
|---|---|
| `__init__.py`, `agents/simulation.py`, `memory/store.py`, `scheduler_v3.py`, `tools/theoremsearch.py` | Writable state (dataset cache, memory, method packages, exposure registry, TheoremSearch cache) moves to `STATE_ROOT`, set by `MLH_STATE_DIR`. It defaults to the harness folder, so local use is unchanged. |
| `llm.py` | New `platform` backend for the run's connection, at tier sol, with usage reporting. `auto` picks it when `AGENT_PROVIDER` is set. `LLMResponse.plan_tier` records the tier a call actually ran at. |
| `research/program_v3.py` | Each role event records `plan_tier` (the tier the call actually ran at), `escalated`, and for astra calls `subagent` or `astra_fallback`. No model call is made once the handoff signal exists. |
| `scheduler_v3.py` | Optional `stop_check` and `on_action` hooks in the action loop, used for handoff, the export wall reserve and progress. |
| `methods.py` | Agent-written models that don't inherit `BaseEstimator` are wrapped, because scikit-learn ≥ 1.6 rejects them inside a `Pipeline`. With `MLH_REMOTE_TORCH=1`, set by the GPU variant, `torch_mlp` is offered although this process has no PyTorch. |

Five files sit beside the package (the package itself is not changed for the autodata connection):

- `autodata_link.py` spawns the autodata agent, picks an accepted instance and builds the simulator block
  for `examples/autodata_fpt_simulator.py`, which plugs in through the harness's existing `python`
  simulator hook.

- `astra_swarm.py` gives the orchestrator and critic their backends. They are injected through the
  scheduler's existing `role_llms` hook, and each call goes to an astra subagent, with a fallback to sol.
- `astra_call.py` is the script the astra subagent runs: one model call through the same `platform` backend.
- `gpu_swarm.py` (GPU variant only) plugs into the harness's existing remote-execution hook
  (`Executor.remote`, the interface of the SSH `RemoteRunner`).
- `gpu_job.py` (GPU variant only) is the script the GPU subagent runs.

Everything else is unchanged, so results are directly comparable with the V3 ablation. The presets use the
ablation driver's settings, including 6 workers and TheoremSearch for the ablation arms. Locally,
`heat_v3_ablation_offline` reproduces `ablation/heat_v3/runs/v3_offline_s0` exactly: the same arms, the
same selected method, and test rel_l2 0.01841886806236584. That ablation run also had TheoremSearch on
and made no queries.

## Local test

```sh
cd agents/ml-research-v3
python -m unittest discover -s tests -v
```

The suite has two parts:

- **`test_v3_*.py`:** the harness's own V3 suite, unchanged.
- **`test_platform_agent.py`:** runs `run.py` end to end. It covers:
  - the offline example;
  - a model-driven run against a local fake OpenRouter server, with scripted actions, an agent-written
    `custom_ml` arm, delegation, escalation and a malformed reply;
  - every role call at tier sol when the run cannot start subagents;
  - astra routing against a local fake of the platform's swarm files. With an astra account approved,
    orchestrator and critic calls run `astra_call.py` for real on the fake astra key, and researchers and
    specialists stay on sol. Two more cases are covered: no astra account approved (one rejected spawn,
    then all sol) and `lead_tier: sol`. In-process tests check the retry-on-sol and switch-off rules;
  - refusal of a non-sol connection, the handoff signal, invalid input, and `llm: platform` without a
    connection;
  - the GPU variant without subagents, with no GPU server approved, and against a local fake of the
    platform's swarm files. The fake runs `gpu_job.py` for real on a local Python with PyTorch. The test
    is skipped if no such Python exists.

- **`test_autodata_link.py`:** the autodata connection. It checks the simulator against autodata's forward
  map and for batch-partition bit-stability, and runs an offline run on an `item`. Through the fake swarm
  it runs the real `autodata-inverse` agent, and `autodata-inverse-llm` on a fake sol account. It also
  covers the failure cases.

No test makes a paid call or uses the network. These tests check the input/output protocol only. Only a
website run checks the real container, the egress proxy, tier routing and the GPU subagents.
