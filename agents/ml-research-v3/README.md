# ML research harness V3 (all agents at tier sol)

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

## Tier policy: every agent is sol

In the V3 ablation, each role used its own model:

- orchestrator: Fable 5.1
- researcher and critic: Opus 5.5
- specialist: Sonnet 5.5
- every `<role>_escalated` variant: Fable 5.1 at high effort

On the platform a run has one connection, so **every role and every escalation runs at plan tier `sol`** on
that connection:

- The manifest sets `"tier": "sol"`.
- If the selected connection is on any other tier, such as `astra`, the agent refuses before making any
  model call. It exits with code 3.
- In `program.roles`, `{"backend": "none"}` still switches a role off, as in the no-critic ablation.
  Per-role model or effort settings are ignored, and the run logs a note under `platform_notes`.
- Every model call recorded in `evidence_bundle.json → role_events` carries `plan_tier: "sol"`.
  `result.json → tier_policy` shows the mapping.

## Inputs (all optional)

| Field | Default | Meaning |
|---|---|---|
| `preset` | `v3_example` | `v3_example`: [`specs/v3_example.yaml`](specs/v3_example.yaml), the registered ridge study.<br>`heat_v3_smoke`: the ablation's small live check.<br>`heat_v3_ablation`: the V3 ablation benchmark, arm `v3_full`: data seed 5, 3000/750/750 split, 760 worker-seconds, 120 s per experiment, 6 workers, TheoremSearch on.<br>`heat_v3_ablation_offline`: the same benchmark, arm `v3_offline`. |
| `llm` | `platform` with a connection, else `none` | `platform`: every role calls the run's connection at tier sol, and model charges apply. It needs a connection; without one the run exits 2.<br>`none`: the V3 offline policy, with no model calls and no connection needed. |
| `spec` / `spec_yaml` | none | V3 spec fields with the same layout as `specs/*.yaml`, as an object or as YAML text. They are deep-merged over the preset; a `simulator` given here replaces the preset's. |
| `time_budget_seconds` | spec `budget.wall_seconds` | Upper bound on wall time. It is always capped below the 4 h run timeout. |
| `memory_records` | none | Lines of an earlier run's `memory.jsonl`, to seed research memory. |
| `method_packages` | none | Lines of an earlier run's `method_packages.jsonl`, usable as `method_package` arms. |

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
| `result.json` | Summary: status, stop reason, final metrics, study verdicts, role calls and tokens, `tier_policy`, `platform_notes`, `literature`, and `gpu_subagents` in the GPU variant. |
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
- **Tier:** `sol` for every role.
- **Charges:** with `llm: platform`, yes. There is roughly one call per orchestrator action, researcher
  turn, critic review and specialist task. The total is capped by `budget.llm_calls`; the ablation preset
  allows up to 80. Tokens, including prompt-cache tokens, and reported cost go to the platform through
  `agents/shared/platform_usage.py`. With `llm: none` there are no model calls. TheoremSearch is free.
- **Handoff:** when the plan reaches its threshold, the program stops before its next action and makes no
  further model calls. It still exports, certifies and reports from the evidence it has, then writes
  `HANDOFF.md` and exits 0. The program also stops early enough to keep wall time for the certified export.
- **Resources:** no CPU cap (the manifest leaves `cpu` out), 2,048 MiB, 4 h timeout. The VPS has 1 CPU, so
  the workers run one at a time there. `v3_example` and `heat_v3_smoke` take a few minutes on the VPS.
  **Run the ablation presets on doppio.**
- **Datasets:** none; data is simulated in the run. **Swarm:** not used (see the GPU variant).
- **Dependencies:** what `research-agent-runtime:v1` provides: Python 3.12, NumPy, SciPy, scikit-learn,
  PyYAML, and the `claude`/`codex` CLIs. Also `agents/shared/platform_usage.py`.

## Changes to the harness package

Each change is marked `[agents/ml-research-v3]` in the code.

| File | Change |
|---|---|
| `__init__.py`, `agents/simulation.py`, `memory/store.py`, `scheduler_v3.py`, `tools/theoremsearch.py` | Writable state (dataset cache, memory, method packages, exposure registry, TheoremSearch cache) moves to `STATE_ROOT`, set by `MLH_STATE_DIR`. It defaults to the harness folder, so local use is unchanged. |
| `llm.py` | New `platform` backend for the run's connection, at tier sol, with usage reporting. `auto` picks it when `AGENT_PROVIDER` is set. |
| `research/program_v3.py` | Each role event records `plan_tier` and `escalated`. No model call is made once the handoff signal exists. |
| `scheduler_v3.py` | Optional `stop_check` and `on_action` hooks in the action loop, used for handoff, the export wall reserve and progress. |
| `methods.py` | Agent-written models that don't inherit `BaseEstimator` are wrapped, because scikit-learn ≥ 1.6 rejects them inside a `Pipeline`. With `MLH_REMOTE_TORCH=1`, set by the GPU variant, `torch_mlp` is offered although this process has no PyTorch. |

Two files sit beside the package and are used only by the GPU variant:

- `gpu_swarm.py` plugs into the harness's existing remote-execution hook (`Executor.remote`, the interface of
  the SSH `RemoteRunner`).
- `gpu_job.py` is the script the GPU subagent runs.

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
  - every role call at tier sol;
  - refusal of a non-sol connection, the handoff signal, invalid input, and `llm: platform` without a
    connection;
  - the GPU variant without subagents, with no GPU server approved, and against a local fake of the
    platform's swarm files. The fake runs `gpu_job.py` for real on a local Python with PyTorch. The test
    is skipped if no such Python exists.

No test makes a paid call or uses the network. These tests check the input/output protocol only. Only a
website run checks the real container, the egress proxy, tier routing and the GPU subagents.
