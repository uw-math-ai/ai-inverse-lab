# Math research swarm

Three modes, run by model subagents:

- **Research** (give a `topic`): discovery. Proposes conjectures, tries to refute them, writes and checks informal
  proofs, and queues the results worth verifying in the study's **ledger**. Lean does not run here by default.
- **Verify** (`mode: verify` and a `study`): the Lean backend. Works through the ledger's queue across jobs, one
  lemma at a time.
- **One theorem** (give a `problem` or a `lean_statement`): proves or disproves it.

## Why discovery and Lean are separate

Discovery is fast and exploratory: many short, cheap attempts with quick feedback. Lean verification is slow and
grinding: it needs persistence across runs, has no natural deadline, and should be spent only on results already
judged worth verifying. In one time-boxed run, Lean took about 90% of the budget, an even time split cut it off
two lemmas short, and the next run started over. The logs also showed where a swarm helps:

| Work | Who does it |
|---|---|
| Choosing directions, developing ideas, writing the informal proof | **Research core**: a few lead-model roles in sequence (director, explorers, mathematician, referee, analyst), with memory through the ledger and its journal |
| Refuting, searching, numerics | **Worker pool**: experimenters, refuters and implementers in parallel; the sandbox runs their programs |
| Two independent formalizations of one statement | 2-3 formalizers, independently |
| Proving lemmas in Lean | **Verify mode**: provers per lemma of the blueprint DAG, persistent across jobs |

`diverse: true` spreads the parallel roles over the entries of their `models` chain, so parallel attempts come from
different models and do not all make the same mistakes.

```
 research runs (time-boxed, many)            verify runs (Lean backend, resumable)
 director -> explorers -> search             statement audit (2 formalizations, vacuity, A <-> B)
 -> librarian -> selector -> implementer     -> YOUR APPROVAL of the statement hash
 -> mathematician/referee/analyst            -> blueprint (lemma DAG) -> provers per lemma
 -> refuters -> promotion gate               -> escalation -> final gate
            |                                              |
            +--------->  theorem ledger (per study)  <-----+
                         states, lemma library, gotchas, journal
```

### The theorem ledger

One record per result, per study, that outlives runs (`lps/ledger.py`). A result moves through

`conjecture -> numerically_supported -> informal_proof -> referee_accepted -> analysis_checked -> statement_frozen
-> lemmas_in_progress (k/n) -> kernel_verified -> human_confirmed`

or ends as `refuted`, `disproved` or `known`. States only move forward; a kernel-checked result is never undone by
later evidence. Research runs read the ledger as background (the explorers and the director see it, and a
conjecture already in it is not searched again), and write new entries. Verify runs write the statement audit, the
blueprint, every lemma's state and the Lean progress. The ledger also holds:

- the **proved-lemma library** of the study, reused by later blueprints (`Library.lean` in the export);
- **Lean gotchas** that grow across runs: the five known ones (`nhds` vs `𝓝`, `Matrix` has no norm,
  `SimpleGraph.Connected.mk`, ...), names that Lean reported unknown twice, and pitfalls provers report;
- the director's **journal**, the memory of the research core.

It lives at `$AGENT_CACHE_DIR/lean-mathlib/ledger/<study>/` (inside the cache this agent already declares, so it
persists on the server; `ledger_dir` overrides it). Every run exports it to `output/ledger/`. Commit that copy to
git with `tools/ledger_cli.py export`, and give it to a run on another server as `ledger_seed`. Changes made to
the git copy reach the server ledger only through run inputs: `approve`, `confirm` or `ledger_seed`.

### Research runs

- **Director** (lead): reads the ledger, the journal and this run's results, sets one direction per explorer,
  and writes a journal note.
- **Fixed targets** (`targets`): given theorems such as Theorem A are mandatory. They are searched, always
  selected and promoted, and explorers propose only conjectures that go beyond them.
- **Librarian** (lead): checks novelty before selection and flags known results and near-duplicates by name.
- **Two-way selection**: the selector scores how `constructive` a result is for the original question, separately
  from how `provable` it is, and the first counts twice. An obstruction that is easy to witness no longer wins by
  default.
- **Implementers** (worker): code the algorithm of each target and run it on synthetic data with growing noise and
  size, in the sandbox (job kind `numerics`). The measurements are evidence, and the program's `checks` can
  contradict the claim.
- **Proof iteration**: mathematician -> referee -> line-by-line **analyst**. Objections from either go back for up to
  `proof_revisions` (default 3) repairs.
- **Refuters** (worker): after a proof is accepted, `refuters` adversarial searches attack the claim (boundary
  cases, exact arithmetic near equality, optimization over the admissible region, extreme instances). A hit marks
  the result `refuted`. `report.md` gives the **refutation rate**; a rate that stays at 0% means the refuters are
  too weak.
- **Promotion gate**: a result enters the verification queue only if the referee and the analyst accepted it,
  there is numerical evidence (a search with its control, or an implementation whose checks hold), it was not
  refuted, the librarian did not find it known, and its relevance is at least `promote_min_relevance`.
  Fixed targets are exempt from the evidence, novelty and relevance tests.

`verification: inline` restores the old behaviour (Lean for the targets inside the research run).

### Verify runs (the Lean backend)

`lps/verify.py`. Run it repeatedly on the same `study`, for example overnight or whenever accounts are idle, at
low concurrency. Each job resumes from the ledger.

1. **Statement audit.** For each queued result that is not frozen: `audit_formalizers` (default 2) independent
   formalizations, each elaborated and checked for contradictory hypotheses. If they differ, Lean tries to prove
   `(∀ A) ↔ (∀ B)` (automation, then `audit_equiv_provers` provers); a proof of the negation flags the result.
2. **Your approval.** `report.md` lists every audited statement with its sha256. Read it, then freeze it in the next
   verify run with `approve: [{"id": "R3", "sha256": "..."}]`. A verified proof of the wrong statement is
   worthless and Lean cannot detect it, so this is where five minutes of your time matter most. A target given
   with a `lean_statement` counts as human-signed. `auto_freeze` skips you and marks the result unsigned; it is
   for tests only.
3. **Proofs by lemma, not by run.** The planner's blueprint (informal proof plus a lemma DAG) and each lemma's
   status, attempts, last failures and escalation level are saved after every change. Results get
   `verify_slice_seconds` slices in priority order. A lemma stays open until it is proved, disproved or escalated.
   A planned lemma whose exact statement is already in the library is closed at once.
4. **Escalation per lemma**: automation ladder -> provers (`split_after`, default 3 attempts) -> **decompose** into
   2-4 smaller lemmas (depth at most `max_decompose_depth`) -> **strong model** (role `prover_strong`, lead chain) ->
   **flagged for a person** (`needs_human`). Each failure is classified as **Lean engineering** (unknown names,
   instances, coercions) or **maths** (goals left that Lean cannot close). The prover is told which: after maths
   failures, it should test whether the lemma is false. A **disproved lemma flags the informal proof** in the
   ledger. This happened with `L_block_data`, which turned out to be a statement error.
5. **Prover tools**: the study's gotchas; Mathlib names found by Loogle for every identifier Lean reported
   unknown (`mathlib_search`); and an optional persistent **Lean REPL** (`lean_repl`), so the imports are loaded
   once instead of on every compile. See [Lean REPL](#lean-repl).
6. **Final gate**: the kernel gate below (a clean file built from scratch, no sorry, `#print axioms` within the
   allowlist), plus: no proof search (`exact?`, `apply?`, ...) left in the file, and the statement's hash equal to
   the approved hash. Then the critic runs. The final file goes to `ledger/results/<id>/final.lean`, the lemmas to
   the library.

A person confirms a checked result with `confirm: ["R3"]` (state `human_confirmed`).

**A good first test**: queue the open lemmas of L3's C5 (`L_moment_inverse` / `L_moment_secant_layers`,
`L_excursion_comparison`) and Theorem A as `targets` of a verify run (`samples/verify_study.json`; paste their
statements, and their Lean statements where a person has checked them). They are well scoped and nearly done, so
this shows quickly whether the backend gets results that time-boxed runs could not.

Nothing is reported as proved unless the kernel of **Lean 4.36.0-rc2 + Mathlib** (tag `v4.36.0-rc2`, commit
`9d581dfff2e41de989072ea63abf3daf69311520`) accepted it under an axiom allowlist. This is a build of the design in `reports/Lean proof harness design.md` (repository root).

## Research mode (details)

```
 each round   director (astra) sets directions; explorers (astra, one direction each)  ─► conjectures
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

Discovery may use 60% of `max_children` and of the time; the rest is kept for proofs. With `verification: inline`, each conjecture taken to Lean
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
- **Replanning:** when every open node is parked, the planner is asked again (`max_replans`, default 2). A main proof that rests on parked lemmas is reopened first, so the new plan can replace it; after the last replan, parked nodes get fresh attempt caps (`max_unparks`, default 4) while time remains. It is told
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
| `preset` | `custom` | `smoke_platform`, `smoke_gate`, `smoke_swarm`, `smoke_formalize`, `smoke_research` or `smoke_verify` (no model calls) |
| `llm` | `platform` | `platform`: model calls with charges. `mock`: no-cost test subagents. `none`: Lean automation only. |
| `topic`, `background` | — | Research mode: what to study, and definitions, known results or earlier findings |
| `research_rounds`, `explorers`, `conjectures_per_round` | 2, 3, 6 | Size of the discovery phase |
| `research_targets`, `proof_revisions` | 2, 3 | Conjectures that get a proof attempt (besides `targets`); rewrites after referee or analyst objections |
| `mode` | `auto` | `research` (topic), `verify` (study only), `theorem` (problem or Lean statement) |
| `study`, `ledger_dir`, `ledger_seed` | from the topic, cache, — | The ledger's name, where ledgers live, an exported ledger to merge in |
| `verification` | `queue` | Research runs: `queue` promotes to the ledger (no Lean), `inline` proves in this run, `off` |
| `targets` | — | Mandatory theorems: strings or `{title, statement, lean_statement}` |
| `director`, `librarian`, `analyst` | true | The research core's roles |
| `refuters`, `implementers` | 2, 1 | Adversarial searches per accepted proof; implementation runs per target |
| `promote_min_relevance` | 3 | Least `constructive` score for the verification queue |
| `approve`, `confirm` | — | Verify runs: `[{id, sha256}]` freezes an audited statement; `[id]` marks a result checked by a person |
| `reopen` | — | Verify runs: `[id]` gives that result's escalated nodes fresh prover attempts (after a harness fix) |
| `auto_freeze` | false | Freeze agreeing formalizations without a person (unsigned; tests) |
| `split_after`, `max_decompose_depth` | 3, 2 | Prover attempts per escalation level; decomposition depth |
| `audit_formalizers`, `audit_equiv_provers` | 2, 2 | Statement audit |
| `verify_slice_seconds` | 3600 | Time per result before the next one |
| `mathlib_search`, `lean_repl`, `diverse` | true, `auto`, false | Loogle name search; persistent REPL; model diversity |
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
| `ledger/` | Research and verify runs: `ledger.json`, `Library.lean` (proved lemmas), `gotchas.md`, `summary.md`, `results/<id>/final.lean` |
| `R<n>/slice<k>/` | Verify runs: the files above for each time slice of a result |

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

## Lean REPL

With `lean_repl: auto`, a `repl` binary built for the same Lean version
([leanprover-community/repl](https://github.com/leanprover-community/repl)) is used when it is found. It is looked up
at `LPS_REPL_BIN`, or at `repl/.lake/build/bin/repl` inside the Mathlib install folder in the cache. The REPL loads
the imports and the vetted context once. Each batch is then elaborated on top of that environment, with the same
messages as a full compile. A command that hangs restarts the REPL, and any REPL failure falls back to compiling
files. To install it on a server, check out the repl tag matching the toolchain next to the install and run
`lake build`. This step is not automated yet. Without the binary, nothing changes.

## Testing

```sh
cd agents/lean-proof-swarm
python -m unittest tests.test_ledger_verify                     # ledger, discovery, verify worker, REPL client,
                                                               # numerics sandbox; real core Lean e2e if found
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

From the research-focused design:
- an open-weight prover model on a GPU server (route a `worker` chain entry to one when it exists);
- checking two formalizations on concrete instances (only the `A ↔ B` proof is tried);
- installing the REPL binary automatically.

From the design report:
- turning a construction into a Lean certificate automatically (the search result is only shown to the provers);
- `comparator` and a second kernel for anything released;
- a meta-verifier for critic objections;
- the in-domain benchmark and matched-budget ablations;
- a checksum of the shared install: the cache is writable by every job of this agent on the server, so the
  parent checks the marker and the gate's canaries, not every file.
