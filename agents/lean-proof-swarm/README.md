# Math research swarm

Two modes, both run by a swarm of model subagents:

- **Research** (give a `topic`): proposes conjectures, tries to refute them by computer search, and tries to prove
  the best survivors.
- **One theorem** (give a `problem` or a `lean_statement`): proves or disproves it.

Nothing is reported as proved unless the kernel of **Lean 4.36.0-rc2 + Mathlib** (tag `v4.36.0-rc2`, commit
`9d581dfff2e41de989072ea63abf3daf69311520`) accepted it under an axiom allowlist. This is a build of the design in `reports/Lean proof harness design.md` (repository root).

## Research mode

```
 each round   explorers (astra, one angle each)  ─► conjectures
              experimenter (sol) writes a search program ─► lean-proof-sandbox runs it (no network, no credential)
              counterexamples and near misses go back to the next round's explorers
 then         TheoremSearch for every survivor ─► selector (astra): novelty, interest, can Lean state it?
              mathematician (astra) writes a proof ─► referee (astra, fresh context) ─► revise
              the one-theorem pipeline below, for each chosen conjecture
```

`report.md` gives each conjecture the strongest outcome it reached:

| Outcome | Meaning |
|---|---|
| `kernel_verified`, `kernel_disproved` | Lean accepted a proof. The Lean statement was written by a model, so **a person must check it**. |
| `lean_statement_doubtful` | Lean accepted a proof, but the statement looks vacuous or unfaithful |
| `informal_proof`, `informal_disproof` | An AI referee accepted a written proof. Not verified. |
| `constructed`, `refuted` | The search found an exact example or counterexample. Check that the program states the claim correctly. |
| `survived_search`, `no_witness_found` | The search found nothing, although it did find its control. Evidence, not proof. |
| `suspected_*` | Found something, but not confirmed in exact arithmetic |
| `known`, `untested` | Judged known or easy; search inconclusive |

A `partial_` prefix means the result is for a weaker statement, given in the report. **Nothing is established as
new**: the novelty check covers only TheoremSearch and the model's own knowledge.

Discovery may use 60% of `max_children` and of the time; the rest is kept for proofs. Each conjecture taken to Lean
is a separate pipeline: if one fails (for example its statement never elaborates), the run notes it and moves on to the
next. With the full Mathlib install (below), statements can use reals, sums, matrices, polynomials, analysis and so on;
with only the old dataset prelude, topics outside algebra, inequalities and matrices usually end at an informal proof.

## One-theorem mode

```
 parent (run.py, no model, 16 GB, runs Lean itself)
   setup     Lean + Mathlib from the shared cache (downloaded once per server) or the dataset
             + gate self-test (canaries: true accepted; false, sorry, native_decide rejected)
   intake    TheoremSearch query
   statement lean_statement as given (human-signed)        ─┐
             or: formalizer subagents (sol; they compile and repair their own statements)
                 ─► Lean elaboration + vacuity check ─► none elaborates? errors back to the formalizers
                    (formalizer_repairs rounds) ─► judge (astra)
   search    experimenter (sol) ─► sandbox: look for a counterexample first (`counterexample_search`)
   plan      planner (astra): informal proof + helper lemmas L_* + main proof
   prove     automation ladder, then up to 20 rolling prover subagents (sol), one blueprint node each; with the
             cache mounted each prover compiles and repairs its proofs (child_lean_rounds); every returned proof is
             pre-scanned, then batch-compiled by the parent
   gate      final file: no errors, no sorry, #print axioms ⊆ {propext, Classical.choice, Quot.sound}
   critique  critic (astra, fresh context): faithfulness and vacuity of the statement
   claim     second TheoremSearch query, report
```

- **Subagents** run `role_call.py`, JSON out. Subagents cannot spawn subagents, so all decomposition lives in the
  parent. Each call is routed by the `models` input (see [Model routing](#model-routing)); without it, lead roles
  (everything marked astra above) use connection `auto` at tier `astra` (or `astra_connection`), falling back to sol
  for the rest of the run if no astra account was approved, and workers (formalizer, prover, experimenter) use
  `worker_connection` (default `auto`) at tier `sol`. Children use 1024 MB, except formalizers and provers that run
  Lean (`lean_child_memory_mb`, default 16384; at most `lean_child_concurrency`, default 6, at once).
- **Lean in subagents.** When Lean + Mathlib is in the server's shared cache, formalizer and prover subagents mount
  it and loop: model reply → compile with the same Lean and imports → Lean's errors back to the model, for up to
  `child_lean_rounds` (default 4) model calls. They return the best reply and a compile status. The loop works with
  every provider (each round is one stateless call whose prompt carries the earlier attempts). Model text is
  pre-scanned with the parent's rules before a child compiles it, because the child holds a credential too. If the
  cache is not mounted or the child has too little memory for its imports, the child makes one call, as before. The
  parent's checks are unchanged and stay the only authority: it re-compiles every candidate, freezes the statement,
  runs the canaries, the vacuity check and the axiom allowlist.
- **Workers never write statements.** They return proof text only. The parent writes every declaration
  header from the frozen statement, so a proof cannot change what is proved. Before compiling, the parent
  rejects model text containing:
  - `sorry`, `admit`, `native_decide`, `+native`;
  - string literals, axioms, `#` commands, attributes, `set_option`, `open`, meta-level namespaces, block comments;
  - any command keyword (`theorem`, `end`, ...), since one could end the declaration and start new code.

  The parent process holds the provider credential, so `#eval` must never run.
- **Acceptance:** a candidate is accepted when its own lines have no errors and no `sorry`. Lemma proofs may
  use only their declared dependencies. The run counts as proved only when the assembled final file passes
  the gate.
  - Since Lean 4.29, `native_decide` adds an axiom such as `x._native.native_decide.ax_1_1` for each proof
    (verified on 4.36.0-rc2). An allowlist catches it; a list of banned axioms would not.
- **Disproofs:** a prover may return a proof of `¬ (statement)`. A disproved lemma reopens the main proof
  if that proof used it. A disproved main theorem ends the run as `kernel_disproved`.
- **Replanning:** when every open node is parked, the planner is asked again (`max_replans`, default 2). A main proof that rests on parked lemmas is reopened first, so the new plan can replace it; after the last replan, parked nodes get fresh attempt caps (`max_unparks`, default 2) while time remains. It is told
  what failed, and proved lemmas stay available.

## Lean in this job

Lean has to run inside jobs: no approved image contains Lean, and jobs cannot reach lab machines. `lean: auto`
(the default) takes the first of these that works:

1. **Installed cache.** Lean + Mathlib already installed on this worker server in the platform cache
   `lean-mathlib` (manifest `"caches": ["lean-mathlib"]`, mounted at `$AGENT_CACHE_DIR/lean-mathlib`), in
   `lean-4.36.0-rc2-mathlib-9d581dfff2e4/`.
2. **Download** (`lean: download`). The Lean 4.36.0-rc2 Linux toolchain (about 950 MB) from GitHub, a Lake project
   that requires Mathlib at tag `v4.36.0-rc2` (commit `9d581dfff2e41de989072ea63abf3daf69311520`, whose
   `lean-toolchain` is `v4.36.0-rc2`), depth-1 git checkouts of Mathlib and its dependencies at the revisions in
   Mathlib's manifest, then `lake exe cache get` for the prebuilt files. About 10 GB on disk; the first run on a
   server takes roughly 10–30 minutes, later runs and every subagent reuse it. The install is built in a temporary
   sibling folder under a lock file and renamed into place, with a marker file (`lps-install.json`: Lean version,
   Mathlib tag and commit, date) that is checked on every use; a damaged or partial install is rebuilt. A second job
   that starts meanwhile waits on the lock (up to 2 hours) instead of installing again. It needs network
   `internet`, `git` and `curl` (in the runtime image after the platform update). Without the platform cache it
   installs into this run's scratch instead, if there are 20 GiB free, and subagents cannot use it; in `auto` mode a
   selected dataset then comes first.
3. **Dataset** `lean-prelude-4.36.0-rc2` (see below), if it was selected at launch.
4. **System**: `lean` from `LPS_LEAN_BIN` or `PATH` (local development).
5. **None**: nothing can be verified.

**Imports.** With a Mathlib install, every file starts with `import Mathlib` when the job's memory limit (read from
`/sys/fs/cgroup/memory.max`) is at least 12 GB, otherwise with a broad prelude: `Mathlib.Tactic`, reals, complex
numbers, `Finset` sums, matrices (inverse, rank, determinant, positive definite), polynomials, `RatFunc`, real powers,
exp and log, order, filters, metric spaces, derivatives and simple graphs. Modules missing at the pinned commit are
dropped. The `prelude` input replaces either. With all of Mathlib, `lean_timeout` defaults to 1800 s.

**Memory.** The manifest asks for 16384 MB; the platform may clamp that per server (the run's events say so). Lean
with `import Mathlib` needs several GB, so run on **doppio** with its memory cap raised to at least 16 GB per job.

### The dataset (fallback)

The compiled Mathlib files for a narrow prelude can also come from the shared dataset **`lean-prelude-4.36.0-rc2`**.
It holds the import closure of this prelude (1,894 modules, 1.34 GiB) and `bundle.json`:

- `Mathlib.Tactic.NormNum`, `Mathlib.Tactic.Ring`, `Mathlib.Tactic.Linarith`, `Mathlib.Tactic.Positivity`
- `Mathlib.Tactic.FinCases`, `Mathlib.Tactic.LinearCombination`
- `Mathlib.LinearAlgebra.Matrix.NonsingularInverse`, `Mathlib.LinearAlgebra.Matrix.Rank`

It has no real numbers, which is why statements about ℝ failed to elaborate with it. Build it from the lab's Tau
Ceti checkout, which is already built:

```powershell
python agents/lean-proof-swarm/tools/build_lean_bundle.py `
  --project "Lean Formalization/TauCeti" `
  --out "Lean Formalization/.tools/lean-prelude-4.36.0-rc2" `
  --verify-lean "Lean Formalization/.tools/lean-4.36.0-rc2-windows/bin/lean.exe"
```

Then upload the folder to the lab OneDrive as `datasets/lean-prelude-4.36.0-rc2` and select it under **Datasets**
at launch (the manifest does not declare it, because a declared dataset that is missing blocks the launch). The job
downloads the Linux toolchain into `/work` at the start of each run unless the bundle carries `toolchain/`
(`--toolchain-zip lean-4.36.0-rc2-linux.zip` when building). Use `--module` for a different prelude; a run's
`prelude` input must stay inside the bundle.

## Model routing

The `models` input gives each role an ordered chain of `{"connection", "model", "tier"}` entries:

- keys: `default`, `lead` (planner, judge, critic, explorer, selector, mathematician, referee), `worker`
  (formalizer, prover, experimenter), or one role name;
- `connection`: an account alias approved under **Subagents** at launch, or `auto` (the router picks an approved
  account; `tier` then sets the plan tier it must have). Any connection can be paired with any model;
- `model`: optional model ID for that provider (for example a Codex model, a Claude model, or an OpenRouter
  `vendor/model` ID). It is written into the child's `request.json` and passed to the provider CLI or API, ahead of
  the connection's own model.

A role uses its own chain, else its group's, else `default`, else the legacy inputs (`lead_tier`,
`astra_connection`, `worker_connection`), which behave exactly as before. A call moves to the next entry when the
current one is used up:

| What happened | Effect |
|---|---|
| usage limit (`usage_limit:` errors, quota, insufficient credits, Codex/Claude limit messages, plan handoff) | entry out for the run; a named account is out in every chain |
| unknown or invalid model | that connection/model entry is out for the run |
| rate limit (HTTP 429, "rate limit", overloaded) | entry cools down for 10 minutes |
| the platform rejected the spawn for that account (not approved, no plan at that tier) | entry out for the run |

The same request is resubmitted to the next usable entry (a new subagent, counted against `max_children`). If every
entry is used up, that call fails with an error naming each entry and why. Other errors are handled as before.
`subagents.jsonl`, `result.json` (`subagents.models`) and `report.md` record which route served each call, the model
the provider reported, and every fallback.

Example: the astra plan for lead roles with a Codex account as backup, and a Codex model for workers with OpenRouter
as backup (use your own account aliases and model IDs):

```json
{"models": {
  "lead":   [{"connection": "auto", "tier": "astra"},
             {"connection": "lab-codex", "model": "gpt-5-codex"}],
  "worker": [{"connection": "lab-codex", "model": "gpt-5-codex"},
             {"connection": "lab-openrouter", "model": "openai/gpt-5"}]}}
```

## Inputs

All inputs are optional except that a run needs a `topic`, a `problem` or a `lean_statement`. The schema in
`agent.json` lists everything.

| Input | Default | Meaning |
|---|---|---|
| `preset` | `custom` | `smoke_platform`, `smoke_gate`, `smoke_swarm`, `smoke_formalize` or `smoke_research` (no model calls) |
| `llm` | `platform` | `platform`: model calls with charges. `mock`: no-cost test subagents. `none`: Lean automation only. |
| `topic`, `background` | — | Research mode: what to study, and definitions, known results or earlier findings |
| `research_rounds`, `explorers`, `conjectures_per_round` | 2, 3, 6 | Size of the discovery phase |
| `research_targets`, `proof_revisions` | 2, 1 | Conjectures that get a proof attempt; rewrites after referee objections |
| `search_seconds` | 300 | Time per computer search |
| `problem` | — | Informal statement |
| `lean_statement` | — | `theorem name binders : conclusion`; counts as human-signed and is frozen |
| `context_lean` | — | Trusted definitions placed after the imports, such as the lab's vetted graph definitions |
| `models` | — | Ordered connection/model fallback chains per role (see [Model routing](#model-routing)) |
| `lead_tier` | `astra` | Without `models`: `sol` keeps every role at sol |
| `lean` | `auto` | `download` requires the cache install, `dataset` the dataset; `none` verifies nothing |
| `formalizer_repairs` | 2 | Rounds of Lean errors sent back to the formalizers when no statement elaborates |
| `child_lean_rounds` | 4 | Model calls per formalizer/prover subagent in its compile-and-repair loop (0: off) |
| `lean_child_memory_mb` / `lean_child_concurrency` | 16384 / 6 | Memory and concurrency of subagents that run Lean |
| `lean_timeout` | 1800 with all of Mathlib, else 900 | Seconds per Lean batch |
| `max_children` / `max_concurrent` | 120 / 20 | Subagent budget (each child is one model call) and concurrency |
| `max_attempts_per_node` / `parallel_per_node` | 6 / 3 | Prover calls per blueprint node |
| `time_budget_seconds` | 10800 | Wall-clock budget |

Sample inputs are in `samples/`: `smoke_platform.json`, `smoke_swarm.json`, `custom_amgm.json`,
`custom_formalize.json`, `research_topic.json` (paid), and `*_mock.json` (tests, no model calls). A paid research run:

```json
{"topic": "Which first-passage data determine a small weighted graph?", "research_rounds": 2,
 "research_targets": 1, "max_children": 60, "max_concurrent": 8}
```

A paid run on one theorem:

```json
{"problem": "For all real numbers x and y, 2xy ≤ x² + y².",
 "lean_statement": "theorem two_mul_le_sq_add_sq (x y : ℝ) : 2 * x * y ≤ x ^ 2 + y ^ 2",
 "max_children": 12, "max_concurrent": 4}
```

## Outputs

| File | Contents |
|---|---|
| `report.md` | Outcome, statement and its source, gate result, critic, blueprint table, subagents, literature |
| `result.json` | The same, machine-readable: `status` is `proved`, `disproved`, `unproved`, `unchecked` or `error` (research: `completed` or `incomplete`); `claim_type` is `kernel_verified`, `kernel_disproved` or `unproved` |
| `conjectures.json` | Research mode: every conjecture with its search program, literature hits, proofs and outcome |
| `C<n>/` | Research mode: the files below for each conjecture taken to Lean |
| `final.lean` | The file that passed the gate, ending in `#print axioms` |
| `attempts.jsonl` | Every candidate checked: node, kind, source (subagent ID or automation), verdict, Lean error, proof text |
| `subagents.jsonl` | Every subagent: role, route (connection/model@tier), fallbacks, status, seconds, model reported, tokens, cost, Lean loop status; plus one line per fallback |
| `statement.json`, `plan_N.json`, `literature.json` | Frozen statement with SHA-256, planner replies, TheoremSearch hits |

An auto-formalized statement is reported as **unsigned**. A person must check it before any claim. The critic
is a filter, not a certificate.

## Platform settings

| Setting | Value |
|---|---|
| Connection, provider, tier | `connection` optional (the parent makes no model calls); any provider; `tier` sol. For `llm=platform`, tick the accounts your `models` chains name (or an astra and a sol account) under **Subagents**. |
| Network | `internet`: model calls, TheoremSearch, and the Lean + Mathlib download |
| Memory, timeout | `memory_mb` 16384 (Lean with `import Mathlib` runs in the parent and in Lean subagents); timeout 24 h |
| Cache | `caches: ["lean-mathlib"]`: the Lean + Mathlib install, shared by runs and subagents on the same server |
| Swarm | `max_children` 20, `max_total` 500 |
| Dataset | `lean-prelude-4.36.0-rc2`, optional fallback, selected at launch |
| Server | **doppio**, with a per-job memory cap of at least 16 GB. Not the VPS. |
| Dependencies | Python standard library only; `git`, `curl` and the image's `claude`/`codex` CLIs |
| Charges | Only with `llm=platform`: each subagent makes one model call, or up to `child_lean_rounds` for Lean subagents, on the account its route names. Smoke presets cost nothing. |

These need the platform update that adds `caches`, `memory_mb` up to 65536 and `git`/`curl` in the runtime image.
Until it is deployed, the catalog refresh rejects this manifest (it keeps the previous revision). After it is
deployed but before a server's cache holds an install, the first run installs it; runs that cannot install fall back
to the dataset and to one-call subagents. The code also copes with a platform that rejects the spawn fields
`caches` or `model` or a large `memory_mb`: it drops the field for the rest of the run. The model is always passed to
the child in `request.json`; the spawn's own `model` field is only used when the platform's swarm status lists it.

## Testing

```sh
cd agents/lean-proof-swarm
python -m unittest tests.test_units tests.test_research       # no Lean, network or model (includes
                                                               # tests/test_routing_lean.py: routing, fallbacks,
                                                               # repair loops, cache install locking)
LPS_TEST_BUNDLE=<bundle folder> LPS_TEST_LEAN=<lean binary> python -m unittest tests.test_e2e
python tests/run_local.py smoke_swarm --bundle <bundle folder> --lean-bin <lean binary>
```

`tests/fake_platform.py` implements the platform's swarm file protocol locally. It runs each child as a
subprocess, so the real `platform_swarm` code path is exercised. No test makes a paid model call.

Suggested first website runs, all free:
1. `smoke_research`, which needs no Lean or dataset and checks that the sandbox subagent works.
2. `smoke_gate` on doppio. The first one installs Lean + Mathlib into the cache (watch the log); a second one should
   find it at once.
3. `smoke_swarm` and `smoke_formalize`: provers and formalizers then use Lean themselves.

## Not built yet

These parts of the design report are not implemented:
- turning a construction into a Lean certificate automatically (the search result is only shown to the provers);
- `comparator` and a second kernel for anything released;
- a meta-verifier for critic objections;
- the in-domain benchmark and matched-budget ablations;
- a checksum of the shared install: the cache is writable by every job of this agent on the server, so the
  parent checks the marker and the gate's canaries, not every file.
