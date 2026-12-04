# Math research swarm

Two modes, both run by a swarm of model subagents:

- **Research** (give a `topic`): proposes conjectures, tries to refute them by computer search, and tries to prove
  the best survivors.
- **One theorem** (give a `problem` or a `lean_statement`): proves or disproves it.

Nothing is reported as proved unless the kernel of **Lean 4.36.0-rc2 + Mathlib** accepted it under an axiom
allowlist. This is a build of the design in `reports/Lean proof harness design.md` (repository root).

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

Discovery may use 60% of `max_children` and of the time; the rest is kept for proofs. Topics outside algebra,
inequalities and matrices usually end at an informal proof, because the Lean prelude is small.

## One-theorem mode

```
 parent (run.py, no model, 4096 MB, runs Lean itself)
   setup     Lean from the dataset + gate self-test (canaries: true accepted; false, sorry, native_decide rejected)
   intake    TheoremSearch query
   statement lean_statement as given (human-signed)        ─┐
             or: formalizer subagents (sol) ─► Lean elaboration + vacuity check ─► judge (astra)
   search    experimenter (sol) ─► sandbox: look for a counterexample first (`counterexample_search`)
   plan      planner (astra): informal proof + helper lemmas L_* + main proof
   prove     automation ladder, then up to 20 rolling prover subagents (sol), one blueprint node each;
             every returned proof is pre-scanned, then batch-compiled by the parent
   gate      final file: no errors, no sorry, #print axioms ⊆ {propext, Classical.choice, Quot.sound}
   critique  critic (astra, fresh context): faithfulness and vacuity of the statement
   claim     second TheoremSearch query, report
```

- **Subagents** run `role_call.py`: one model call each, JSON out. Subagents cannot spawn subagents, so all
  decomposition lives in the parent. Lead roles (everything marked astra above) use connection `auto` at tier
  `astra` (or `astra_connection`). If no astra account was approved, astra spawns are rejected
  and lead calls run at sol for the rest of the run. Workers (formalizer, prover, experimenter)
  use `worker_connection` (default `auto`) at tier `sol`. Children use 1024 MB.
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
- **Replanning:** when every open node is parked, the planner is asked again (`max_replans`). It is told
  what failed, and proved lemmas stay available.

## Lean in this job, and the dataset

> **Memory:** production is configured with `MAX_MEMORY_MB=512`, which is probably a cap that the manifest's 4096
> cannot raise. Lean needs about 1.3–1.7 GB, so the operator has to raise it to about 4096 before Lean can run
> there. Research mode with `lean: none` does not need it.

Lean has to run inside the job, for two reasons:
- Jobs cannot reach lab machines, so there is no shared Lean service.
- No approved image contains Lean.

A manifest can ask for at most 4096 MB. So the parent requests that, and every file imports only a narrow **domain prelude** rather than
`import Mathlib`. On this pin, the prelude measured 1.3–1.7 GB of memory in use locally, while all of
Mathlib does not fit. The default prelude is:

- `Mathlib.Tactic.NormNum`, `Mathlib.Tactic.Ring`, `Mathlib.Tactic.Linarith`, `Mathlib.Tactic.Positivity`
- `Mathlib.Tactic.FinCases`, `Mathlib.Tactic.LinearCombination`
- `Mathlib.LinearAlgebra.Matrix.NonsingularInverse`, `Mathlib.LinearAlgebra.Matrix.Rank`

The compiled Mathlib files come from the shared dataset **`lean-prelude-4.36.0-rc2`**. It holds the
prelude's import closure (1,894 modules, 1.34 GiB) and `bundle.json`. Build it from the lab's Tau Ceti
checkout, which is already built:

```powershell
python agents/lean-proof-swarm/tools/build_lean_bundle.py `
  --project "Lean Formalization/TauCeti" `
  --out "Lean Formalization/.tools/lean-prelude-4.36.0-rc2" `
  --verify-lean "Lean Formalization/.tools/lean-4.36.0-rc2-windows/bin/lean.exe"
```

Then upload the folder to the lab OneDrive as `datasets/lean-prelude-4.36.0-rc2`. Select it under
**Datasets** at launch; the manifest does not declare it, because a declared dataset that is missing blocks
the launch.

At the start of each run, the job downloads the Linux toolchain zip from GitHub (about 950 MB, into
`/work`). It keeps only the parts needed to run `lean`. To skip the download, add `--toolchain-zip
lean-4.36.0-rc2-linux.zip` when building; the bundle then carries `toolchain/`.

Use `--module` to build a bundle with a different prelude. A run's `prelude` input must stay inside the
bundle.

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
| `lead_tier` | `astra` | `sol` keeps every role at sol |
| `lean` | `auto` | `dataset` requires the dataset; `none` verifies nothing |
| `max_children` / `max_concurrent` | 120 / 20 | Subagent budget (each child is one model call) and concurrency |
| `max_attempts_per_node` / `parallel_per_node` | 6 / 3 | Prover calls per blueprint node |
| `time_budget_seconds` | 10800 | Wall-clock budget |

Sample inputs are in `samples/`: `smoke_platform.json`, `smoke_swarm.json`, `custom_amgm.json`,
`custom_formalize.json`, `research_topic.json` (paid), and `*_mock.json` (tests, no model calls). A paid research run:

```json
{"topic": "Which first-passage data determine a small weighted graph?", "research_rounds": 2,
 "research_targets": 1, "max_children": 60, "max_concurrent": 8, "lean": "dataset"}
```

A paid run on one theorem:

```json
{"problem": "For all rational numbers x and y, 2xy ≤ x² + y².",
 "lean_statement": "theorem two_mul_le_sq_add_sq (x y : ℚ) : 2 * x * y ≤ x ^ 2 + y ^ 2",
 "lean": "dataset", "max_children": 12, "max_concurrent": 4}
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
| `subagents.jsonl` | Every subagent: role, tier, connection, status, seconds, model, tokens, cost |
| `statement.json`, `plan_N.json`, `literature.json` | Frozen statement with SHA-256, planner replies, TheoremSearch hits |

An auto-formalized statement is reported as **unsigned**. A person must check it before any claim. The critic
is a filter, not a certificate.

## Platform settings

| Setting | Value |
|---|---|
| Connection, provider, tier | `connection` optional (the parent makes no model calls); any provider; `tier` sol. For `llm=platform`, tick an astra account and a sol account under **Subagents**. |
| Network | `internet`: model calls, TheoremSearch and the toolchain download |
| Memory, timeout | `memory_mb` 4096 (Lean runs in the parent); timeout 24 h |
| Swarm | `max_children` 20, `max_total` 500 |
| Dataset | `lean-prelude-4.36.0-rc2`, selected at launch |
| Server | **doppio**, not the VPS. The VPS has 2 GB, but this agent needs 4 GB. |
| Dependencies | Python standard library only, plus the image's `claude`/`codex` CLIs in subagents |
| Charges | Only with `llm=platform`: one model call per subagent. Lead calls are charged to the astra plan, others to sol. Smoke presets cost nothing. |

## Testing

```sh
cd agents/lean-proof-swarm
python -m unittest tests.test_units tests.test_research       # no Lean, network or model
LPS_TEST_BUNDLE=<bundle folder> LPS_TEST_LEAN=<lean binary> python -m unittest tests.test_e2e
python tests/run_local.py smoke_swarm --bundle <bundle folder> --lean-bin <lean binary>
```

`tests/fake_platform.py` implements the platform's swarm file protocol locally. It runs each child as a
subprocess, so the real `platform_swarm` code path is exercised. No test makes a paid model call.

Suggested first website runs, all free:
1. `smoke_research`, which needs no Lean or dataset and checks that the sandbox subagent works.
2. `smoke_gate` with the dataset selected. This confirms the Linux toolchain download and the memory use.
3. `smoke_swarm`.

## Not built yet

These parts of the design report are not implemented:
- turning a construction into a Lean certificate automatically (the search result is only shown to the provers);
- `comparator` and a second kernel for anything released;
- a meta-verifier for critic objections;
- the in-domain benchmark and matched-budget ablations;
- workers that run Lean themselves. This needs a Lean image: today only the parent compiles, so each repair
  round trip costs one subagent.
