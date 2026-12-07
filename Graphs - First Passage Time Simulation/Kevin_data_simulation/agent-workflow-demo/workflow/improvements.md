# Mathematical workflow evaluation and improvement plan

29 November 2026, Pacific time. Experiment records use UTC dates beginning 30 November.

**Implementation update:** The initial guided workflow, critique calibration, and checked supporting-lemma reuse are now implemented. See [implementation results](implementation_results.md) for the changes, tests, development failures, two successful offline replays, and a fresh live theorem verified in two model calls. The pilot and recommendations below are retained as the pre-implementation baseline.

## Recommendation

Keep Lean as the authority for formal correctness, but replace the unconditional author–skeptic–rewrite cycle with a controller that chooses the next action from the actual failure. The immediate priority is making mathematically meaningful proposals reach Lean. The longer-term priority is decomposing the hidden-potential problem into reusable, independently checked mathematical obligations.

The live pilot completed **four OpenAI runs, 18 iterations, and 24 model calls** on two problems unrelated to potential recovery. None produced a verified model-generated proof. Of the 18 attempts, **12 were rejected before Lean, five supplied no certificate, and only one reached the compiler**. One skeptic repeatedly disputed a valid construction; a later author revision became mathematically incorrect. These observations support improving formalization, critique validation, and stagnation handling before spending on longer conversations.

This is a diagnostic pilot using the project's existing `gpt-4o-mini` default, not a comparison of current frontier reasoning models. It does not establish that single-agent or multi-agent systems are generally superior. The architecture recommendations below are proposals; the workflow design and benchmark prompts were not changed for these runs.

## What was run

The supplied key was validated and saved through the project's existing credential helper. Both paired experiments used the live OpenAI backend. The five development reference proofs passed the pinned Lean 4.35.0 checker before the pilot. Reference proofs were not supplied to the model agents.

### Problems and budget

1. **Repair invalid cancellation.** In an arbitrary field, assume `a ≠ 0`, `c ≠ 0`, and `a*(b*x+c)=a*(b*y+c)`. Prove `b=0 ∨ x=y`, without assuming `b ≠ 0`. The supplied defective argument incorrectly uses `c ≠ 0` to cancel `b`.
2. **Construct a counterexample to injectivity of a sum.** For every field, construct `x,y,u,v` with `x+y=u+v` and `x ≠ u`.

Each problem received one single-author run and one author–skeptic run. The settings were `--rounds 3 --budget-policy calls --trials 1 --max-output-tokens 4096`, with simulator calls disabled and no optional model-based verification adviser. Each arm had six model calls: six proposal iterations for the single author, versus three proposal–critique iterations for the multi-agent arm. Across both problems this gives 18 iterations, within the requested approximate cap of 20. The existing ten-iteration per-run limit did not need modification.

Equal call counts are only one budget control: input lengths, token usage, latency, and actual prices can differ. The single arm ran first in each pair. The stored seed labels a pair but is not passed to the model API; these are not reproducible seeded model samples. One trial per problem cannot support statistical rankings.

### Results

| Problem | Mode | Iterations | Calls | Rejected before Lean | No certificate | Reached Lean | Verified | Input / output tokens | Seconds |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Cancellation repair | Single | 6 | 6 | 4 | 2 | 0 | 0 | 22,524 / 2,537 | 39.40 |
| Cancellation repair | Author + skeptic | 3 | 6 | 3 | 0 | 0 | 0 | 17,994 / 2,211 | 30.40 |
| Sum counterexample | Single | 6 | 6 | 2 | 3 | 1 | 0 | 24,049 / 1,970 | 28.23 |
| Sum counterexample | Author + skeptic | 3 | 6 | 3 | 0 | 0 | 0 | 17,011 / 1,918 | 26.13 |
| **Total** | | **18** | **24** | **12** | **5** | **1** | **0** | **81,578 / 8,636** | **124.17** |

All model calls supplied token metadata. Total reported usage was 90,214 tokens. At the published GPT-4o mini rates of $0.15 per million input tokens and $0.60 per million output tokens, treating all input as uncached gives an estimated **$0.01742**, about 1.74 US cents. This is a token-based estimate, not an account invoice; any cached-input discount would lower it. The official model page currently marks this model as deprecated, although the account accepted these requests. A subsequent model comparison should use available, pinned models and retain a separate record of the configuration. [OpenAI model documentation](https://developers.openai.com/api/docs/models/gpt-4o-mini)

Evidence: [cancellation comparison](./runs/comparison-e3102d5c8b0b/comparison.md), [counterexample comparison](./runs/comparison-45066205ffa7/comparison.md), and [computed metrics](./runs/live-pilot-analysis-20261129/metrics.json). A run marked `completed` means its execution finished; it does not mean the theorem was proved.

### Three concrete failure patterns

**1. Repair spent its budget on the proof interface.** The cancellation runs generated comments, Lean 3-style syntax, unavailable lemma names, and invalid binders. Neither arm reached Lean. The counterexample single-author run reached Lean once, but the compiler reported an unintroduced `K`, indentation/command errors, and unfinished goals. Later iterations abandoned the certificate. The restriction messages were already present in the prompts and feedback, so merely repeating those messages did not resolve the problem.

**2. Critique introduced a false mathematical objection.** The counterexample author initially chose, in an arbitrary field,

\[
x=1,\qquad y=1,\qquad u=0,\qquad v=2.
\]

Here `2` denotes `1+1` in that field. The sums agree and `1 ≠ 0`, including in characteristic two. The skeptic nevertheless repeatedly treated the construction as an example in one field rather than a uniform witness. By iteration three the author had changed its construction to one with `u=x` and erroneous algebra. The skeptic then invoked a “trivial field,” which is not a permitted field under this target. This sequence is evidence of a harmful feedback pattern, not a controlled causal estimate of the skeptic's effect.

I independently formalized the **original** witnesses against the unchanged target:

```lean
intro K inst
exact ⟨1, 1, 0, 2, by constructor <;> grind⟩
```

Lean verified this separate analyst-written proof with the standard axiom audit. It establishes that the witnesses work under the formal target's assumptions. It does **not** turn the model's invalid certificates into successes, and the original run scores remain unchanged. [Separate witness check](./runs/live-pilot-analysis-20261129/witness-check.json)

**3. Current progress indicators conceal stagnation.** In the multi-agent cancellation run, iterations two and three used the same certificate after whitespace removal, but the stored repeated-certificate count was zero. All six skeptic actions received the same provisional score of 1. That score correctly withholds mathematical endorsement, but does not expose the difference between useful critique, a false objection, and a repeated request for more prose. The single-author counterexample scores fell from `1,1,1` to `0,0,0` when it stopped supplying a proof attempt.

## What the workflow already does well

The current system has useful foundations: fixed theorem statements, explicit proof-language contracts, a pinned compiler, axiom auditing, saved prompts and outputs, per-call token records, separate critique and proof scores, preserved verified checkpoints, and a persistent within-run evidence ledger. It distinguishes preflight rejection, compiler failure, missing proof, and verified proof. These distinctions should survive any redesign. See [verification](./verification.py), [runtime](./runtime.py), [role evaluation](./agent_evaluation.py), and [ledger](./ledger.py).

The missing capability is not simply “memory” or “verification.” The ledger exists, but it is mainly local to a run. Lean checking exists, but most live attempts never reached it. Milestones exist, but only a small, repository-listed set can be submitted. The next changes should extend these working pieces.

## What is lacking

| Gap | Evidence or consequence | Proposed change |
| --- | --- | --- |
| Formalization support | 12 preflight rejections; one failed compiler attempt | Separate mathematical planning from certificate construction; supply a checked Lean 4 interface example on an unrelated task; expose the actual local context and available declarations |
| Feedback routing | A full skeptic call occurs before every Lean check | Run deterministic submission checks first; distinguish syntax, scope, unavailable premise, mathematical obligation, and uncertain interpretation |
| Critique validation | Uniform witnesses were incorrectly challenged | Require each objection to name the exact claim, assumptions, and a test or counterexample; retain disputed claims until independently checked |
| Stagnation control | Repeated unsupported identifiers and near-identical certificates | Track error categories and parsed/canonical certificate identity; change strategy or stop a branch after a bounded number of repeats |
| Research decomposition | Fixed whole-goal rewriting; limited predefined milestones | Maintain a dependency graph of proposed lemmas, hypotheses, checked proofs, and unresolved obligations; recheck the composed main theorem |
| Cross-run improvement | Logged examples are not automatically retrieved or trained on | Build a versioned store of verified lemmas and validated failure lessons, with retrieval and regression evaluation |
| Evaluation sensitivity | Coarse ordinal scores; no controlled estimate of critique value | Add stage-specific rates, independently labelled critique tests, cost-to-first-proof, and matched ablations |
| Research-library access | Lean core only; no premise retrieval | Pilot a pinned Mathlib environment and retrieval over accessible declarations; verify compatibility before migration |
| Research scope | Current hidden-q contract excludes stability | Propose a new version aligned with the PDF, including reconstruction, observation horizon, and error criteria |

Do not fix rejection rates by removing target binding, axiom audits, or arbitrary-code restrictions. A richer proof interface needs a constrained worker and a final fresh check of the complete theorem.

## What the research literature suggests

These papers motivate mechanisms to test; their benchmark results do not predict performance on this repository or solve the absorption problem.

| Source | Relevant result or mechanism | Application here and limitation |
| --- | --- | --- |
| [LeanDojo / ReProver, 2023](https://arxiv.org/html/2306.15626v2) | Interacts with Lean proof states and retrieves accessible premises for tactic generation | Ground lemma suggestions in the installed library. A model should not have to guess theorem names. Integration and library version compatibility still need testing. |
| [DeepSeek-Prover-V2, 2025, section 2.1](https://arxiv.org/html/2504.21801v1) | Decomposes proofs into subgoals, solves them recursively, and composes the results | Build reusable lemma obligations and local repair. Borrow the decomposition pattern; its large training and search budgets are not reproduced by a few API calls. |
| [LeanAgent, ICLR 2025](https://arxiv.org/html/2410.06209v8) | Combines a theorem database, curriculum, progressive retriever training, and proof search | Start with checked cross-run memory and a family-based curriculum. Retrieval over saved results is an initial engineering step, not equivalent to the paper's model training. |
| [Du et al., multiagent debate, 2023](https://arxiv.org/pdf/2305.14325) | Multiple independently generated answers are revised after exchanging critiques | Test independent alternatives and limited cross-review. Consensus remains a model output, not proof certification. This differs from the current one-author/one-critic pipeline. |
| [Huang et al., ICLR 2024, sections 4–6](https://arxiv.org/html/2310.01798v2) | Examines failures of intrinsic self-correction; its GSM8K comparison finds debate below self-consistency when response counts are matched | Retain reliable external feedback and compare equal-compute alternatives. The result concerns the tested models/tasks, not a universal impossibility of useful critique. |
| [AlphaGeometry, 2024, authors' explanation](https://deepmind.google/blog/alphageometry-an-olympiad-level-ai-system-for-geometry/) | A language model proposes auxiliary constructions while symbolic deduction establishes consequences | Let agents propose graph lemmas, examples, and identities while exact tools check them. Geometry-specific training and deduction rules are not directly transferable to inverse problems. |
| [LeanDojo-v2, November 2026](https://arxiv.org/html/2611.09048v1) | Describes integrated data extraction, training, whole-proof generation, and tactic search through a REPL | Evaluate its components as possible infrastructure. It is a recent preprint; Windows and Lean 4.35.0 compatibility have not been tested here. |

Together these sources suggest a **search and verification system with selective critique**, rather than an assumption that every additional conversational round improves the mathematics. There is also an important distinction between improving an answer within one run, retrieving accumulated verified knowledge across runs, and changing model weights. The current project does the first and records material for the second; it does not train the models.

## Comparison of improvement options

Feasibility below refers to this codebase and a modest API budget. Effort is relative engineering scope, not a promised delivery date.

| Option | How it would work | Benefit | Main limitation | Feasibility and priority |
| --- | --- | --- | --- | --- |
| Longer fixed CA–SA loop | Increase rounds while keeping the current routing | Simple baseline; allows additional repairs | Repeats interface errors and can amplify false critique | Easy to configure; **low priority** until the interface works |
| Single author with dedicated formalization | Author proposes mathematics; formalizer targets the actual Lean context; compiler feedback returns directly to formalizer | Isolates whether failure is mathematical or syntactic | Extra formalizer calls must count in the budget; does not discover missing ideas by itself | **High**, small-to-medium change; first baseline to build |
| Adaptive skeptic | Invoke critique for a new mathematical claim, suspected assumption change, or unresolved semantic issue; use machine checks first | Spends critique on questions the compiler does not answer | Routing policy can miss useful critiques; needs ablation tests | **High**, medium change; recommended after baseline |
| Independent candidate search | Generate several independent proof sketches/certificates, check each, then repair promising branches | Reduces dependence on a single initial idea and repeated blocker | More candidates can be redundant; selection must use evidence | **High**, medium change; strong comparison arm |
| Lemma dependency graph and local search | Split a target into typed obligations, prove leaves, reuse checked nodes, and compose | Makes partial mathematical progress reusable and inspectable | Subgoal choice and statement correctness become new failure modes | **Medium**, substantial work; central research upgrade |
| Library retrieval and proof-state interaction | Search pinned declarations and apply tactics to explicit Lean goals | Reduces invented lemmas and supports richer mathematics | Mathlib/toolchain integration, process isolation, and retrieval contamination controls | **Medium**, substantial work; pilot before broad adoption |
| Persistent checked memory | Retrieve verified lemmas, accepted proof patterns, and independently validated failure lessons | Improves reuse across related tasks with a frozen API model | Bad summaries or benchmark leakage can spread errors | **High** for a small curated store; evaluate on held-out families |
| Fine-tuning or reinforcement learning | Train on validated state/action and proof data | Could improve domain-specific tactics or retrieval | 24 calls provide no adequate training dataset; needs compute and rigorous evaluation | **Low near-term**; defer |

### Proposed control flow

```mermaid
flowchart TD
    A[Versioned mathematical contract] --> B[Planner and lemma obligations]
    B --> C[Author or independent candidate]
    C --> D[Formalizer and submission checks]
    D --> E[Lean checker and axiom audit]
    E -->|Verified| F[Checked lemma store]
    F --> B
    E -->|Failure category| G[Budgeted action selector]
    D -->|Interface failure| G
    G -->|Local repair| D
    G -->|Different idea| C
    G -->|Semantic uncertainty| H[Skeptic with a specific objection]
    H --> I[Independent check or adjudication]
    I --> B
    F --> J[Compose and recheck final theorem]
```

For an initial controller, use explicit rules before learned routing: for example, at most two repeated attempts on the same interface blocker, then an alternative formalization or a stopped branch. Preserve successful proofs and useful witnesses. Whether these rules improve outcomes must be measured; the threshold is a proposed starting point, not an experimentally optimized value.

## How each agent should be evaluated

Use the existing ordinal scores for continuity, but display an evidence vector beside them. Do not add author, skeptic, and compiler scores into one total.

| Component | Useful measurements | Required evidence |
| --- | --- | --- |
| Conjecture author | Accepted statement rate; valid mathematical witness rate; distinct useful proof strategies; first-attempt formal success | A fixed specification, independent mathematical review, and Lean where formalized |
| Formalizer | Submission acceptance; successful elaboration; full proof success; calls/tokens to translate an already valid sketch | The same sketches across formalizers; fresh compiler results and semantic correspondence review |
| Skeptic | Precision and recall of genuine gaps; false objections on valid proofs; missed assumption changes; actionable repair rate | A blinded collection of correct proofs and seeded, labelled errors; independent adjudication of disputed diagnoses |
| Repair agent | Failure-to-success rate; preservation of valid claims; repeated-blocker rate; verified gain per token | Before/after artifacts and checker results; controls with checker feedback alone and with checker plus skeptic |
| Planner | Useful subgoals later used in a completed proof; dependency correctness; budget spent on dead branches | Checked dependency graph and successful composition, not the raw number of generated lemmas |
| Retriever | Accessible-premise precision; recall@k on labelled tasks; downstream proof success | Versioned library corpus and held-out theorem families |
| Optional verification adviser | Accuracy among non-abstained predictions and coverage; Brier score only if calibrated probabilities are added | Predictions recorded before Lean results; diagnostic explanations reviewed separately |
| Lean checker | Availability, timeout rate, axiom-audit outcome, and repeatability | Fresh compilation of the unchanged goal; this is infrastructure reliability, not an agent intelligence score |
| Whole workflow | Verified targets within a fixed dollar/token/time budget; time and cost to first verified proof; independently validated prose outcomes; regressions | Matched task families, multiple trials, recorded models/prompts/library versions, and uncertainty intervals |

Define critique precision as confirmed genuine findings divided by adjudicated findings, and report the review coverage beside it. Recall requires a known set of true defects, so it cannot be computed from the current unlabelled live critiques. An omitted critique is not automatically correct; a compiler failure does not confirm a skeptic's explanation.

For causal attribution, take the same failed candidate and compare separate repairs using (a) compiler feedback, (b) compiler plus the proposed critique, and (c) an independent candidate under matched budgets. Average paired outcomes across tasks and repetitions. The present pilot has no such intervention and cannot assign the later regression uniquely to the critic.

### A controlled self-improvement cycle

1. Store immutable attempts, proof states, model versions, dependency hashes, and checker evidence. Existing records provide much of this foundation.
2. Admit a reusable lemma only after formal verification, with its full assumptions and library version. Admit a critique lesson only after independent validation.
3. Separate development tasks from held-out families. Affine construction and affine formalization should remain in the same family split to avoid inflated generalization scores.
4. Propose one prompt, retrieval, or routing change at a time. Evaluate the old and proposed versions at the same token or dollar cap, preserving an independent-candidate baseline.
5. Promote changes only when they improve held-out outcomes without increasing false acceptance or regressions. Keep the prior version available for rollback.

This yields measurable system improvement with frozen API models. Updating model weights is a later experiment and should not be claimed merely because an agent rewrites its answer or the ledger grows.

## Reaching the actual hidden-potential problem

### Align the contract with the PDF

The source problem is [Computing Potential from Random Walk on Graphs](../../GraphRandomWalkWithAbsorption.pdf), especially section 2 on page 4. It fixes vertex masses to one, uses a unit discrete-time step, gives the graph, weights, and `q` on the observed set, and asks for reconstruction on the hidden vertices. Since the PDF defines `Z_T = {0,...,T-1}`, its observations on `Z_{2T} \ {0}` mean **times 1 through 2T−1**. It also asks for an explicit reconstruction-error decay rate as `T` increases.

By comparison, [q_problem.json](./q_problem.json) allows general known masses and step size, uses observations 1 through `T`, and explicitly excludes noisy recovery and stability. Generalization is not itself wrong, but it is a different research contract. A new version should explicitly map the conventions and restore the requested error question. The present run leaves that frozen contract unchanged.

The currently proved diagonal formula recovers `q` on the observed set. The PDF already supplies those values, so that result checks a basic connection but does not solve its main unknown. The workflow must distinguish this milestone from hidden-vertex reconstruction.

### A more useful mathematical work breakdown

1. **Observation semantics.** Formalize the substochastic kernel, cemetery state, first positive return, and unconditional first-passage probabilities. Pin the distinction between first hitting a target vertex and first returning to the entire observed set.
2. **First-passage to occupancy bridge.** Prove the appropriate renewal identities for the killed walk. A candidate relation is
   \[
   (K_q^n)_{xy}=\sum_{s=1}^{n}r(s,x,y)(K_q^{n-s})_{yy},\qquad n\geq1,
   \]
   using positive return when `x=y` and `(K_q^0)_{yy}=1`. Diagonal renewal then supplies the diagonal occupancy terms recursively. This is a proposed proof obligation, not a theorem certified in this project.
3. **Conditions on the observed set.** Audit precisely which geometric or observability hypotheses identify hidden vertices. Test graph symmetries fixing the observed vertices and short observation horizons before proposing universal recovery claims. A weight-preserving symmetry can motivate a pair of relabelled hidden potentials with the same observations; any claimed counterexample must satisfy the exact admissibility constraints and be checked.
4. **Constructive recovery.** Compare a boundary-control or spectral route with direct elimination on small graph families. Require an explicit algorithm, the data it needs, and a proof that it recovers the intended labelled potential. An optimization fit is useful as a numerical baseline but does not establish uniqueness or global convergence.
5. **Finite horizon and stability.** Separate finite-data identifiability, truncation error, and measurement noise. State the norm, graph-dependent constants, admissible potential class, and conditioning assumptions before proposing a rate. More time samples alone do not establish a stable inverse. A bound combining a noise term and a tail term is a research template until the inverse map's stability and the relevant tail estimate are proved.
6. **Composition.** Verify the dependencies together and have a mathematical reviewer check that the formal theorem still states the PDF's intended inverse problem. A proof of an easier substituted statement is not progress on the final question.

The paper cited by the PDF connects source-to-solution data, interior spectral information, and reconstruction under hypotheses involving unique continuation and the Two-Points Condition. In particular, its Theorems 1.3 and 1.8 are useful starting points for an assumption audit. They should not be treated as an automatic finite-horizon error bound for the absorption variant. The bridge from the measured first-passage data to those theorems must be justified explicitly. [Blåsten, Isozaki, Lassas and Lu, SIAM Journal on Discrete Mathematics, 2023](https://arxiv.org/html/2107.00494v2)

### Near-term sequence

| Stage | Deliverable | Acceptance criterion | Feasibility |
| --- | --- | --- | --- |
| 1. Repair the experiment interface | Dedicated formalization step, clear Lean context, checked unrelated syntax example, repeated-blocker handling | Fresh live attempts reliably reach the compiler; reference proofs stay hidden; no weakening of verification | High |
| 2. Calibrate critique | Correct and defective proof fixtures, including uniform witnesses across fields; separate mathematical and interface diagnoses | Measured critique precision/recall and regression rate with blinded labels | High |
| 3. Compare controllers | Single-author repair, adaptive critique, independent candidates, same model and token/dollar caps | Several held-out task families and repeated trials; report uncertainty and actual compute | High to medium |
| 4. Pilot lemma search and retrieval | One small dependency graph in a pinned library, plus checked reuse across runs | At least one composed theorem whose checked subproof is reused on a separate task | Medium |
| 5. Start a graph-specific curriculum | Killed-walk semantics, renewal identity, a small constructive recovery case, and an explicit failure case | Every formal claim linked to the PDF contract; exact examples independently checked | Medium to high mathematical effort |
| 6. Address the full inverse question | Scoped reconstruction algorithm and finite-horizon/stability theorem or a precise obstruction | Reviewed hypotheses and a complete argument; numerical evidence labelled separately | Research uncertainty remains |

**Recommended first implementation:** stages 1 and 2, followed by the matched controller comparison. More agents become worthwhile only when they contribute distinct, checkable information. For the final research question, the most promising direction is a planner over mathematical lemmas, a capable formalizer with library access, selective skeptical tests, and a persistent store of verified results. The current linear loop can remain a baseline and a local repair mechanism inside that larger system.

## Reproduction and evidence

From the project root, the live comparisons used:

```powershell
.\.venv\Scripts\python.exe -m workflow.response_call compare --backend openai --model gpt-4o-mini --benchmark bench-product-repair --rounds 3 --budget-policy calls --trials 1 --max-output-tokens 4096
.\.venv\Scripts\python.exe -m workflow.response_call compare --backend openai --model gpt-4o-mini --benchmark bench-sum-counterexample --rounds 3 --budget-policy calls --trials 1 --max-output-tokens 4096
```

Rerunning these commands makes additional paid API calls and creates new records; model sampling may differ. The original observations and all source hashes are preserved in the run manifests and logs. The report's diagnostics can be traced to these summaries:

- [Cancellation single author](./runs/comparison-e3102d5c8b0b/20261130T003301-single-b26001a97d/summary.json)
- [Cancellation author and skeptic](./runs/comparison-e3102d5c8b0b/20261130T003340-multi-26bbc8729b/summary.json)
- [Counterexample single author](./runs/comparison-45066205ffa7/20261130T003444-single-968b221cc8/summary.json)
- [Counterexample author and skeptic](./runs/comparison-45066205ffa7/20261130T003513-multi-790086661d/summary.json)
- [Computed pilot metrics](./runs/live-pilot-analysis-20261129/metrics.json)
- [Separate analyst witness verification](./runs/live-pilot-analysis-20261129/witness-check.json)

The key is not reproduced in this report or the analysis outputs. No demo runs or additional model calls were used for the separate witness check. No proposed architectural changes, training, library migration, or hidden-q campaign has been implemented as part of this evaluation.
