# Discrete Calderón project on the harness

This guide covers the harness support for *Learned Inverse Operators for the Discrete Calderón Problem* (Winter 2027). The changes add tools. They do not answer the research questions: which models, priors and analyses to run is the team's decision, and none of the numbers below are research results.

Run commands from `ML Agent Building/Automated ML Research Harness` with the Python environment that has torch. On this workstation that is `C:/Users/kusha/AppData/Local/Programs/Python/Python311/python.exe`; the Anaconda `python` on PATH has no torch, so it hides the structured models.

## What the orchestrator decides

With `pipeline: v3`, an LLM orchestrator runs the research program one action at a time. The spec sets the base problem, the budget and the limits; it does not choose methods or studies. The orchestrator cannot edit harness code. It can use every tool below, and decides which to use, in what order, and when to stop.

| Orchestrator action or arm field | What it does |
| --- | --- |
| `decompose`, `spawn`, `propose_study`, `execute`, `revise`, `merge`, `defer`, `stop` | Plans the program, creates researchers, and registers and runs studies with matched arms and typed claims (existing V3 behaviour). |
| Any library method, `physics`, `hybrid`, `custom_ml`, `custom_solver` | Chooses the models. Researchers can commission coding specialists that write new models or solvers (for example Curtis–Morrow layer peeling). That code is gated and run in the sandbox; it is never merged into the harness. |
| `define_variant` | Creates a new development problem by overriding simulator settings within `program.variants.allowed` (for example `params.graph.n: 12`, `params.noise: 0.05`, `params.prior: {kind: grf, k: 4}`, `params.sources: half`). The harness generates train and validation splits for it. |
| arm `variant: <id>` | Trains and validates that arm on the variant instead of the base problem. |
| arm `evaluate_on: [<id>, base]` | After fitting, also predicts those problems' validation splits and records the errors (with depth groups) in the arm's `transfer` field. Structure-aware models are re-pointed at a different network size; other models are evaluated only when feature sizes match, for example a different noise level. |
| `analyze` with `cost_projection` | Estimates generation time and dataset size for a variant before creating it. |
| `analyze` with `stability_profile` | Linearised stability of the base problem or a variant: singular values, condition number, Cramér–Rao std and sensitivity by depth, and prior-restricted conditioning. |
| `analyze` with `depth_profile`, `fit_modulus`, `compare_variants` | Error by depth and its per-layer growth factor; Lipschitz, Hölder and log fits of error against any simulator setting across arms; one comparison table across arms and problems. |
| `diagnose`, `retrieve`, `delegate` | Paired bootstrap and per-target or per-sample analyses, literature and memory retrieval, and specialist work. A researcher's analysis specialist can also call the `analyze` tools. |

The orchestrator sees all of this in its interface guide: the actions, the tool catalogue, the variant envelope and the variants defined so far, method descriptions, and whether an exact Jacobian and network structure exist.

Guardrails that stay with the harness:

- Variants have train and validation splits only. The final held-out evaluation always uses the base problem in the spec, and only base-problem arms can be exported.
- Arms on different problems never count as a matched comparison, because each variant's dataset identity is folded into its row identity. A claim that compares a variant arm with a base arm is not supported.
- A variant can change only the keys the spec allows. It can never change a simulator's code location (`path`, `function`).
- Variant count and size are capped (`max_variants`, `max_samples`), and all work draws on the run's compute budget.
- Analysis results are recorded as program evidence. They are measurements with caveats, not verdicts.

The offline fallback policy (`--backend none`) does not define variants or call tools; those choices need a model backend.

## How the proposal maps to the harness

| Proposal need | Harness support |
| --- | --- |
| DtN data for resistor networks, n = 4…20 | `simulator: resistor_dtn` with the Curtis–Morrow `square` family. It also supports `grid` and `custom` (where a circular-planar network can go). |
| Priors of controlled dimension | `prior.kind`: `uniform` (dimension \|E\|), `grf` (k cosine modes, sigmoid link, so dimension k), `inclusions` |
| Noise levels from 0 to 10% | Flat `noise` plus `noise_model` (`relative_fro`, `entrywise`, `absolute`). Shift sets can therefore re-evaluate one model at other noise levels. |
| Partial data | `sources` / `receivers`: `all`, `half`, `alternate`, a fraction, or an index list |
| Exact Jacobian ∂Λ_ij/∂γ_e = (Du_i)_e (Du_j)_e | `context.jacobian(theta)` for methods. The physics (Gauss–Newton/LM), hybrid and diagnostic code paths use it automatically instead of finite differences. |
| Error by distance from the boundary | Edges are grouped `depth_0`, `depth_1`, … (`depth_0` holds the boundary pendant edges). The runner reports `val_group_rel_l2`, `test_group_rel_l2` and per-shift `group_rel_l2`. |
| MLP, NIO-style and GNN models | `torch_mlp` (existing), plus new `torch_dtn_operator` and `torch_dtn_gnn` library methods. Both new methods are size-agnostic and read the simulator's public `structure`. |
| Tikhonov Gauss–Newton baseline | `kind: physics` with `tikhonov > 0`, now using the exact Jacobian |
| Curtis–Morrow layer peeling, per-instance interpretable net | **Not built in.** Supply them as a `custom_solver` (`build_method(params, context)`). That code can use `context.forward`, `context.jacobian` and `context.structure`. |
| Jacobian singular values, per-edge sensitivity, "classical stability" | `python -m mlharness stability` |
| Fitting Lipschitz, Hölder and log moduli to error-vs-noise curves | `mlharness.analysis.stability.fit_modulus`, or `sweep collect --fit-modulus` |
| Sweeps over n, noise and k | Inside a run: the orchestrator's `define_variant`. Outside a run, by hand: `python -m mlharness sweep plan|run|collect` |
| Transfer to unseen n | Inside a run: arm `evaluate_on`. After a run, by hand: `python -m mlharness transfer <run> --set params.graph.n=12` |
| Random-walk stretch module | `graph_fpt` now accepts `graph: {family: square, n: …}`. It uses the same networks and edge order as `resistor_dtn`, so one conductivity vector gives both kinds of data. |
| GPU training | Library methods marked `gpu` are routed to a GPU or to the existing SSH remote (`hardware.remote`, e.g. americano). The routing previously hard-coded `torch_mlp`. |

## Specs

- [`specs/calderon_dtn_v3.yaml`](../specs/calderon_dtn_v3.yaml): base problem n=8, uniform prior, 1% noise, all methods allowed, no registered studies. It lists the proposal's five research questions and lets the orchestrator define up to 24 variants over network, noise, prior and partial-data settings (up to 22,000 samples each). The program envelope is sized for a long run: 300 actions, 60 studies, 1500 role calls, 6 CPU workers, and no voluntary stop before half the wall budget. The earlier 40-call budget counted every role call, so it would have ended the program within its first hour. Noise shift sets at 3% and 10% are applied to the exported model.
- [`specs/calderon_dtn_v2.yaml`](../specs/calderon_dtn_v2.yaml): the same problem with V2 researchers proposing the portfolio. Use it for open-ended exploration.

Both specs are sized for a GPU. Without one, shrink `data.n_train` and `epochs`, or enable `hardware.remote`.

## Commands for people

The orchestrator does not need these; they are for running the same tools by hand.

```powershell
$py = 'C:/Users/kusha/AppData/Local/Programs/Python/Python311/python.exe'

# Linearised reference: singular spectrum, condition number, CRB / sensitivity by depth (+ prior-restricted for grf)
& $py -m mlharness stability --spec specs/calderon_dtn_v3.yaml --set params.graph.n=12 --samples 8 --out stab_n12.json
& $py -m mlharness stability --spec specs/calderon_dtn_v3.yaml --set "params.prior={kind: grf, k: 8}"

# Size sweep: plan first (writes specs + cost projection, runs nothing), then run and collect
& $py -m mlharness sweep plan --spec specs/calderon_dtn_v3.yaml --out runs/sweeps/size --grid simulator.params.graph.n=4,6,8,12,16,20
& $py -m mlharness sweep run  --spec specs/calderon_dtn_v3.yaml --out runs/sweeps/size --grid simulator.params.graph.n=4,6,8,12,16,20 --backend none
& $py -m mlharness sweep collect --out runs/sweeps/size

# Noise sweep with modulus fits per network size
& $py -m mlharness sweep plan --spec specs/calderon_dtn_v3.yaml --out runs/sweeps/noise --grid simulator.params.graph.n=6,10 --grid simulator.params.noise=0.001,0.003,0.01,0.03,0.1
& $py -m mlharness sweep collect --out runs/sweeps/noise --fit-modulus simulator.params.noise

# Prior-dimension sweep (use ';' between values that contain commas)
& $py -m mlharness sweep plan --spec specs/calderon_dtn_v3.yaml --out runs/sweeps/k --grid "simulator.params.prior={kind: grf, k: 2};{kind: grf, k: 8};{kind: grf, k: 32}"

# Size transfer of a finished run's structured model (fresh data, post-hoc; never touches the run's test split)
& $py -m mlharness transfer runs/sweeps/size/runs/n-8 --set params.graph.n=12 --n 1000 --out transfer_8_to_12.json
```

Every sweep point is an ordinary, independently resumable run directory under `<out>/runs/<tag>`. `sweep collect` writes `sweep_summary.csv` and `sweep_summary.json`. These contain test metrics, depth-grouped test error, shift metrics and members, plus modulus fits when you ask for them. With fewer than five noise levels, the modulus fit is labelled indicative only.

A `sweep run` executes its points one after another, with each point using the spec's own workers. For runs that are independent, you can instead launch the generated specs in parallel on different machines.

## Projected costs (measured on this laptop CPU)

**Data generation** (one process, `layout: triu`, `dtype: float32`). These numbers come from timing a batch and extrapolating; `sweep plan` re-measures them for every point.

| n | edges | features | ms/sample | 10⁴ samples | 10⁵ samples | 10⁵ samples on disk |
| --- | --- | --- | --- | --- | --- | --- |
| 4 | 40 | 136 | 0.09 | ~1 s | ~0.1 min | 0.05 GB |
| 8 | 144 | 528 | 0.6 | ~6 s | ~1 min | 0.21 GB |
| 12 | 312 | 1176 | 2.0 | ~20 s | ~3 min | 0.47 GB |
| 16 | 544 | 2080 | 6.5 | ~1 min | ~11 min | 0.83 GB |
| 20 | 840 | 3240 | 9.7 | ~2 min | ~16 min | 1.3 GB |

With `layout: full` and float64, the n=20 dataset of 10⁵ samples is about 5 GB, and the harness copies the dataset into each run directory and its cache. Keep `triu` and `float32` unless the full block is needed (partial data with sources ≠ receivers always stores the full block). Up to 200 interior nodes (n ≤ 14) a batched dense solver is used; above that, a per-sample sparse LU. The exact Jacobian cost at most about 65 ms per sample at n=20 when measured, which is cheap enough for diagnostics and Gauss–Newton on validation-sized sets.

**Training** was measured only for the smoke fixture: CPU, n=4, 600 samples, 50 epochs. Ridge took 2.6 s, the MLP 9.6 s, the operator network 15 s and the GNN 51 s. The scheduler's cost estimator now models the structured methods as roughly linear in samples × epochs × edges, and the GNN also grows with network depth. It is calibrated on that CPU fixture. When a GPU or remote GPU is configured, it assumes a 15× speedup that has **not** been measured. Within a run the assumption is temporary. After the first structured arm of a method finishes (fit ≥ 5 s), the measured seconds per unit and the dispatch overhead replace the calibration, both for the gate's per-experiment check and for `analyze cost_projection`. That tool now also reports `training_seconds_est_300_epochs` per structured method, with its basis (measured or assumed). The measured values are recorded per experiment as `runtime_calibration`. Once a run has measured rates, copy them into `STRUCTURED_SECONDS_PER_UNIT` / `ASSUMED_GPU_SPEEDUP` in `methods_v2.py`. With the CPU calibration, the n=8 pilot GNN arm (8000 samples, 300 epochs) comes out at about 7 hours. That is why the specs target a GPU. For comparison, the proposal's estimate is under 200 GPU-hours in total.

## Validation done

- `tests/test_calderon.py` (23 tests) covers: the DtN properties (symmetric, rows sum to zero, off-diagonal ≤ 0); dense and sparse solvers agreeing; the exact Jacobian matching finite differences for the full, triu and partial-data layouts; noise level; priors; depth groups; context access; capability filtering; Gauss–Newton with the exact Jacobian recovering noise-free data; structured models fitting, predicting, pickling and moving to a larger network; stability-profile depth ordering; modulus-fit recovery of the generating law on synthetic curves; sweep plan and collect; and the cost estimator.
- `tests/test_v3_toolbox.py` drives a V3 run with a scripted orchestrator. It defines three variants (two noise levels and a larger network), has a variant outside the envelope rejected, runs a cost projection and a stability profile, trains arms on the base and on each variant, transfers a ridge model to the noise variant and a GNN to the larger network, runs the depth, modulus and comparison tools, and checks that a cross-problem claim is not supported and that only base arms are exportable.
- An offline V3 smoke run on a shrunken copy of an earlier version of the spec, which registered a four-arm study (n=4, 600/200/200 samples, 50 epochs, `--backend none`), completed end to end. All four arms ran, the export was certified, and `test_group_rel_l2` plus per-shift `group_rel_l2` appeared in the manifest and report. This shows that the plumbing works. It says nothing about which model is better.

## Known limits

- Each arm trains on one problem (the base or one variant). Training a single model on several network sizes at once is not supported; size transfer is measured with `evaluate_on` or `transfer`.
- On the SSH remote GPU worker (`hardware.remote`), `evaluate_on` targets are not synced, so they report `unavailable`. On the platform's GPU subagents (`ml-research-v3-gpu`), the target datasets are staged with the job, so transfer works there (`tests/test_astra_budget.py`).
- Curtis–Morrow layer peeling, the per-instance interpretable network, circular-planar "optimal grid" networks and random-walk features on top of DtN data are left to the team, as custom solvers or simulators.
- The structured models are baselines with reasonable defaults. Their architecture choices (Fourier boundary probes, mean aggregation, global pooling) are design decisions the team should revisit.
- `problem_info()['noise_std']` for relative noise is a typical per-entry value at the prior centre. Physics methods use it as the residual scale.
- The linearised CRB in `stability` uses a pseudo-inverse truncated at `rcond`. For deep edges it is a local, noise-scaled sensitivity measure, not a bound on what a prior-informed learned model can reach.
