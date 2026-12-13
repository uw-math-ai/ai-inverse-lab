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
| `time_budget_seconds` | 1800 | The first subagent's time budget (120–14400). It is also capped at half of this run's time, and it counts against this run's wall budget. |
| `item` | none | One `dataset.jsonl` line from an earlier autodata run. It skips the subagent. It needs `arrays` W, mu_true, B, q, dt, T and N; `counts` and `r_exact` may be dropped to keep the input small. |
| `item_id` | largest gap | The accepted item to use. |
| `spread` | 2 | Each sample draws μ on the unobserved vertices uniformly within this factor of the instance's μ, above the floor that keeps the kernel stochastic. |
| `noise` | `multinomial` | `multinomial`: r′ = counts / N, as in autodata. `exact`: noise-free r. |
| `tool` | on | The orchestrator's data tool, described in the next section: `enabled` (true), `max_requests` (12), `max_concurrent` (2), `max_instances` per request (6), `time_budget_seconds` per request (1800, at most 14400), `final_reserve_seconds` for the sealed test (1200). `false` turns it off. |

Sample inputs:

- [`inputs/autodata-llm.json`](inputs/autodata-llm.json): the LLM challenger with V3 on the platform
  connection;
- [`inputs/autodata-free-offline.json`](inputs/autodata-free-offline.json): no model calls anywhere.
- [`inputs/autodata-long-llm.json`](inputs/autodata-long-llm.json): an 8 h run in which the orchestrator
  generates data with the LLM agent.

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

### The orchestrator calls autodata during the program (`autodata.tool`)

With the `autodata` input, the orchestrator gets two more actions. It can call them at any point, as often
as `tool.max_requests` allows:

- **`generate_data`** `{"purpose": "development" | "test", "goal": "...", "inputs": {...}}` starts another
  autodata subagent **in the background** and returns at once. `inputs` are the autodata agent's own inputs
  (scenarios, rounds, gates, solvers, custom scenarios, ...), merged over `autodata.inputs`. The
  orchestrator's prompt lists those inputs and the scenario catalogue. A request without a `seed` gets a fresh
  one. When the subagent finishes, its accepted instances (at most `max_instances`, largest strong−weak gap
  first) appear in `program.datasets`. Instances identical to the primary instance or to an earlier batch are
  dropped.
- **`benchmark`** `{"target": "D01" | "D01/<item>", "arms": [...] | "study_id": "..."}` takes executed arms
  (default: the three best). It re-trains each arm's exact method on every instance's own training split
  and scores it on that instance's held-out split. Each instance is a different graph, so there is no single
  model to transfer: this measures whether a *method* transfers. Results go to `program.benchmarks` and into
  the evidence the roles see. If the batch is still running, `benchmark` waits for it.

**Test batches are sealed.** `benchmark` refuses them. After the program stops and the export is frozen,
each exported member is re-trained and scored once on every test instance, and the export's ensemble
weights are applied (`v3_final.json → generated_test`, plus a report section). None of the generated data
changes the primary problem, its held-out split or the export. The offline policy (`llm: none`) uses the tool
once each way: one development batch, a benchmark, then one test batch.

Outputs: `autodata_generated/<batch>/` (each subagent's report, result, rounds and dataset), and
`result.json → data_tool`, which lists every batch with its inputs, status and instances.

### Long runs

`autodata_fpt` is a long-run preset. Shorten it with `time_budget_seconds`, or override fields with `spec`:

| Setting | Value | Why |
|---|---|---|
| `budget.wall_seconds` | 28800 (8 h) | Runs may now last up to 24 h (`timeout_seconds` 86400, the platform maximum). |
| `budget.llm_calls` | 4000 | Every role call counts. At the old value (48) a long run would fall back to the offline policy. |
| `budget.compute_seconds`, `experiment_timeout` | 172800, 1800 | Worker-seconds (soft) and the time per experiment. |
| `program.max_actions`, `max_studies` | 400, 150 | Many iterations. |
| `program.max_specialist_tasks`, `max_agent_turns`, `max_agents` | 200, 60, 40 | |
| `program.max_specialist_seconds` | 7200 | Was 60 s. The harness-wide default is now 1800. |
| `program.min_wall_fraction`, `max_refused_stops` | 0.6, 3 | A `stop` before 60% of the wall budget is refused, with a prompt to keep researching, at most 3 times. |
| `program.confirmation_max_seconds` | 1800 | Caps the export reserve. Otherwise 25% of the compute budget would idle the end of the run. |
| `program.model_action_window`, `model_study_window`, `model_evidence_window` | 60, 24, 80 | Model prompts keep the most recent actions, studies and evidence in full. Older studies shrink to their verdicts and arm scores, so prompts stay bounded over hundreds of actions. The full record stays in `research_trace_v3.json`. |

Every role prompt now has a `time` block (elapsed, remaining, actions used, when stopping is allowed).

## The discrete Calderón problem (`calderon_dtn` preset)

[`specs/calderon_dtn_v3.yaml`](specs/calderon_dtn_v3.yaml) is the configuration for "Learned Inverse Operators for
the Discrete Calderón Problem". The problem is to recover the edge conductivities of an n × n square resistor network
from its noisy Dirichlet-to-Neumann matrix. The spec fixes only the base problem (n = 8, uniform prior, 1% noise),
the budget (8 h wall by default; up to 22 h with `spec.budget.wall_seconds`) and the five research questions. It registers no studies and restricts no methods. The
orchestrator decides what to run:

- `define_variant` makes a new development problem (another size, noise level, prior or partial data) within
  `program.variants`. Variants get training and validation splits only.
- Study arms can set `variant` (train on that problem) and `evaluate_on` (also predict other problems'
  validation splits, for noise robustness and size transfer).
- `analyze` runs `cost_projection`, `stability_profile` (Jacobian conditioning and depth sensitivity),
  `depth_profile`, `fit_modulus` and `compare_variants`.
- Methods include the size-agnostic `torch_dtn_operator` and `torch_dtn_gnn`, Gauss–Newton with the exact
  Jacobian, and agent-written solvers.

The final held-out test always uses the base problem, only base-problem arms can be exported, and claims that
compare different problems are never matched. The torch arms need the GPU variant
([`ml-research-v3-gpu`](../ml-research-v3-gpu/README.md)); on this CPU agent they are not offered. Sample input:
[`inputs/calderon-dtn-platform.json`](inputs/calderon-dtn-platform.json). The simulator, models and tools are
documented in the harness's `docs/CALDERON_DTN.md`.

Its program envelope is sized for a long run, like `autodata_fpt`: 300 actions, 60 studies, 24 variants and
1500 role calls (every role call counts). The orchestrator decides how much of it to use.

**Cost tools.** `analyze cost_projection` also estimates the training time of the structured torch arms on a
variant. Before any of them has run, the estimate uses the CPU calibration divided by an assumed 15x GPU
speedup. After the first structured arm of a method finishes (fit ≥ 5 s), the run's measured rate and dispatch
overhead replace that assumption. The same estimate drives the gate's per-experiment time check.
`result.json` records the calibration per experiment (`runtime_calibration`).

**Astra on an API key.** An OpenAI API key on tier astra can serve the orchestrator and critic: name it in
`astra_connection`, give the model in `astra_model` (for example `gpt-6.3-astra`) and set `astra_max_usd`.
The Responses API reports tokens but no price, so each call is costed at list price ($8 / $40 / $0.80 per
million input / output / cached tokens for astra models). Each call reserves its worst case first. Once the next
call could pass the cap, the lead roles continue on the sol connection. `tier_routing` in `result.json`
reports the spend.

## Inputs (all optional)

| Field | Default | Meaning |
|---|---|---|
| `preset` | `v3_example` | `v3_example`: [`specs/v3_example.yaml`](specs/v3_example.yaml), the registered ridge study.<br>`heat_v3_smoke`: the ablation's small live check.<br>`heat_v3_ablation`: the V3 ablation benchmark, arm `v3_full`: data seed 5, 3000/750/750 split, 760 worker-seconds, 120 s per experiment, 6 workers, TheoremSearch on.<br>`heat_v3_ablation_offline`: the same benchmark, arm `v3_offline`.<br>`calderon_dtn`: the discrete Calderón problem, described in the next section. |
| `llm` | `platform` with a connection, else `none` | `platform`: researchers and specialists call the run's connection at tier sol, and the orchestrator and critic call astra subagents. Model charges apply. It needs a connection; without one the run exits 2.<br>`none`: the V3 offline policy, with no model calls and no connection needed. |
| `lead_tier` | `astra` | `astra`: orchestrator and critic calls run on astra subagents.<br>`sol`: every role uses the run's sol connection. |
| `astra_connection` | `auto` | The account alias for the astra subagents. `auto` lets the router pick an approved astra plan. |
| `astra_model` | account's model | Model name for the astra subagents, such as `gpt-6.3-astra`. Required for an OpenAI API key whose connection names no model. |
| `astra_max_usd` | none | Hard cap on astra spend at list price. Calls that could pass it run on sol instead. Subscriptions report no price and are not counted. |
| `astra_effort` | model default | Reasoning effort (`low`, `medium`, `high` or `xhigh`) for OpenAI API astra calls. |
| `spec` / `spec_yaml` | none | V3 spec fields with the same layout as `specs/*.yaml`, as an object or as YAML text. They are deep-merged over the preset; a `simulator` given here replaces the preset's. |
| `time_budget_seconds` | spec `budget.wall_seconds` | Upper bound on wall time (300–86400). It is always capped below the 24 h run timeout. |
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
- **Resources:** no CPU cap (the manifest leaves `cpu` out), 2,048 MiB, 24 h timeout. The VPS has 1 CPU, so
  the workers run one at a time there. `v3_example` and `heat_v3_smoke` take a few minutes on the VPS.
  **Run the ablation presets on doppio.**
- **Datasets:** none; data is simulated in the run. **Swarm:** used for the astra subagents and, with the
  `autodata` input, one autodata subagent before the program starts plus the orchestrator's data requests.
  At most 6 run at a time (8 in the GPU variant) and 500 per run, the platform maximum. Each orchestrator or
  critic call is one astra subagent, so a very long run can use up the 500. Further lead calls then fall back
  to sol, which the existing switch-off rule handles.
- **Dependencies:** what `research-agent-runtime:v1` provides: Python 3.12, NumPy, SciPy, scikit-learn,
  PyYAML, and the `claude`/`codex` CLIs. Also `agents/shared/platform_usage.py`.

## Changes to the harness package

Each change is marked `[agents/ml-research-v3]` in the code.

| File | Change |
|---|---|
| `__init__.py`, `agents/simulation.py`, `memory/store.py`, `scheduler_v3.py`, `tools/theoremsearch.py` | Writable state (dataset cache, memory, method packages, exposure registry, TheoremSearch cache) moves to `STATE_ROOT`, set by `MLH_STATE_DIR`. It defaults to the harness folder, so local use is unchanged. |
| `llm.py` | New `platform` backend for the run's connection, at tier sol, with usage reporting. `auto` picks it when `AGENT_PROVIDER` is set. `LLMResponse.plan_tier` records the tier a call actually ran at. |
| `research/program_v3.py` | Each role event records `plan_tier` (the tier the call actually ran at), `escalated`, and for astra calls `subagent` or `astra_fallback`. No model call is made once the handoff signal exists. The default `max_specialist_seconds` is 1800 (was 60). |
| `scheduler_v3.py` | Optional `stop_check` and `on_action` hooks in the action loop, used for handoff, the export wall reserve and progress. An optional `data_tool` hook adds the `generate_data` and `benchmark` actions and the sealed generated test after the export. Also: `program.min_wall_fraction` (stops refused early), `program.confirmation_max_seconds`, the windowed model view (`program.model_*_window`), and a `time` block in role prompts. |
| `scheduler_v2.py` | `plan_v2(..., overrides=)`: a job can point at another dataset and simulator (benchmarks on generated instances). |
| `agents/reporter_v3.py` | A "Generated data" report section when the data tool was used. |
| `research/toolbox_v3.py`, `analysis/`, `simulators/resistor_dtn.py`, `operator_models.py`, `operator_nets.py` | Copied from the harness (Calderón support). The variant cache uses `STATE_ROOT`. |
| `scheduler.py` | With `MLH_REMOTE_TORCH=1` the cost estimator assumes a GPU for torch arms. |
| `methods.py` | Agent-written models that don't inherit `BaseEstimator` are wrapped, because scikit-learn ≥ 1.6 rejects them inside a `Pipeline`. With `MLH_REMOTE_TORCH=1`, set by the GPU variant, `torch_mlp` is offered although this process has no PyTorch. |

Five files sit beside the package:

- `autodata_link.py` spawns the autodata agent, picks an accepted instance and builds the simulator block
  for `examples/autodata_fpt_simulator.py`, which plugs in through the harness's existing `python`
  simulator hook. Its `AutodataTool` is the orchestrator's data tool (the scheduler's `data_tool` hook).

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
  covers the failure cases. For the data tool, an offline run goes through the whole sequence: generate a
  development batch, benchmark it, generate a sealed test batch, have one early `stop` refused, and evaluate
  the export on the sealed test after the export. A stub-swarm test checks the per-request seeds, duplicate
  filtering, and the dataset files.

No test makes a paid call or uses the network. These tests check the input/output protocol only. Only a
website run checks the real container, the egress proxy, tier routing and the GPU subagents.
