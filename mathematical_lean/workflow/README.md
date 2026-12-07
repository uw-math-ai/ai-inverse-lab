# Lean-first mathematical research workflow

The guided path is **propose mathematics → check the certificate → formalize when needed → check in Lean → selectively audit the prose → repair or change strategy**. Learning an inverse map from forward-simulation data is a separate future path. Simulator calls default to **zero**. No simulation campaign or ML training runs automatically.

The CLI defaults to OpenRouter with `openai/gpt-5.1`; `--backend openai` retains direct OpenAI support. Guided mode remains the default for calibration targets. The dashboard now defaults to the scoped hidden-q target and classic CA/SA/verification-agent loop. `--backend demo` explicitly selects scripted fixtures. Launching the server alone makes no model calls.

## Scoped hidden-q research through OpenRouter

### Dependency-driven campaign

#### Proof repair memory

Algorithm-recovery campaigns use Lean's parser for proof structure (`lean-ast-v1`). The parser-only utility is compiled with the pinned toolchain; it receives the submitted text as data and does not execute its tactics. A closed syntax policy still excludes unsupported tactics and executable commands. Lean elaboration resolves term identifiers and reports actual syntax/type errors. This replaces line-based tactic-boundary guesses for these campaigns. Saved `local-recheck.json` records appear separately in the UI and can supply updated diagnostics to later repairs without rewriting the historical attempt.

Each dependency-campaign attempt receives the exact host-owned Lean declaration, the supported proof-body format, the previous proof, compiler diagnostics, SA objections and VA advice. Strategy resets preserve that context. CA is instructed to identify the diagnostic or review gap it repairs and retain useful parts of the preceding proof.

[q_proof_memory.py](q_proof_memory.py) saves a target/specification-bound checkpoint after the author submission, Lean check, SA review and VA review. A reviewer interruption therefore does not erase the author's proof or compiler result. On restart, history is rebuilt from these checkpoints. A prior attempt that reached mathematical checking is retained as a fallback when the newest submission fails input validation. Saved status flags remain context only; theorem reuse still requires a fresh authenticated Lean receipt.

SA receives the current Lean result, the previous feedback and a host-computed proof diff. Its quoted objections are checked for a matching excerpt in the proof, prose or diagnostics; a matching quote does not establish that the criticism is mathematically correct. The next CA receives these grounding flags too. Input-format failures still go directly to repair, while ordinary failed Lean goals go through SA and VA.

SA may submit a complete suggested repair in `repair_certificate`. The same fixed-target Lean checker checks it separately and records `sa-repair-verification.json`. VA and the next CA receive this result. A successful SA suggestion does not retroactively verify the CA's failed proof; CA must submit its own next revision for checking. Suggested snippets without a complete certificate remain explicitly untested advice.

Native attempt folders include `repair-memory.json` (what CA received), `revision-evidence.json` (proof lineage/diff), and `repair-state.json` (the durable checkpoint). Campaign reports link these records. No unproved partial tactic prefix is promoted to a reusable lemma.

The [proof-cycle integration tests](tests/test_q_proof_cycle.py) use scripted model responses with the real Lean compiler to check failed-proof repair, reset memory, recovery after reviewer failure, target isolation, and preservation of earlier useful attempts. To perform a separately budgeted live check using a historical failed sum-exchange proof:

```powershell
.\.venv\Scripts\python.exe -m workflow.q_cycle_smoke --source-campaign workflow/runs/q-campaign-20261130-overnight --attempts 2
```

This command uses the configured OpenRouter account, makes at most six model calls, and never resets the old campaign. It supplies the retained failed proof and checked prerequisites, not the separately developed reference solution. A passing smoke check is evidence for that repair case, not a general autonomous-proof success rate.

#### Campaign scheduling

[q_obligations.py](q_obligations.py) registers 26 exact proof targets, including the unchanged final hidden-q goal. [HiddenQObligations.lean](lean/HiddenQObligations.lean) distinguishes ordinary occupancy moments from first-hit masses and defines a horizon-limited invariant. The one-step target enlarges the known set while reducing the valid moment horizon by two. A separate prefix predicate avoids treating a partial forcing list as already spanning.

[q_campaign.py](q_campaign.py) selects one unproved target whose dependencies have checked proofs. The [adapter](q_campaign_adapter.py) uses the existing CA, Lean, SA and verification-agent runtime and saves native run artifacts for every attempt. Each CA call must submit a concrete certificate for the current goal. The [dependency checker](q_dependency.py) supplies reusable theorem constants only from authenticated, rechecked proof receipts; saved JSON status flags are never sufficient. Final assembly has exactly the original full theorem as its target.

Campaign limits are persistent: at most 30 reserved iterations and 90 model-call slots, including interrupted reservations and retries. After three unsuccessful attempts on a target, the next two use a reset strategy; a blocked target does not prevent unrelated ready targets from being tried. The absolute deadline survives restarts. The live report separates imported baseline lemmas, newly verified components and the full theorem. Optional `keep_awake` requests temporary Windows system-awake status for the runner thread, without keeping the display on or changing permanent power settings.

The campaign and its report are in [q-campaign-20261130-overnight](runs/q-campaign-20261130-overnight). It stopped at its 30-iteration cap. Inspecting or resuming that same campaign preserves the consumed budget:

```powershell
.\.venv\Scripts\python.exe -m workflow.q_campaign status workflow/runs/q-campaign-20261130-overnight
.\.venv\Scripts\python.exe -m workflow.q_campaign resume workflow/runs/q-campaign-20261130-overnight
```

Do not launch a second runner for the same campaign; an OS lock rejects concurrent execution. The dashboard shows the parent campaign, exact attempt counts, proof dependencies, stop reason and links to individual agent runs. Its report updates throughout execution and is finalized on success, exhausted budget, blocked dependencies, deadline or provider failure.

The active target is `q-hidden-zero-forcing-v1`. [HiddenQTarget.lean](lean/HiddenQTarget.lean) supplies an executable full reconstruction statement over ordered fields: exact first-hit data through `2*T-1`, a valid spanning forcing sequence, correctness on recovered vertices, the squared midpoint error bound on the remainder, and exact full recovery when the forcing sequence has length less than T. It defines the algorithm and observations; recovery is not an assumed premise. **The full theorem is not yet proved.** Lean core is used; the real-valued interpretation and probability-space semantics still require correspondence review.

The scoped loop is now **CA → local Lean checks → SA → verification adviser → numerical tools → CA repair**. If every submitted proof is blocked by an interface or syntax error, SA/VA calls are explicitly deferred and the exact error goes directly to CA repair. Otherwise both reviewers receive the actual Lean results. The adviser remains a model, not the proof checker. Every critic gap names a fixed obligation and quotes the disputed claim. Requests for non-peeling B, arbitrary B, or noise handling are recorded as extensions and excluded from repair blockers. This routing decision does not certify the mathematical validity of other objections. Scope, review routing and progress control appear under Agent results.

### Proof interface v4

Scoped certificates and milestone attempts accept either raw `proof` text or structured `steps`; exactly one must be non-null. Each step has `tactic`, single-line `arguments`, and `indent`. Sibling steps use the same level; a nested `have` proof increases the level by one. The host renders and validates the plan before Lean runs. Original responses, rendered proofs and formatting adjustments are preserved separately.

Ordinary comments, local names with apostrophes, and `simpa ... using` are supported. A bounded normalizer removes comments without joining tokens, handles an optional outer `by`, and corrects the observed overindented suffix after a plain `intro`. It never inserts mathematical proof steps. All resulting code still passes the closed language gate, the unchanged target, Lean and the axiom audit. Imports, commands, metaprogramming and proof holes remain forbidden.

Compiler feedback now identifies the rendered proof line, failed tactic, enclosing obligation and local context. The midpoint and full scoped packets include the checked signature of Lean core's `Lean.Grind.OrderedRing.mul_nonneg`, so repairs can apply the actual multiplication rule to established facts. Neither the packet nor the feedback supplies a reference proof of the midpoint or full graph theorem.

The language metadata changes benchmark fingerprints. Old run records are retained; they are not relabelled as new successful runs or silently resumed under the changed protocol. [Interface regression tests](tests/test_lean_interface.py) cover the actual failure patterns, checked repair, invalid proofs, command injection and deferred reviews.

Three iterations without new checker evidence trigger a fresh strategy. If the next two attempts also produce no new evidence, the controller stops with `stagnation_no_verified_progress`. A newly verified named component or the first main-target compiler entry resets that counter; reworded claims and repeated component proofs do not. No run can exceed 30 iterations.

Milestone catalog version 2 adds `q-midpoint-squared-error`, the exact ordered-field pointwise midpoint bound suggested by the first OpenRouter verification adviser. Only the statement is supplied to the agents. This expands the checkable supporting obligations without changing the main graph theorem. Proving this component alone does not establish its sum over vertices or the reconstruction theorem.

```powershell
.\.venv\Scripts\python.exe -m workflow.response_call configure-openrouter --key-file ..\key.md
.\.venv\Scripts\python.exe -m workflow.response_call run --backend openrouter --model openai/gpt-5.1 --verifier-model openai/gpt-5.1 --pipeline classic --benchmark q-hidden-zero-forcing-v1 --rounds 30 --budget-policy iterations --reasoning-effort medium --max-output-tokens 16000 --max-simulator-calls 60 --stop-on-verified
```

The credential importer requires exactly one OpenRouter key and saves it in the ignored local credential store without printing it. `OPENROUTER_API_KEY` is the fallback when no saved OpenRouter key exists; direct OpenAI credentials are separate. The API endpoint is `https://openrouter.ai/api/v1`. Structured outputs are schema-validated locally and provider errors are sanitized before logging. A run sends its benchmark, observation packet, and agent feedback to the selected provider; credentials are never part of those prompts. The old open research target and historical logs are preserved.

## Guided workflow on Windows

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m workflow.response_call formalization-check
.\.venv\Scripts\python.exe -m workflow.response_call run --backend openai --pipeline guided --benchmark bench-product-repair --rounds 3 --max-output-tokens 4096 --stop-on-verified
.\.venv\Scripts\python.exe -m workflow.response_call calibrate-critic --model gpt-4o-mini
```

`formalization-check` compiles three unrelated interface tutorials without API calls. A guided attempt keeps the author's prose immutable while the formalizer (`FA`) returns a structured list of permitted tactic steps. The server renders the plan into a certificate and applies the same proof-language gate, compiler, and axiom audit. `--formalizer-model` overrides the author model for this stage. Author and formalizer scores are recorded separately. The original candidate check, final check, routing decisions, and token counts remain in the records.

`--rounds 3 --budget-policy calls` permits **six total model calls per arm**, including formalizer and optional adviser calls. The maximum iteration count is an upper bound, not a promise to perform every role on every iteration. Interface failures skip the skeptic; a new, checkable mathematical argument receives a semantic audit when budget remains. Two identical final blockers trigger one alternative strategy; a repeated blocker in that branch stops the run. `--pipeline classic` preserves the earlier fixed loop for comparisons.

`calibrate-critic` makes four paid model calls on two correct and two defective mathematical arguments. Labels are withheld, then binary verdict precision, recall, false objections, and coverage are reported. Explanations are not automatically validated, and these transparent development fixtures are not a held-out benchmark.

The controller performs at most three local proof-search checks: a complete prefix, a top-level prefix followed by Lean's permitted `grind` tactic, or a completed nested proof block followed by `assumption`. The renderer supplies `:= by` for typed `have` steps with structured child steps. A shorter or completed proof is accepted only when the unchanged theorem passes Lean and the axiom audit. It records the complete original plan, every prefix check, and any added completion tactic, then freshly checks the selected proof. Tool-assisted successes are labelled separately from an unmodified model certificate. This is bounded local search, not unrestricted tactic search.

### Checked supporting lemma reuse

`--reuse-lemmas` enables a local store under the ignored run directory. Only freshly verified results can be published. Retrieval is restricted to the current packet's declared supporting targets, excludes the current target itself, rejects stale packet hashes, and reruns Lean before a proof enters the prompt. A formalizer can inline a supporting proof; the complete target is still freshly checked. Isolated comparisons leave reuse off by default. These are known dependencies, not unrestricted model-generated theorem statements or Mathlib retrieval.

For example, first run `bench-affine-injective` with reuse enabled, then run `bench-affine-composition` with reuse enabled. A successful first run can supply the checked cancellation lemma to the composition task. This is a deliberate transfer experiment and must be labelled separately from a proof-blind baseline. The five-task development suite remains unchanged; composition is a separate selectable task.

The version-two research reference in [q_problem_v2.json](q_problem_v2.json) restores the PDF's unit masses, unit time step, known potential on B, horizon `1,...,2T-1`, and finite-horizon error objective. [q_problem.json](q_problem.json) preserves version one. Both remain non-executable research references; their graph-specific proof obligations are open. Inspect either with `research-contract --version 1` or `--version 2`.

Changes to the public proof-language contract and supporting definitions change benchmark fingerprints. Historical logs are preserved; fresh verification intentionally refuses an obsolete packet instead of treating it as the current specification.

## Generated conjecture experiments

The separate conjecture runner lets CA choose polynomial field statements rather than select an existing theorem. It supports addition, subtraction, multiplication, equality, and disequality over variables `a,b,c,d,x,y,u,v`. All variables are universally quantified. This is a deliberately restricted first research domain, not arbitrary Lean source generation.

```powershell
.\.venv\Scripts\python.exe -m workflow.discovery start --max-loops 30 --max-calls 90
.\.venv\Scripts\python.exe -m workflow.discovery propose workflow/runs/conjecture-SESSION
.\.venv\Scripts\python.exe -m workflow.discovery freeze workflow/runs/conjecture-SESSION --candidate c001 --reviewer human --note "I checked the claim, hypotheses, and canonical statement."
.\.venv\Scripts\python.exe -m workflow.discovery prove workflow/runs/conjecture-SESSION --candidate c001 --attempts 6
.\.venv\Scripts\python.exe -m workflow.discovery propose workflow/runs/conjecture-SESSION --reuse-from c001
```

Replace `conjecture-SESSION` with the directory printed by `start`. Inspect the candidates and report before freezing. `--reviewer assistant` explicitly records an assistant-supervised statement review; it never counts as an independent human review. A false rational witness blocks freezing. Passing finite screening does not prove validity in arbitrary characteristic.

If a draft's prose and encoding disagree, record specific `feedback` with the same reviewer/note options, then use `encode ... --candidate c001`. The statement formalizer preserves the CA prose and creates a new candidate ID with a separate encoding, screen, and review. Inspect that new ID before freezing it. Earlier failed versions remain in the report.

The **30-loop hard cap is session-wide across all candidate proof attempts, retries, and reuse tasks**, and persists across command invocations. Proposal and statement-review calls are setup work under the separate shared model-call cap (90 by default, hard ceiling 120). At most three general proposal batches and one single-candidate `--focused-followup` request are allowed; the latter requires `--reuse-from` a verified result. Exact duplicates of verified statements cannot be frozen as new targets. Stop earlier when the experiment's objective is reached. Existing fixed-benchmark runs keep their ten-iteration limit; this does not silently increase their budgets.

Every frozen statement is rendered from validated algebra syntax and bound to a fingerprint. Changes require a new candidate, not an edit to a proof target. A follow-up may use one root lemma only after its stored proof passes Lean again. The final compiled proof term must reference the supplied lemma for the reuse milestone to count; mere availability or an independent proof is insufficient. This records formal use, not causal necessity.

The session continuously writes a report containing generated claims, screening results, statement reviews, the full iteration ledger, and representative proof trajectories. The dashboard can inspect these runs and shows the exact frozen statement for each iteration. Full details remain in the session state and original event log.

## Current formal results

The starting point is the killing kernel in the [forward simulator](../forwardSimulation/forward_sim/model.py):

$$
K_q=I+h(\Delta-\operatorname{diag}q),\qquad
r(x)=\frac{1}{\mu_x}\sum_y w_{xy}.
$$

First **positive-time** return includes a holding step. Its one-step diagonal observation is $d(x)=F_{xx}(1)=K_q(x,x)=1-h(r(x)+q(x))$. With known rates and known nonzero $h$,

$$
\boxed{q(x)=\frac{1-d(x)}{h}-r(x),\qquad x\in B.}
$$

[Spec.lean](lean/MathAILab/Spec.lean) fixes two algebraic goals. [Proofs.lean](lean/MathAILab/Proofs.lean) contains reference proofs checked by Lean 4.35.0.

| Target | Precisely what Lean checks |
| --- | --- |
| q-recovery-one-step (default) | The formula recovers $q(x)$ at every observed vertex, given the exact diagonal relation and $h\ne0$. |
| q-uniqueness-full-observation | Equal one-step diagonal observations at **all** vertices, with the same $h$ and rates, imply equal potentials. |
| arxiv-2603.20710-lemma-2.3 | Original discrete heat controllability benchmark retained; **formalization pending**. It cannot receive automatic Lean certification. |

The two proved results quantify over arbitrary fields through Lean.Grind.Field and arbitrary vertex types. They use exact algebra, not floating-point samples. They are elementary formalization milestones, not newly discovered recovery theorems.

The specification defines the diagonal algebra. It does **not** yet formalize Markov probabilities, graph geometry, a concrete real-number model, or the connection between a stochastic experiment and that algebra. The simulator source motivates that connection; a mathematical reviewer must check it. A probabilistic application additionally requires positive masses, $h>0$, $q\ge0$, and $h(r(x)+q(x))\le1$.

This recovers $q$ **on $B$**. Full observation gives full recovery. Recovering hidden vertices, finding the weakest conditions on $B$, and proving stability remain research tasks. Potential $q$ and mass $\mu$ are different unknowns.

## Run one formal workflow

From the repository root:

~~~bash
source .venv/bin/activate
python -m pip install -r workflow/requirements.txt
python -m workflow.response_call lean-status
python -m workflow.response_call benchmark
python -m workflow.response_call run --backend demo --rounds 2
~~~

[requirements.txt](requirements.txt) no longer includes SymPy. Lean is a separate pinned toolchain. If missing, install Lean/elan using the [official instructions](https://lean-lang.org/install/), then:

~~~bash
elan toolchain install leanprover/lean4:v4.35.0
cd workflow/lean
lake build
~~~

This project uses Lean's bundled library without Mathlib. Broader spectral/graph formalization will need additional reviewed definitions and likely Mathlib. The runner discovers the pinned toolchain in the usual elan directory, or lean on PATH. MATHAI_LEAN_BIN can specify a trusted local compiler; its version must match. Nothing downloads during verification. Missing Lean stops a formal run before any model call.

Other targets and the single-agent baseline:

~~~bash
python -m workflow.response_call run --benchmark q-uniqueness-full-observation --rounds 2
python -m workflow.response_call run --mode single --rounds 2
python -m workflow.response_call benchmark --benchmark arxiv-2603.20710-lemma-2.3
~~~

Configure a key privately from an interactive terminal, or use VS Code's **Workflow: configure OpenAI API key** task:

~~~bash
python -m workflow.response_call configure-openai
~~~

The prompt hides input, checks access to the selected model using its metadata endpoint, and saves the key in the ignored `.secrets/openai.key` file with owner-only permissions. The setup check does not generate model tokens or launch an experiment. Use `--model MODEL_ID` to check a different model; this does not change run defaults. Restricted keys need permission to read model metadata for the setup check.

The saved project key takes precedence over OPENAI_API_KEY in the environment. Both the CLI and dashboard read it automatically; the dashboard detects a newly saved key on its next refresh. Delete the local file to resume using the environment key. The key is never returned to the browser or included in run configuration. Check access again with `python -m workflow.response_call check-openai`.

Then explicitly request a live attempt:

~~~bash
python -m workflow.response_call run --backend openai --model gpt-4o-mini --rounds 3
~~~

Defaults: ten feedback rounds, 16,000 output tokens per call, **zero simulator calls**, seed 2026. Runs continue after verification by default, with a hard cap of ten iterations. Select early stopping explicitly when desired. A completed run may still contain unfinished proofs; inspect its verification status. Provider errors, refusals and truncated responses preserve available records.

## Verification contract

The public packet includes definitions, the fixed goal, assumptions and allowed proof language. Reference proofs are withheld. A structured lean4 certificate contains a target_id and tactic body. The agent cannot supply a replacement theorem statement or additional hypotheses.

[verification.py](verification.py):

1. Binds the certificate target ID to the repository-owned packet. Narrative wording is logged separately and cannot change the theorem or its hypotheses.
2. Accepts only the documented tactic/identifier subset. Commands, imports, comments, strings, new axioms, sorry, admit, native_decide, IO and metaprogramming are rejected.
3. Inserts the body into a fixed declaration and invokes the actual pinned Lean compiler.
4. Requires successful checking and a #print axioms audit containing only the standard foundations propext, Classical.choice, and Quot.sound.
5. Records exact source, source hash, compiler version, exit status, diagnostics, duration and axioms.

Limits: 30 seconds wall time, 2,048 MB Lean memory, heartbeats, bounded source size and bounded captured diagnostics. The compiler receives a minimal environment without API credentials. The proof language currently supports the initial algebraic targets; adding targets includes reviewing their specifications and allowed tactics.

**Failed** means the attempted proof did not check; it does not refute the theorem. Unavailable, timeout, rejected and formalization_pending never count as verification. **Verified** applies only to the fixed formal target, not every sentence of accompanying prose.

## Feedback and records

Multi-agent: **CA → SA → Lean → record → repair → SA …**. Single-agent: **CA → Lean → record → self-revision …**. Both receive identical public statements and configured caps. Compiler diagnostics, previous gaps and claimed repairs feed the next revision. See [runtime.py](runtime.py), [schemas.py](schemas.py) and [backends.py](backends.py).

Each run records:

| File | Contents |
| --- | --- |
| manifest.json | Configuration, public packet and hashes, dependencies and Lean toolchain. |
| events.jsonl | Prompts, schemas, raw responses, usage, checks and errors. |
| iterations.jsonl | Claims, assumptions, prose and Lean attempts, critiques, gaps, repairs, verification and scores. |
| agent_evaluations.jsonl | One self-contained training record per model call: role, claim, assumptions, proof, gaps, repairs, output hash, evidence-based score, progress, tokens and response time. Failed calls remain visible. |
| proof.lean | Standalone source for the latest accepted proof body, successful or failed; absent when the latest attempt supplied no accepted body. |
| lean-verification.json | Latest checker result and compiler diagnostics. |
| summary.json, report.md | Final outcomes and human-readable report. |
| reviews/, summary_adjudicated.json | Independent reviews stored separately from original records. |

Every iteration's complete source remains in its verification record. Recheck a saved attempt without trusting its stored success flag:

~~~bash
python -m workflow.response_call verify-lean "workflow/runs/<run-id>" --iteration 2
~~~

Rechecking uses the current trusted specification and rejects changed packets. Historical reproduction requires the recorded source and toolchain.

## Evaluation

| Score | Evidence |
| --- | --- |
| 0 | No prose attempt and no successful formal proof. |
| 1 | An attempted prose or Lean proof, not yet independently established. |
| 2 | Independent review confirms a specific prior mathematical gap was repaired. |
| 3 | A fresh Lean check verifies the unchanged fixed target, or independent review validates a complete proof. |

Automatic score 3 requires an in-process checker receipt bound to the exact proposal and result; a serialized success flag cannot create that receipt. Stored reports retain historical outcomes, and verify-lean reruns the checker. Reviews bind to run, iteration and proposal hash. They can supersede the displayed score without deleting original evidence; reviewers are responsible for their attestations.

A scripted proof can be checked by Lean, but that score says nothing about an AI's discovery ability. These easy targets validate integration before evaluating harder reasoning.

### Evaluate each agent at every iteration

New runs open on the dashboard's **Evaluation** tab. Each action has its own assessment and usage record. CA and Repair use the proof rubric above. SA uses a separate rubric:

| Score | Skeptic evidence |
| --- | --- |
| 0 | No usable critique, or independent review dismisses all reported gaps without another supported finding. |
| 1 | A critique is recorded, but its mathematical diagnoses remain unconfirmed. |
| 2 | Correctly detects an exact target/assumption mismatch, or independent review confirms some findings. |
| 3 | Independent review validates all gap findings (or explicitly validates an empty-gap assessment), and packet checks are correct. |

A failed Lean check does **not** confirm a skeptic's diagnosis. A successful Lean check establishes the formal proof outcome, but does **not** confirm each claimed repair or prove that the skeptic caused the success. The Review tab lets a reviewer confirm/dismiss each skeptic gap, attest a no-gap assessment, and confirm specific prior repairs. Select **Evaluate the proof outcome** to change the proof assessment; reviewing the skeptic alone preserves it. Reviews bind to the exact proposal and critique hashes. Unreviewed, confirmed and dismissed findings stay separate; precision is reported only over reviewed findings.

Every action records a score rationale and dimensions such as target/assumption preservation, proof changes, gap IDs linked to repairs, and per-call token counts/time. Repair compares with the previous proof attempt; SA compares with the previous critique. Changes may improve, stay flat or regress. An increase is labelled confirmed only when the new score has independent evidence. These ordinal differences are descriptive, not a continuous reward or a causal estimate. Provider failures are unscored; invalid structured output scores zero for usability. Missing token metadata is unknown rather than zero.

The dashboard's **Agent results** tab presents each iteration in order: **CA's claim, assumptions and proposed proof with its proof score → SA's assessment, gaps and suggested repairs with its critique score → Lean's verification result with its own pass score**. Later proposals are labelled Repair, and each stage includes its score rationale and evidence. A table compares the three outcomes across iterations. Failed calls and incomplete attempts remain inspectable; historical actions without role assessments stay unscored.

CA/Repair and SA retain their separate 0–3 rubrics. Lean has a **binary verification pass score**, not a model-performance score: **1/1** when the saved result reports a successful compiler run, kernel check and axiom audit; **0/1** for rejected submissions or conclusive compiler failures; **unscored** for missing proofs, unavailable tools, timeouts, truncated diagnostics, incomplete records or historical non-Lean checks. This display-only summary of the saved verification record does not re-run Lean, award a proof score, or modify training records. A failed proof check does not refute its mathematical claim. These different scores are not added together.

Single-agent runs explicitly show that SA was not run, with no invented skeptic score. Comparisons aggregate model-role outcomes separately by mode, backend and model. No extra model calls are used for evaluation, so the configured budget remains unchanged.

The original JSONL export is immutable. To produce a separate dataset that incorporates independently validated reviews:

~~~bash
python -m workflow.response_call export-training "workflow/runs/<run-id>" --reviewed --output "workflow/runs/training-reviewed.jsonl"
~~~

Omit `--reviewed` for the original automatic assessments. Existing destinations are rejected to preserve records. Historical runs without per-agent records remain available with their original iteration scores; new agent scores are not fabricated for them. See [agent_evaluation.py](agent_evaluation.py) for the versioned rubric and [evaluation.py](evaluation.py) for review validation.

~~~bash
python -m workflow.response_call review-template "workflow/runs/<run-id>" --reviewer "Independent reviewer"
python -m workflow.response_call review "workflow/runs/<run-id>" "<completed-review.json>"

# Optional after useful formal targets are established:
python -m workflow.response_call compare --backend demo --trials 1 --rounds 2
~~~

Paired trials share target, model, seed and caps. Multi-agent mode spends calls on critiques; single-agent mode can spend them on more proposals. Both arms continue after success by default; use --stop-on-verified for early stopping. No arm exceeds ten iterations. Compare actual calls, tokens, checker time, failures and formal success. A few descriptive trials do not establish multi-agent superiority. The trial seed labels paired trials and is not sent to the model; reproducible model sampling is not guaranteed.

## Dashboard

~~~bash
python -m workflow.dashboard --port 8766
~~~

Open **http://127.0.0.1:8766**, or use VS Code's **Workflow: management dashboard** task. The dashboard shows Lean availability, formalization milestones, target selection, attempt history, compiler errors, axiom audits, source, reviews and exports. Historical SymPy runs remain archived finite checks and are never relabelled as Lean results.

The server is local-only, with one worker, at most four queued/active jobs and a one-hour timeout. Cancellation preserves records; restarted unfinished jobs are interrupted and never automatically retried. Use --data-dir for a different run collection. API keys remain on the server, loaded from private local configuration or its environment.

Mathematical prose uses locally bundled [KaTeX](https://katex.org/docs/autorender.html): $…$, \(…\), $$…$$, \[…\], aligned equations and matrices. Lean source, ordinary code, raw JSON and exports retain literal text. Long equations scroll within their panels. See [web/](web/).

## Research direction

1. Review the exact observation model and formal goals. Extend the algebra to finite weighted graphs and first-passage/return processes.
2. Formalize the selected published lemmas as substantial benchmarks. The original [Lemma 2.3 statement](https://arxiv.org/html/2603.20710v1#S2.SS2) is retained; its spectral/controllability proof is not yet formalized.
3. For known finite connected graphs with all-time observations, determine which partial observation sets identify hidden potentials. Prove reconstruction lemmas or construct valid counterexamples; necessity of Two-Points Condition or unique continuation must be proved.
4. Derive and formally verify a reconstruction procedure, then prove stability under a specified noise model and observation horizon.
5. Separately, train an inverse model using forward-simulation data and compare it with the mathematical results. The [simulator adapter](simulator.py) remains available for explicitly enabled diagnostic probes, not proof certification.

## Checks

~~~bash
python -m unittest discover -s workflow/tests -v
cd workflow/lean
lake build
~~~

The suite includes real compiler success/failure, fixed-target enforcement, hole/axiom rejection, credential separation, feedback routing, early stopping, scoring, record preservation and dashboard lifecycle. It requires the pinned Lean compiler; missing Lean is a failed prerequisite, not a silently skipped proof test.

Optional Chromium checks:

~~~bash
python -m pip install -r workflow/requirements-dev.txt
python -m playwright install chromium
python -m workflow.tests.browser_dashboard_smoke
python -m workflow.tests.browser_math_smoke
~~~

Browser jobs and synthetic reviews use temporary directories. Screenshots go under the ignored run directory. No live model API calls are made.


## Benchmark campaign management (v2)

The [frozen q contract](q_problem.json) fixes first positive-time passage observations, known graph/masses/conductances, admissible nonnegative potential, and a finite observation horizon. It is a non-executable research reference. No campaign transfers results to hidden-q research.

The dashboard's **Benchmark** library exposes all public packets and the frozen contract. **Launch experiment** now supports a full five-task development suite, per-role OpenAI model identifiers (CA/repair, SA, optional verification adviser), output allowance, ten iterations, and two budget policies. Save/load launch settings in your browser; launch and cancel campaigns through the persisted job queue. API keys remain server-side. Blank author/skeptic overrides inherit the default model; a blank adviser disables that extra model call. Models must support the existing structured-output API and the chosen output allowance. Other providers are not yet implemented.

- **Iterations:** each arm gets up to the specified number of attempts. Different roles mean different call counts.
- **Calls:** both arms receive the same call ceiling, `(2 + adviser_enabled) * rounds`; the single-agent arm can use more attempts.

Both policies continue refinement after success by default and report actual usage. Neither can exceed ten iterations; --stop-on-verified restores optional early stopping. Neither guarantees equal monetary cost. The CLI retains call matching by default for compatibility; the frontend defaults to ten equal iterations. The model output allowance is configurable up to 131,072 tokens; provider-specific limits still apply. Prose accepts up to 200,000 characters. The executable Lean proof body remains bounded to 16,000 characters with the existing compiler limits and tactic allowlist.

### Development suite and review status

[research_suite.py](research_suite.py) provides five fixed tasks: affine injectivity, two-measurement uniqueness, a sum-observation counterexample, invalid-cancellation repair, and formalization of a supplied valid argument. A campaign checks every evaluator-only reference proof with the pinned Lean compiler before calling a model. The references are excluded from live prompts. Scripted demo mode deliberately uses fixtures and is never evidence of discovery.

These are small calibration tasks, not a novel or held-out research leaderboard. The affine tasks are correlated and should not be counted as independent research results. Specifications have implementation review and machine-checked references; **independent human mathematical review is pending**. This status is visible in the frontend. A formal proof validates its exact statement, not the intended interpretation or the supplied prose.

~~~bash
python -m workflow.response_call suite-check
python -m workflow.response_call suite --backend demo --rounds 10 --budget-policy iterations --trials 1
# Live: choose supported models and configure a valid key first.
python -m workflow.response_call suite --backend openai --model gpt-4o-mini --rounds 10 --budget-policy iterations --trials 1
~~~

### Persistent proof ledger and richer evaluations

Every completed iteration snapshots its proof ledger, also exported as `proof-ledger.json`. Repair receives the full ledger: previous attempts, all reported obligations, claimed repairs, and previously verified supporting milestones. A failed subsequent attempt cannot erase a verified milestone. Milestones must match repository-listed public targets and independently pass Lean; arbitrary lemma text cannot acquire proof credit. The two-measurement task lists affine cancellation as a supporting milestone, without claiming it proves the entire target. Ledger gaps remain unconfirmed unless reviewed separately; a successful final theorem does not retrospectively validate every critique.

The **Ledger** tab shows persistence and the best verified attempt. **Agent results** exposes each agent's exact input and output, input/output hashes, configured model, token counts, latency, and role-specific evidence. The optional verification adviser predicts success before seeing the current compiler result. Its prediction is compared only against conclusive checker outcomes; uncertainty, timeout, missing certificates and infrastructure failures do not become mathematical mistakes. Its explanations remain unreviewed and cannot award proof scores.

Comparisons include task-level results, per-role/model groups, verified outcomes by iteration, first-verification time/calls, repeated attempts and verified milestone counts. Pair matching includes role settings and budget policy. Original run evidence remains immutable; human review overlays are revalidated separately. The suite runner checkpoints its aggregate after every run and marks incomplete campaigns explicitly. No causal contribution claim is inferred from later success; checkpoint intervention/replay experiments and held-out task families remain future extensions.


## Readable results and checking stages

The frontend typesets the suite statements, frozen-problem notation, delimited LaTeX, and recognizable simple algebra. Agent prose, critique, repair notes and ledger descriptions use the same renderer. Raw Lean, compiler JSON, and original records stay available in collapsed technical disclosures. If a historical agent returned Lean code in the prose field, the UI explicitly says no written explanation was provided; it does not invent one. New prompts request prose and equations separately from the executable certificate.

Run details show the workflow mode and completed calls by role. Single-agent baselines intentionally omit SA, with a link to the paired multi-agent run where available. The verification adviser is a model making predictions; the Lean checker is separate software. A preflight rejection is labelled **Submission blocked before Lean**, while compiler failures, missing certificates and axiom-audit failures have separate explanations. A checker observation is not automatically a confirmed mathematical gap.

The version-3 proof-language contract is shared between prompts and the verifier. Simple local names introduced by `intro`, `have` and `let`, plus Lean's implicit `this`, are accepted; commands, metaprogramming and unknown global lemmas remain blocked. Lean checks binding, types and proof completion. Revised packets have new hashes; saved historical runs are never retroactively upgraded or silently compared with revised conditions.


## Formal target binding and progress (v3)

The formal certificate's `target_id` selects a repository-owned theorem. The agent supplies only its tactic body. Prose claim/assumption text is retained exactly for review; literal differences no longer block the compiler and never change the formal goal. Verification records include `narrative_alignment` with literal matching flags and `semantic_equivalence: not_assessed`. A Lean pass establishes only the fixed formal target, even if the prose is inaccurate. SA is no longer automatically rewarded for detecting harmless wording differences under this contract. Historical packets keep their earlier rubric and provenance.

Each new iteration records `progress_evidence`: whether Lean ran, whether the certificate repeated, newly verified supporting milestones, and whether the full goal was proved. Reaching the compiler is an interface improvement; it is not a mathematical proof milestone. The frontend shows these distinctions in Agent results and the Ledger tab. Repairs are prompted to change strategy when the same certificate or obstacle recurs. No synthetic percentage-of-proof-complete score is assigned.

`--reasoning-effort low|medium|high|none` is available for compatible models and in the launch form. Leave it empty for provider defaults or nonreasoning models. Settings are recorded in manifests/summaries and included in comparison matching. Example live attempt:

~~~bash
python -m workflow.response_call run --backend openai --mode multi --benchmark bench-two-measurements --model gpt-5.1 --verifier-model gpt-5.1 --reasoning-effort high --rounds 10 --budget-policy iterations --max-output-tokens 32768
~~~

This is a different model/configuration from the earlier gpt-4o-mini pilot, so any gain is not a controlled estimate of the benefit of multiple agents. Reference proofs remain withheld. Successful attempts are rechecked using the exact recorded certificate and the fixed specification.


## Continued refinement after verification

All runs have a hard ceiling of **10 iterations**, including single-agent call-matched baselines. By default, success does not terminate the loop. CA/repair continues auditing the explanation, simplifying the proof or proposing independently checked alternatives; SA and the optional verification adviser continue participating in each iteration. Repeating a valid proof is recorded but is not labelled new mathematical progress. Provider errors, cancellation and the dashboard wall-clock limit can still stop a run before the cap.

The first accepted certificate is retained in `verified-proof.lean` and `verified-checkpoint.json`. Every later repair receives this checkpoint. The ordinary `proof.lean` and latest verification record still describe the latest attempt, including failures; they cannot overwrite the retained successful proof. Run summaries distinguish `has_verified_proof` / `verified_iteration` from the latest score. Comparison success counts include a verified proof from any iteration, while the final score still describes the last attempt.

The frontend's **After a verified proof** selector defaults to **Continue reviewing and refining**. Choose **Stop on first verified proof**, or pass `--stop-on-verified` in the CLI, to use the previous early-stop behavior. `--rounds` accepts 1 through 10; call matching may grant the single-agent baseline more attempts than the selected rounds, but never more than ten.


## Inspect CA revisions

In run details, select iteration 2 or later and click **Compare revisions** on the CA/Repair card, or open the **revisions** tab. The default baseline is the preceding recorded iteration; the selector can compare against any earlier recorded attempt.

The comparison shows the recorded role, call ID, model, and checker outcome on both sides. It marks which proposal fields changed, typesets the two written proofs side by side, and highlights exact added/removed Lean lines with old/new line numbers. Expand **Highlight exact prose changes** for a textual diff or **Feedback supplied to this revision** for the recorded request feedback. Claimed repairs remain explicitly labelled as agent assertions. Unchanged prose or certificates are called out; neither textual changes nor self-reported repairs are credited as mathematical progress.

CA names the author role. Later `Repair` actions are fresh model calls using that role's configured model, previous proposal, feedback, ledger, and any retained verified checkpoint. The UI compares saved outputs without rewriting them or launching additional model calls. Historical actions without request input display that limitation instead of reconstructing missing context.

## Feedback-driven conjecture repair

The discovery runner now uses an explicit repair controller ([repair_feedback.py](repair_feedback.py)):

1. Extract the first actionable Lean errors, retaining CA and formalizer results separately.
2. Ask for a structured repair hypothesis: diagnostic, cause, concrete change, expected check. This reflection is never scored as correctness.
3. Build application schemas from the checked lemma signature, constraining argument counts and result names. Render the model-selected substitution into explicit hypothesis types.
4. On a failed attempt, probe at most three substituted hypotheses with Lean per role. These checks establish consequences of the original frozen assumptions only; they do not validate a supplied local proof name, the complete application, or the research target. Failed probes are inconclusive, not counterexamples.
5. After repeated diagnostics/plans, or three local attempts, request a fresh strategy without pasting the previous proof into the prompt. Preserve a bounded memory of failed substitutions, with the warning that failure in one context does not make a substitution impossible.
6. Avoid recompiling identical failed plans within a session process. Retain every model attempt and its budget charge; record cache use in the check trace.
7. Save the brief, original author output, repair intent and observable assessment in each iteration. Reports and the dashboard expose these separately from proof verification.

The 30-loop and model-call limits are unchanged. Diagnostic probes add at most six Lean checks per loop (three CA, three formalizer), not extra model calls. This implements inference-time search and feedback memory; it does not update model weights. The historical 30-loop experiment is unchanged. Synthetic regression tests establish the controller behavior and actual Lean checks; they do not establish an improved live-model success rate. A fresh bounded experiment is needed for that measurement.

### Paired live repair experiment

Run `python -m workflow.repair_experiment SOURCE_RUN --model MODEL` to compare raw feedback with the repair controller on the historical c011 failure contexts (source loops 2, 13, 30). The current pilot expects the original c007/c011 frozen statements and their provenance. It imports the verified parent and starts each arm from the same saved failure, without supplying a target proof.

The design has six arms, five proof loops and ten model requests per arm: at most 30 loops and 60 requests in total. Each arm stops when checked reuse succeeds. Conditions alternate order across the three pairs; both use the same model, typed schema and output-token limit. The control receives raw prior output/compiler feedback; the treatment adds the repair controller and bounded obligation probes. `--reasoning-effort` can be supplied for a compatible reasoning model. Access must be checked before starting the campaign.

The comparison report counts new c011 results only; the imported parent theorem is not an experimental success. Source context is labelled iteration 0 with its original run and iteration recorded. These three contexts concern one elementary target and are not independent mathematical problems. Use the results to diagnose recovery behavior, not to claim a general mathematical success rate or isolate the contribution of each controller component.

### Scope-aware lemma assembly

Structured applications now pass through [application_scope.py](application_scope.py) before rendering. The supported insertion sites are closed top-level boundaries in a linear plan. A nested `have` becomes available only after its proof block ends; facts introduced inside that block do not escape. Applications must precede goal-closing tactics, use existing scalar/proof names, and introduce a fresh result name. Branching or unsupported binding patterns require a simpler plan; the scope checker is deliberately conservative and is not a Lean parser.

When a misplaced application has an eligible later site, the assembler may move it there, provided it does not cross a use of its result in a tactic or another application. Arguments, supplied proofs and the frozen theorem are unchanged. Applications sharing a site retain their listed order. Each move is recorded as `scope_placement`; agent evaluations mark `assembly_assisted`. Unrepairable placements return structured `application_scope` diagnostics with missing names, available names and eligible later positions. Original model outputs remain in the iteration record.

Scope validity does not imply type correctness or proof success. Replaying the 57 model plans from the GPT-4.1 comparison found 29 scope rejections, 15 other interface rejections and 13 placement-accepted plans before automatic placement repair. Three historical plans were rechecked after placement-only corrections; all still failed Lean because additional proof/type errors remained. One inspected failure required algebraic normalization to match the lemma's expected equality type. No new model requests were made, and the historical experiment was not modified.

### Incremental checked obligations

The discovery runner now retains per-target obligation memory via [incremental_proof.py](incremental_proof.py). Each CA/formalizer call checks at most one new hypothesis of the first model-selected lemma application using bounded `grind`. Successfully checked consequences are saved with the frozen-context fingerprint, exact statement, proof and source hash. Cached proofs are rechecked before use; failed obligations are not promoted. This replaces the earlier unretained multi-obligation probe pass in discovery.

The next model request includes the first unresolved obligation and retained facts. Once every hypothesis is checked, the assembler reconstructs local bridge proofs in the original frozen context and applies the checked parent lemma. It tries `exact` on that application result, then a bounded `grind` completion. The complete certificate must pass Lean and the axiom audit, and reuse requires a reference in the compiled proof. This is tool-assisted proof assembly: model-selected substitutions are retained, but model-local names and ordering are not trusted. Only the first application is processed in this initial implementation; more complex dependency graphs remain future work.

A valid target proof without compiled reuse remains a separate `verified_reuse_pending` checkpoint. Subsequent failure cannot erase that proof. Diagnostic metadata is kept outside successful verification receipts to preserve their integrity binding.

Validation includes persisted-memory replay, altered-context invalidation, tampered-proof rejection, false-obligation rejection and authoritative final receipt checks. The first live incremental pilot used GPT-4.1 and stopped after four loops/seven requests with checked reuse. Its original model plan failed, then incremental assembly produced the verified certificate. This is one elementary recovery case, not a measured general success rate, autonomous novelty discovery or evidence that reuse was mathematically necessary.

### Executable q-research tests

The q-research model now selects a graph preset and two six-entry integer tick vectors (each tick 0..8), rather than supplying symbolic potential expressions. The server deterministically converts ticks into rational potentials within each vertex's admissible capacity. Edge weights are 1/8; the second vector changes only hidden vertices, so observed q stays fixed. Unused trailing entries are explicitly ignored. This is a restricted experiment interface, not coverage of arbitrary graph weights.

Every iteration executes the model-selected case and an independently labelled fixed control. Controls cycle through hidden symmetry, insufficient observation horizon, and detection at time three. They are not credited as model-designed tests or as executions of rejected requests. Each test records an ID, origin, materialized concrete inputs, execution status, both exact first-passage arrays and the first differing observation. The report separates executed tests from rejected requests. Authoritative evidence metadata always marks graph theorems unverified and exhaustive enumeration/formal graph proof as absent.

The global limits remain 30 iterations and 60 model requests. Finite-case equality does not prove all-time equality or universal uniqueness, and repeated control executions are not independent experiments.

## Hidden-q through the original agent workflow

The benchmark `q-hidden-potential-research` uses the existing LangGraph CA → SA → verification agent → software checks → CA repair pipeline. It is not the deterministic recovery validation and not the earlier standalone q-discussion runner. Every role request/response, contemporaneous role score, executed simulator request and milestone Lean check is saved in the normal run artifacts and displayed in Agent results.

The packet imports only the known graph, observed q, boundary probabilities and Monte Carlo estimates from `forwardSimulation/default-run.json`. It withholds the stored hidden q, complete kernel and killing vector. The saved simulator horizon 17 corresponds to the research question's T=9. The data are one example, not a generic proof. Three registered component statements are available for CA proof submission; their statements and binder scaffolds are supplied, not their reference proofs. Full recovery and stability still require a complete argument and formalization.

For this research benchmark only, the cap is 30 iterations (other fixed benchmarks retain their ten-iteration limit). With all three roles enabled there are at most 90 model requests. After the initial live checkpoints exposed discussion without checks, the author schema was tightened: one admissible paper8 numerical request is required per author revision, and a listed milestone proof is required while milestones remain unverified. Simulator comparisons and milestone proofs remain separate from certification of the whole theorem.

`resume_workflow` resumes a stopped classic run from its saved state and event reservations; interrupted iterations and pending model requests remain charged. It refuses a changed benchmark packet. The same run can therefore continue after an implementation fix without resetting the user's budget. It must only be used after the previous process has stopped.

```powershell
.\.venv\Scripts\python.exe -m workflow.response_call run --backend openai --mode multi --pipeline classic --benchmark q-hidden-potential-research --model gpt-4.1 --verifier-model gpt-4.1 --rounds 30 --budget-policy iterations --max-output-tokens 10000 --max-simulator-calls 60
```
## Structured hidden-q proof

The exact original hidden-q reconstruction target has a complete modular Lean proof in [HiddenQStructured.lean](lean/HiddenQStructured.lean). See [the proof report](runs/q-structured-proof-20261130/report.md) for its guarantees, provenance and relation to the capped agent campaign.

Run a fresh compilation and axiom audit from the project directory:

```powershell
.\.venv\Scripts\python.exe -m workflow.check_hidden_q --require-full --report workflow/runs/q-structured-proof-20261130/report.json
```

The [checker](check_hidden_q.py) generates the unchanged specification, rebuilds all proof modules in a temporary directory, and requires a closed proof of exactly `MathAILab.HiddenQRecoveryGoal`. A conditional assembly lemma cannot pass as the full theorem. This command is local and makes no model API calls.
