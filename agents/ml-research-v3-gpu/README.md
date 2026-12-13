# ML research harness V3 with GPU subagents (orchestrator and critic at astra, others at sol)

This is the GPU variant of [`ml-research-v3`](../ml-research-v3/README.md). It runs the same V3 harness with
the same inputs, presets, outputs and tier policy. The orchestrator and critic, with their escalations, run
at plan tier `astra` on astra subagents, and the other roles run at `sol` on the run's connection (see
[the tier policy](../ml-research-v3/README.md#tier-policy-orchestrator-and-critic-at-astra-other-roles-at-sol)).
The run's own connection must be on tier `sol`. `run.py` here calls `agents/ml-research-v3/run.py` with GPU
subagents turned on. The harness code lives in `agents/ml-research-v3/mlharness`.

## How the GPU is used

The platform runs whole agents on CPU servers only. Its GPU server, americano (2× TITAN RTX, 24 GiB each),
runs **GPU subagents**: jobs that get a folder of files and return their outputs, with no network and no
provider credential (`agents/instructions.md`, section 8). So the program, its model calls and its
TheoremSearch queries stay in this agent on a CPU server. Each experiment that needs PyTorch goes to a GPU
subagent:

- a `torch_mlp` arm;
- a hybrid arm with a `torch_mlp` initialiser;
- agent-written code that imports `torch`;
- the final export, when a member needs PyTorch.

For each such experiment, [`gpu_swarm.py`](../ml-research-v3/gpu_swarm.py) does the following:

1. It stages a folder under `/tmp`: a copy of the `mlharness` package, the job, and the files the job
   references (dataset, simulator, agent code).
2. It calls `platform_swarm.gpu_run`. The subagent runs [`gpu_job.py`](../ml-research-v3/gpu_job.py),
   which runs the harness's own isolated runner on CUDA device 0.
3. It puts the returned result, predictions and exported model files where a local run would have
   written them.

The harness then records the experiment exactly as a local one. The arm's `device` reads
`americano:cuda:0`, and `result.json → gpu_subagents.dispatches` lists every GPU job. Other arms run on the
agent's own CPUs.

- **Concurrency:** at most one GPU job per GPU of the approved server at a time.
- **Time:** each experiment keeps its `timeout_seconds`. Waiting for a free GPU counts against the run's
  wall budget.
- **Fallback:** if no GPU server was approved at launch, the run continues CPU only, `torch_mlp` is not
  offered, and a note says so. If a GPU job is rejected while the run is going, the dispatcher switches
  off. That experiment then runs locally, where it fails because the CPU image has no PyTorch, and the
  failure is recorded on its arm.

## Use

- **Server:** a CPU server, preferably **doppio** for the ablation presets. Under **Subagents** on the
  launch form, tick **americano** ("2 GPUs · GPU subagents only") and an **astra account** for the
  orchestrator and critic.
- **Inputs:** the same as `ml-research-v3`. With `llm: platform`, researchers can propose `torch_mlp` arms
  themselves. For a no-cost check of the GPU path, use the registered torch-versus-ridge study in
  [`../ml-research-v3/inputs/gpu-torch-study-offline.json`](../ml-research-v3/inputs/gpu-torch-study-offline.json).
  A model-driven ablation looks like this:

  ```json
  {"preset": "heat_v3_ablation", "llm": "platform"}
  ```

  For the discrete Calderón problem, `{"preset": "calderon_dtn", "llm": "platform"}`: the structured
  `torch_dtn_operator` and `torch_dtn_gnn` arms run on the GPU subagents (see
  [`../ml-research-v3/README.md`](../ml-research-v3/README.md#the-discrete-calderón-problem-calderon_dtn-preset)).
- **Manifest:** like `ml-research-v3`: image `research-agent-runtime:v1`, network `internet`, connection
  `optional`, providers `claude`/`codex`/`openrouter`/`openai`, tier `sol`, no CPU cap, 2,048 MiB, 4 h.
  Its `"swarm": {"max_children": 4, "max_total": 400}` covers both the GPU jobs and the astra calls. There is no `gpus` field, because no Docker
  GPU worker exists for whole agents.
- **Charges:** model charges apply with `llm: platform`: orchestrator and critic calls go to the astra plan, the
  rest to the sol plan. There are none with `llm: none`. GPU subagents make no model calls.
- **Datasets:** none.
- **Dependencies:**
  - parent: `research-agent-runtime:v1`, `agents/shared/platform_usage.py` and
    `agents/shared/platform_swarm.py`;
  - GPU jobs: `research-agent-runtime-gpu:v1` (PyTorch 2.14.1, CUDA 12.6), which the platform picks
    automatically.

## Local test

`agents/ml-research-v3/tests/test_platform_agent.py` (`GpuVariant`) covers three cases:

- without subagents: the run stays CPU only;
- with no GPU server approved: the run stays CPU only, with a note;
- against a local fake of the platform's swarm request, status and result files: `gpu_job.py` runs for
  real on a local Python with PyTorch, on the CPU fallback. The torch arm and the torch export run in the
  fake GPU job, and `model.pkl` comes back certified.

Only a website run checks the real GPU subagents on americano and CUDA.
