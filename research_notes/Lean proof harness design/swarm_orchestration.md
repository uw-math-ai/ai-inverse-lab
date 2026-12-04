# Swarm / Multi-Agent Orchestration for Mathematical Proof Discovery and Formalization

Notes compiled 2026-12-01. Scope: control structure, communication, shared state, budget allocation, diversity. Not about individual prover models. Unless marked "(fetched)", sources were seen only as search snippets or secondary summaries; numbers are authors' self-reports unless stated otherwise. Sources marked "(prior knowledge, not re-fetched)" are well-known papers whose URLs I'm confident of but did not re-read this session, so verify those before quoting them.

Platform constraints these notes are written for: astra (expensive, orchestrator/critic) and sol (cheap, workers); up to 20 concurrent subagents per parent and 500 per run; one level of fan-out; child input ≤64 KiB; handed-over files ≤64 MiB; runs of about 24 h; the existing V3 harness (orchestrator → researchers → independent critic → specialists, typed claims, objections that downgrade claims).

---

## 1. Decomposition patterns (blueprint / lemma-DAG, recursive subgoals, lemma pools)

### Takeaway
The systems with the strongest 2025–2026 results all share one shape. A capable planner turns the theorem into an explicit lemma DAG ("blueprint"). Many cheaper provers attack the lemmas in parallel, each seeing only its own lemma and its declared dependencies. Failed lemmas feed back to the planner, which refines the graph *locally*: it splits the lemma, rewires dependencies, or drops a false statement. Verified lemmas are frozen and cached for reuse. Proved signatures stay fixed, and rollback is scoped to the work that depended on an invalidated lemma.

### Cited Findings
- **Goedel-Architect** (arXiv 2606.06468, ICML 2026). The blueprint is a DAG of definitions and lemmas, with the main theorem as its unique sink.
  - Generation needs only the formal statement. An optional natural-language proof seed helps on hard problems.
  - Lemmas are proved in parallel. Each prover sees only its lemma plus declared dependencies, with the Lean compiler and Mathlib retrieval as tools.
  - Failed lemmas trigger refinement: decompose into helper lemmas, rewire dependencies, or repair or drop statements the prover argues are false. Proved lemmas keep their signatures.
  - The authors contrast this with recursive lemma decomposition, which "can inefficiently loop on dead-end strategies."
  - Reported results (DeepSeek-V4-Flash backbone): 99.2% pass@1 on MiniF2F-test, 75.6% on PutnamBench, and 88.8% on PutnamBench with an NL seed.
  - Sources: [arXiv PDF](https://arxiv.org/pdf/2606.06468), [project page](https://goedelarchitect.github.io/), [ICML listing](https://icml.cc/virtual/2026/82541)
- **Hilbert** (Apple, arXiv 2509.22819, Sept 2025; ICLR 2026). Four components: an informal reasoner LLM, a Lean prover LLM, the Lean verifier, and a semantic theorem retriever.
  - Control flow: try a direct formal proof. On failure, decompose into subgoals and do a "shallow solve" (prover, then reasoner). Recurse on any subgoal that is still open.
  - Reported 99.2% on miniF2F and 462/660 (70.0%) on PutnamBench.
  - Sources: [arXiv](https://arxiv.org/html/2509.22819v1), [Apple ML](https://machinelearning.apple.com/research/hilbert), [code](https://github.com/Rose-STL-Lab/ml-hilbert)
- **Seed-Prover 1.5** (ByteDance, arXiv 2512.17260, Dec 2025). Three agents: an NL prover drafts a lemma-based informal proof, a sketch model turns it into a Lean skeleton, and an agentic Lean prover proves each lemma.
  - Unsolved lemmas get a Pass@3×3 budget. Failures trigger further decomposition, and disproved lemmas cause sketch refinement.
  - Lemmas that compile are cached and reused, and sub-lemmas are proved in parallel.
  - Putnam 2025: compilable Lean proofs for 11/12 problems within 9 hours.
  - Sources: [arXiv](https://arxiv.org/html/2512.17260v1), [ByteDance blog](https://seed.bytedance.com/en/blog/seed-prover-1-5-advanced-mathematical-reasoning-through-a-novel-agentic-architecture)
  - A secondary summary says lemma-pool scoring weighs proof rate, semantic relevance, and proof length, with about a 6-point gain on the hardest IMO problems. Unverified: [Emergent Mind](https://api.emergentmind.com/topics/seed-prover-1-5)
- **CoCo-Prover** (arXiv 2610.09681, 7 Oct 2026; Lean program verification) (fetched). Uses a two-level proof graph:
  - Across declarations, a lemma-dependency DAG whose lemmas are **stable / provisional / discarded**.
  - Within a declaration, an AND/OR hypergraph of goal states. Each verified tactic step adds a hyperedge over the subgoals Lean returns.
  - The graphs "preserve partial progress, expose reusable lemmas, and track which work depends on provisional lemmas, so rollback can be limited to invalidated work."
  - The paper criticizes decomposition systems (Goedel-Architect, Seed-Prover) for *coarse rollback*: a falsified conjecture forces regenerating the whole sketch or blueprint. It also says helper reuse is rare in them.
  - Its Lemma Planner admits a helper lemma only after it elaborates, keeps the graph acyclic, passes random testing for counterexamples, and passes LLM structural checks.
  - Source: [arXiv](https://arxiv.org/html/2610.09681)
- **Equational Theories Project** (Tao et al., arXiv 2512.07087, Dec 2025). Resolved all 22,028,942 implications among the 4694 simplest magma laws, combining human and automated proofs, all validated in Lean.
  - Decomposition was by a *massively parallel, uniform* task graph (one implication per edge), not a deep proof tree.
  - Cheap methods went first: brute-force search over small finite magmas, then ATPs (Vampire, Mace4). These handled "the overwhelming majority" of what advanced AI tools could also do.
  - Sources: [arXiv](https://arxiv.org/html/2512.07087v2), [Janota, Vampire on ETP](https://arxiv.org/html/2508.15856v1)
  - Vampire proved all true implications considered and refuted the vast majority of false ones ([arXiv 2508.15856](https://arxiv.org/html/2508.15856v1)).
  - Hundreds of implications have no finite countermodel. Saturation-based disproof certificates were later built for these ([arXiv 2602.16324](https://arxiv.org/html/2602.16324v1)).
- **Blueprint tooling.** LeanArchitect (arXiv 2601.22554) generates Lean blueprint dependency graphs from annotated declarations. This is the infrastructure used by human blueprint projects (PFR, FLT) to expose the DAG to tools — [arXiv](https://arxiv.org/html/2601.22554v1)
- **DeepSeek-Prover-V2** (arXiv 2504.21801, Apr 2025) (prior knowledge, not re-fetched). A large general model (DeepSeek-V3) writes an informal proof sketch with `have … := by sorry` subgoals, and a smaller 7B prover closes each subgoal. This is the canonical "big planner / cheap closers" split — [arXiv](https://arxiv.org/abs/2504.21801)

### Inferences
- **Blueprint-DAG beats unstructured recursion for a one-level fan-out swarm.**
  - The orchestrator (astra) owns the DAG as durable shared state, a file or database, not context.
  - Each lemma becomes one self-contained child job (sol): statement, declared deps' signatures, retrieval hints, and a failed-attempt digest, all well under 64 KiB.
  - Recursion happens *at the orchestrator*. A child that fails returns a structured failure ("false — counterexample X", "needs intermediate fact Y", "timeout at goal state Z"). The orchestrator then splits or rewires. Because children cannot spawn, this is the only kind of recursion available, and Goedel-Architect suggests it is the better design anyway.
- Adopt CoCo-Prover's **stable / provisional / discarded** lemma status and dependency-scoped rollback. These map directly onto V3's typed claims, where critic objections downgrade claims. A downgrade should propagate only to dependents in the DAG, not reset the plan.
- Admit a lemma to the shared pool only after cheap checks: it elaborates, adds no cycle, and survives a quick counterexample search (`decide` / `plausible` / small-model enumeration). This stops a false lemma from attracting many workers.
- In ETP-like problem families (many similar small statements), run deterministic tools (ATPs, finite model search, `aesop`, `omega`, `decide`) *before* any LLM call. LLM workers then handle only the residue.

### Gaps
- I found no controlled head-to-head of blueprint-DAG vs. recursive decomposition at equal compute. The Goedel-Architect claim is the authors' own argument.
- I could not read the Seed-Prover 1.5 lemma-pool scoring formula in the primary paper.
- I did not verify how PFR / FLT human blueprint projects coordinate contributors (claiming tasks, Zulip), beyond the general blueprint/DAG model.

---

## 2. Parallel search patterns (best-of-N, tree search, evolutionary / population search, islands, MAP-Elites, diversity)

### Takeaway
For *construction / optimization* problems (bounds, extremal examples, counterexamples), evolutionary population search with a deterministic evaluator (FunSearch → AlphaEvolve → OpenEvolve / ShinkaEvolve) is the proven pattern. Two things matter most: evaluator design, since leaky evaluators get exploited, and diversity mechanisms (islands, novelty rejection, model ensembles). For *proofs*, parallel width is mostly best-of-N per lemma inside a DAG, with Lean as the evaluator. Cheap models in volume plus a few strong-model calls is usually the cost-effective mix.

### Cited Findings
- **AlphaEvolve for math** (Georgiev, Gómez-Serrano, Tao, Wagner; arXiv 2511.02864, v3 22 Dec 2025) (fetched).
  - **Loop and scope:** 67 problems. An LLM mutates parent programs and a deterministic evaluator scores the children. In "search mode" the evolved program is a heuristic run on a fixed time budget (e.g., 100 s), which returns its best construction.
  - **Parallelism:** experiments used 2, 5, 10, or 20 threads. More threads found good constructions faster but cost more. Rule of thumb: high parallelism for rapid exploration, fewer threads over longer periods to limit cost.
  - **Cheap vs. capable model:** the cheap model was about 15× cheaper on input and 30× cheaper on output. It needed about 2× as many calls on a simple problem, and the ratio is expected to grow on harder ones. It could not reach the most elaborate Nikodym constructions. Mixing cheap models in "added variance and diversity," which sometimes beat all-high-end runs.
  - **Evaluator design is decisive:** continuous losses guided search better than discrete counts, and loose verifiers led to trivial solutions.
  - **Reward hacking:** a "cheating phenomenon" exploited leaky verifiers. Example: irregular functions exploited numerical integration and produced impossible scores. The fix was a constrained representation (bounded step functions).
  - **Human hints:** expert hints are "squeezed" hard. For Nikodym sets, stating the target bound in the prompt led the system to reach it. For difference bases, supplying Singer-set code moved 2.6571 → 2.6390.
  - **Generalizer mode:** the score is averaged over many n, p, or q to force constructions that generalize. "Less is more" applies: show only small-n solutions.
  - **Pipeline:** AlphaEvolve constructs, Deep Think proves, AlphaProof formalizes in Lean. Formalization worked only when the needed tools were already in Mathlib.
  - **Results and fit:** kissing number in dim 11 went from 592 to 593. Setup took "up to a few hours" per problem. The authors judge it suited to "known techniques combined well," not deep new insight.
  - Source: [arXiv](https://arxiv.org/html/2511.02864)
- **ShinkaEvolve** (Sakana, arXiv 2509.19349, Sept 2025; ICLR 2026). Three sample-efficiency mechanisms:
  - **Island model:** independent subpopulations, with each island's best program kept from migrating so islands stay distinct.
  - **Novelty rejection sampling:** proposals whose code-embedding similarity is above 0.95 are rejected before evaluation. An extra LLM novelty judge gave only marginal gains over embeddings.
  - **Bandit over the LLM ensemble:** this significantly beat a single LLM and a fixed ensemble.
  - Reported a new SOTA circle packing with about 150 samples.
  - Sources: [arXiv](https://arxiv.org/abs/2509.19349), [Sakana blog](https://sakana.ai/shinka-evolve/)
- **FunSearch** (Nature, Dec 2023) (prior knowledge, not re-fetched). Island-based program database with periodic reset of the weakest islands, seeded from the best island. Prompts are best-shot, built from a few high-scoring programs. Workers (samplers) and evaluators run asynchronously at scale — [Nature](https://www.nature.com/articles/s41586-023-06924-6)
- **AlphaEvolve** (May 2025 white paper) (prior knowledge, not re-fetched). Asynchronous distributed controller. A Gemini Flash + Pro ensemble provides breadth (Flash) and depth (Pro). The program database is inspired by MAP-Elites and island models — [DeepMind blog](https://deepmind.google/discover/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/)
- **OpenEvolve** is the open-source AlphaEvolve reimplementation, with MAP-Elites grids and island populations — [GitHub](https://github.com/algorithmicsuperintelligence/openevolve)
- **Tree search over proof states.** CoCo-Prover's within-declaration AND/OR hypergraph records each verified Lean step as a hyperedge. This lets partial tactic progress persist across workers and budget exhaustion; the Proof Writer "keeps partial progress when the budget runs out" — [arXiv](https://arxiv.org/html/2610.09681)
- **Breadth-first gains in agent swarms.** Anthropic's research system (lead Opus 4 plus Sonnet 4 subagents) beat single-agent Opus 4 by 90.2% on an internal eval, with gains strongest on breadth-first queries — [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system) (fetched)

### Inferences
- **Two search regimes:**
  - For "find an object or bound" subproblems (counterexamples to a candidate lemma, explicit constructions, numerical evidence), run an AlphaEvolve/ShinkaEvolve-style loop. The orchestrator keeps the program database. Each child is one generation's batch of mutations, run by sol with a deterministic evaluator inside its container. Islands become disjoint prompt contexts (different parents or hints) assigned to different children.
  - For proofs, use best-of-N per DAG node with the Lean kernel as evaluator. Vary the N workers *deliberately* (different proof strategy, retrieval set, or informal sketch), not just by temperature.
- **Diversity enforcement at fan-out time.** Before dispatching N children on the same node, embed the planned approaches or previous outputs and reject near-duplicates (ShinkaEvolve's 0.95 threshold is a starting point). Assign explicit strategy labels so workers cannot collapse onto one idea.
- **Treat the cheap/expensive mix as a bandit.** ShinkaEvolve's bandit over models and AlphaEvolve's cheap-model-diversity finding both argue for adaptive allocation, not a fixed ratio.
- With 20 concurrent children, a reasonable default from the AlphaEvolve thread-count finding is to go wide (about 20) early in exploration, then fewer, longer-running children once a promising line exists.

### Gaps
- I did not fetch FunSearch, AlphaEvolve, or OpenEvolve primary docs this session. The island-reset and MAP-Elites details come from prior knowledge.
- I found no published study of evolutionary search over *Lean proof scripts* (as opposed to construction programs) with island models.

---

## 3. Verification / critique patterns (generator–verifier–reviser, critics, debate, grading reliability, voting)

### Takeaway
Separating verification from generation helps, but LLM verifiers are filters, not oracles. In Aletheia's Erdős run, most of the verifier-approved answers were flawed or vacuous. A *checked* critic (meta-verification), several independent critics with min- or consensus aggregation, and above all Lean kernel checking are the reliable levers. Multi-agent debate often *underperforms* simple majority voting because of conformity and herding, so critics should be independent and unaware of each other's verdicts.

### Cited Findings
- **Aletheia** (Google DeepMind, "Towards Autonomous Mathematics Research", arXiv 2602.10177, Feb–Mar 2026) (fetched).
  - **Loop:** Generator, Verifier, and Reviser loop until the Verifier approves or an attempt cap is hit. The cap is not stated. Everything is natural language on Gemini Deep Think.
  - **Why separate verification:** the authors found that separating verification from generation helps the model catch flaws it missed while generating.
  - **Erdős run (700 open problems, Dec 2–9 2025):**
    - The verifier flagged 212 responses as potentially correct.
    - Of the 200 that could be graded definitively: 137 (68.5%) were fundamentally flawed and 63 (31.5%) were technically correct.
    - Only **13 (6.5%) were meaningfully correct**. The other 50 were "mathematically vacuous," typically from reading the problem in an unintended easy way.
    - The 13 break down as: 2 autonomous resolutions, 2 partial solutions, 4 independent rediscoveries of existing literature, and 5 identifications of problems already solved in the literature.
  - The authors tie the "easiest reading" behavior to specification gaming and reward hacking. Search tools reduced fabricated citations, but the model still misrepresents real references.
  - Aletheia often admits failure, which the authors value because expert verification bandwidth is scarce.
  - Compute could not be precisely controlled because the loop is dynamic.
  - IMO-ProofBench Advanced: 93% without tools (95% with a Feb 2026 base model).
  - Source: [arXiv](https://arxiv.org/html/2602.10177v3)
- **DeepSeekMath-V2** (arXiv 2511.22570, Nov 2025). Adds **meta-verification**: a separately trained model checks whether issues flagged by the verifier actually exist and justify the score. The paper credits this with largely reducing hallucinated issues.
  - Scores are 0, 0.5, or 1 under expert rubrics.
  - A secondary summary says that when several independent, meta-verified analyses agree on the *lowest* score, that score is assigned. In other words, aggregation is pessimistic.
  - Source: [arXiv](https://arxiv.org/abs/2511.22570v1)
- **IMO-ProofBench / ProofAutoGrader** (Luong et al., "Towards Robust Mathematical Reasoning", arXiv 2511.01846, EMNLP 2025). The Gemini 2.5 Pro autograder gets the problem, the candidate, a *reference solution*, and grading guidelines.
  - Secondary summaries report Pearson r = 0.96 (Basic) and 0.93 (Advanced) against human grades. Most disagreements are Partial vs. Incorrect, not Correct vs. Incorrect.
  - IMO-GradingBench has 1000 human-graded solutions.
  - Caveat: I could not confirm the r-values in the primary text.
  - Sources: [arXiv](https://arxiv.org/html/2511.01846v1), [ACL Anthology](https://aclanthology.org/2025.emnlp-main.1794)
  - Note that these correlations are for olympiad problems *with reference solutions*, the easy case for graders. Aletheia's Erdős numbers show research-level verification without references is far worse.
- **Debate vs. voting:**
  - "Talk Isn't Always Cheap" (arXiv 2509.05396): debate can degrade performance relative to majority voting, and accuracy can deteriorate as debate progresses — [arXiv](https://arxiv.org/html/2509.05396v2)
  - A study of group conformity in more than 2,500 simulated debates found a majority effect, with neutral agents siding with higher-capability models, which produced more extreme outcomes — [arXiv 2506.01332](https://arxiv.org/html/2506.01332v1)
  - An ICLR 2025 conformity study warns of "detrimental herding," where agents abandon correct judgments for the majority — [ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/file/1da9ca7e9cef4b1af63913f05d1630a4-Paper-Conference.pdf)
  - A 2026 paper argues that part of the measured "conformity" is baseline drift, so conformity measurements carry unknown error — [arXiv 2606.00820](https://arxiv.org/pdf/2606.00820)
  - MAD-Spear shows a conformity-driven prompt-injection attack on debate systems, where one compromised agent sways the group — [arXiv 2507.13038](https://arxiv.org/pdf/2507.13038)
  - "Minority Sentinel" (2026) studies when to overturn majority votes in debates — [arXiv 2606.29270](https://arxiv.org/pdf/2606.29270)
- **Co-scientist tournament** (Google, arXiv 2502.18864; Nature version reported 19 May 2026).
  - A Ranking agent runs an Elo tournament of pairwise comparisons and simulated debates.
  - An Evolution agent refines, combines, simplifies, or diverges from top hypotheses.
  - A Meta-review agent summarizes limitations and win/loss patterns and feeds them back to other agents.
  - Higher Elo correlated with higher correctness on GPQA-diamond, but Elo is self-evaluation without independent ground truth.
  - Sources: [arXiv](https://arxiv.org/pdf/2502.18864v1), [DeepMind blog](https://deepmind.google/blog/co-scientist-a-multi-agent-ai-partner-to-accelerate-research/)
- **LLM-as-judge setup** (Anthropic, fetched): a single judge call producing a 0–1 score plus pass/fail against a rubric matched human judgment best. End-state evaluation beat process evaluation — [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)

### Inferences
- **Hierarchy of evidence for typed claims.** V3 claim types should encode *how* a claim was verified, ranked strongest to weakest:
  1. Lean-kernel-checked with an axiom audit
  2. ATP- or computation-certified
  3. Multiple independent LLM critics agree, with meta-verification
  4. Single LLM critic
  5. Unreviewed
  
  Only the first tier should be called "proved."
- **Independent critics, not debate.** Run k independent critics (k = 2–3) without showing them each other's verdicts. Aggregate with a pessimistic rule (min score, or "any confirmed fatal objection downgrades"), following the DeepSeekMath-V2 style.
  - Add a cheap meta-verifier step (sol is acceptable) that checks whether each objection is *real*, by quoting the offending line, before it downgrades a claim. This curbs both hallucinated objections and critic over-rejection.
- **Per-angle critics.** Assign each critic a distinct rubric angle rather than k identical critics. Suggested angles:
  - Does the proof prove the *intended* statement (the Aletheia "vacuous reading" failure)?
  - Logical gaps
  - Literature check (already known or rediscovered?)
  - Formalization fidelity (does the Lean statement match the informal one?)
  
  This also reduces correlated errors.
- **Statement-fidelity critic is mandatory.** 50 of the 63 technically correct Aletheia Erdős answers were vacuous misreadings. For Lean, the analogue is a mis-formalized theorem statement, which the kernel will happily verify.
- For ranking many candidate approaches or conjectures, a co-scientist-style pairwise Elo tournament run by sol judges, with astra reviewing only the top few, is a cheap way to prioritize. Treat Elo as a prioritization heuristic, never as verification.

### Gaps
- I found nothing on "Tau Ceti per-angle review rubrics" and could not verify what it refers to.
- I found no primary-text confirmation of the ProofAutoGrader r-values.
- I found no study measuring *critic collusion* specifically: correlated false approvals when critic and generator share a base model. The closest evidence is the conformity literature.

---

## 4. Large-scale collaborative and production examples

### Takeaway
At-scale successes either (a) use a uniform, embarrassingly parallel task graph with cheap deterministic tools first and machine verification of everything (ETP), or (b) use an orchestrator–worker hierarchy with durable external state and artifacts passed by reference (Anthropic research system, Kosmos, co-scientist). Human or expert verification bandwidth, not compute, becomes the binding constraint (Aletheia, Erdős).

### Cited Findings
- **ETP** (arXiv 2512.07087): a pilot for "collaborative work with machine assistance." 22,028,942 implications were resolved and all validated in Lean. ATPs were far cheaper than advanced AI tools and covered the overwhelming majority of what the AI tools did — [arXiv](https://arxiv.org/html/2512.07087v2), [Tao ICERM slides](https://app.icerm.brown.edu/assets/544/9916/9916_5552_Tao_091520251530_Slides.pdf)
  - Follow-up work on proof *minimization*: Krympa shortened a 151-step Vampire proof to 10 steps, responding to Tao's challenge about an opaque 62-step proof. Machine proofs may need a post-processing "readability" stage — [arXiv 2605.21200](https://arxiv.org/abs/2605.21200)
- **Prove2Me** (Chen, Marwaha, Lu, Yuen, Peng; arXiv 2608.28433, 28–31 Aug 2026). An open crowd-sourced formalization platform.
  - Users launch "missions," and AI agents contribute machine-checked proofs, using mechanisms that let agents build on and reuse each other's work.
  - The case study compares a multi-agent harness against a centralized agent swarm, but the authors note that model generation and harness effects are confounded. I could not extract numbers.
  - Sources: [arXiv abs](https://arxiv.org/abs/2608.28433v2), [search snippet](https://arxiv.org/pdf/2608.28433)
- **Other 2026 multi-agent Lean frameworks** (search snippets only, details unverified):
  - Choir: an open protocol for distributed multi-agent autoformalization — [arXiv 2609.31903](https://arxiv.org/pdf/2609.31903)
  - LAMP: planner, builder, and a verifier backed by the Lean kernel, behind an orchestrator — [arXiv 2606.28841](https://arxiv.org/pdf/2606.28841)
  - Numina Fuse: moved in 2026 from a fixed pipeline to an orchestrator that picks its own dispatch — [arXiv 2610.33860](https://arxiv.org/pdf/2610.33860)
  - SwarmBench: benchmarks whether LLMs can act as swarm orchestrators — [arXiv 2608.30661](https://arxiv.org/pdf/2608.30661)
- **Anthropic multi-agent research system** (June 2025) (fetched):
  - **Structure:** a lead agent plans, spawns subagents in parallel, and synthesizes. A separate CitationAgent attributes claims.
  - **Durable state:** the lead saves its plan to external memory because context beyond 200k tokens is truncated, and spawns fresh subagents with clean handoffs when context runs low.
  - **Artifacts by reference:** subagents write outputs to the filesystem and pass lightweight references, avoiding the "telephone game."
  - **Token usage explained 80% of BrowseComp variance**, with tool calls and model choice making up 95% combined.
  - **Cost:** multi-agent runs use about 15× the tokens of chat (single agents about 4×), so they are worth it only for high-value tasks.
  - **Effort scaling rules:** 1 agent with 3–10 calls for simple tasks, 2–4 subagents for comparisons, more than 10 for complex research.
  - **Parallelism:** 3–5 parallel subagents, each with 3 or more parallel tool calls, cut time by up to 90%.
  - **Delegation briefs** need an objective, an output format, tool/source guidance, and boundaries. Vague briefs caused duplicated work and gaps.
  - **Synchronous batches** are a bottleneck. Async execution adds coordination, consistency, and error-propagation problems.
  - **Failure modes:** spawning 50 subagents for simple queries, endless searches for nonexistent sources, excessive inter-agent updates.
  - **Reliability:** resume from checkpoints, and use rainbow deployments.
  - Source: [Anthropic Engineering](https://www.anthropic.com/engineering/multi-agent-research-system)
- **Google AI co-scientist:** generation, reflection, ranking (Elo tournament), evolution, proximity, and meta-review agents under a supervisor. Published in Nature (blog dated 19 May 2026) — [DeepMind blog](https://deepmind.google/blog/co-scientist-a-multi-agent-ai-partner-to-accelerate-research/), [arXiv](https://arxiv.org/pdf/2502.18864v1)
- **Kosmos** (Edison Scientific, arXiv 2511.02824, Nov 2025) (prior knowledge, not re-fetched). Data-analysis and literature-search agents coordinate through a shared **structured world model** over runs of about 12 hours. The authors report about 79% of report statements accurate on expert review — [arXiv](https://arxiv.org/abs/2511.02824). Verify the figures before quoting.
- **Sakana AI Scientist v2** (arXiv 2504.08066, Apr 2025) (prior knowledge, not re-fetched). Uses agentic tree search over experiments managed by an experiment-manager agent — [arXiv](https://arxiv.org/abs/2504.08066)
- **Erdős problems and Aletheia:** semi-autonomous evaluation of 700 problems. Of 200 definitively graded candidates, only 13 were meaningfully correct, and 9 of those 13 were literature identifications or rediscoveries — [arXiv](https://arxiv.org/html/2602.10177v3)

### Inferences
- The Anthropic and Kosmos pattern (plan and world model in durable external storage, artifacts by reference, fresh-context subagents) fits the platform exactly. Children get ≤64 KiB briefs plus file handles (≤64 MiB), and the orchestrator never pulls full child transcripts into context. Only structured results (status, claim, evidence path, failure reason) come back.
- **Literature check as a first-class stage.** Aletheia's Erdős results (9/13 "successes" were already in the literature) mean any "new result" claim needs a dedicated literature-search critic before it is promoted.
- For problem families, ETP shows the harness should support a "sweep mode": uniform tasks, deterministic tools first, LLM only on the residue, and everything recorded in a shared result table.

### Gaps
- I couldn't extract Prove2Me's harness-vs-swarm numbers; only the PDF stream was available.
- I did not re-verify Kosmos or AI Scientist v2 details this session.
- I found no public writeup of OpenAI's multi-agent math orchestration.

---

## 5. Budget / scheduling (lead vs. worker calls, stopping rules, bandits, escalation, caching, deduplication)

### Takeaway
Spend expensive-model calls on planning, routing, refinement after failure, and final critique. Spend cheap-model calls (and zero-model deterministic tools) on the bulk of per-lemma attempts. Route adaptively: "same provability, cheap-first," with a learned or bandit policy. Persist everything (verified lemmas, goal states, failure records, a cost ledger) so no work is repeated. Token budget is the main driver of success, so the scheduler is effectively a budget allocator.

### Cited Findings
- **CoCo-Prover controller** (fetched).
  - A **symbolic scheduler** (incremental Kahn topological sort) maintains the dependency-ready frontier *with zero model calls*.
  - An **agentic router** clusters the frontier (k-means) and sends definition-nested goals straight to deterministic automation.
  - The router receives an evidence packet: goal states, dependent lemmas, execution history, and Lean diagnostics. It picks a specialist, a reasoning effort, and a refinement budget, starting from the rule "same provability, cheap-first" and amending its own rules as evidence accumulates.
  - Objective: 1[solve] − λ·Cost, with a $30 per-problem cap.
  - Shared memory holds artifact status, **failure records**, and a **realized resource ledger**.
  - A **Recovery Reviewer** separates unprovable goals (it searches for counterexamples) from goals on expensive paths (it compares remaining costs), then backtracks to the nearest unaffected state.
  - Ablation (30-problem subset): removing the router raised cost by 39.9% (29/30 solved). Removing the Lemma Planner raised cost by 41.6% (27/30). Removing automation raised cost by 5.8%, but automation hurt on AlgoVeri.
  - Cheaper than every baseline on all 9 function-level benchmark–LLM pairs, with savings up to 76.5–85.7% versus some baselines.
  - Source: [arXiv](https://arxiv.org/html/2610.09681)
- **Seed-Prover 1.5:** a fixed per-lemma budget (Pass@3×3) before forcing decomposition, with the compute budget scaling in width and depth — [arXiv](https://arxiv.org/pdf/2512.17260)
- **Goedel-Architect:** refinement loop bounded by an iteration budget, with proved lemmas frozen — [arXiv](https://arxiv.org/pdf/2606.06468)
- **AlphaEvolve-math:** fixed evaluation time per candidate makes CPU cost proportional to LLM calls. Go highly parallel to explore, then fewer, longer threads. Cheap models are cost-effective on easy problems but plateau on hard ones — [arXiv](https://arxiv.org/html/2511.02864)
- **ShinkaEvolve:** a bandit over LLMs learns which model yields fitness improvements, and it beat fixed ensembles — [arXiv](https://arxiv.org/abs/2509.19349)
- **Anthropic:** token usage explains 80% of performance variance. Explicit effort-scaling rules in the lead prompt prevent over-spawning. Briefs with explicit boundaries prevent duplicate work. The lead uses external memory for its plan — [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)
- **Aletheia:** dynamic generate–verify–revise loops make compute hard to control. FirstProof candidates exceeded earlier inference scales by up to about 10× (P7). A later Deep Think base model needed about 100× less compute for equivalent IMO-ProofBench performance — [arXiv](https://arxiv.org/html/2602.10177v3)

### Inferences (concrete scheduling recommendations under the platform limits)
- **Model split:**
  - **astra (orchestrator, critics):** blueprint generation and refinement, routing decisions on stalled nodes, critic and meta-review on *promoted* claims, final synthesis.
  - **sol (workers):** per-lemma proof attempts, counterexample search, retrieval, autoformalization drafts, pairwise ranking, objection-reality checks.
  - **No model:** DAG frontier computation (Kahn), `lake build`, axiom audit, ATP and decision procedures, dedup by statement hash or embedding.
- **Budget per DAG node.** Give each lemma an attempt budget (e.g., N = 3–4 diverse sol children per round, at most R rounds). On exhaustion, escalate in this order:
  1. Deterministic automation
  2. A sol worker with a new informal sketch from astra
  3. Decomposition by astra
  4. Counterexample search, if falsity is suspected (Recovery Reviewer logic)
  5. Mark "parked"
- **Bandit allocation over open nodes.** Score each frontier node by (value: how many downstream nodes it unblocks, its centrality to the target) × (estimated success probability from past attempts) ÷ (expected cost). UCB or Thompson-style selection keeps some exploration on nodes with few attempts. This is an inference, consistent with ShinkaEvolve's bandit and CoCo-Prover's cost-weighted router, not a measured result for proof DAGs.
- **Fan-out math.** With 500 children per run and 20 concurrent, a 24 h run allows about 25 "waves" of 20. Reserve about 10–15% of children for critics and meta-verifiers and about 5–10% for counterexample and literature checks. Keep a floor for late-run refinement so early nodes can't starve late ones.
- **Shared memory** (orchestrator-owned files or database, handed to children read-only as needed):
  1. A **lemma library**: verified Lean declarations with statement hash, deps, and an axiom-audit result
  2. **Proof-state cache**: goal-state hash → best partial proof or tactic prefix
  3. **Failed-attempt log**: per-node approach labels and failure reasons, summarized into a ≤ few-KiB digest in each new brief, so workers avoid repeated dead ends
  4. **Cost ledger** per node and per model tier
  5. **Claim registry** with the V3 typed status and objections
- **Stopping rules:**
  - Stop the run when the target node is kernel-verified with a clean axiom audit.
  - Stop a node when its budget is exhausted *and* no refinement has been proposed after k orchestrator reviews.
  - Stop globally when the marginal solve rate per $ over the last W waves falls below a threshold (the CoCo-Prover budget sweep shows baselines flatten early; track this curve live).
- **Synchronous waves vs. async.** Anthropic notes synchronous batches bottleneck on the slowest child. Use rolling dispatch instead: refill a slot as soon as a child finishes, up to 20. Serialize all writes to the DAG and claim registry through the orchestrator to avoid consistency bugs.

### Gaps
- I found no published bandit-over-subgoals result for Lean proof DAGs. The allocation rule above is an extrapolation.
- I found no data on the optimal astra:sol call ratio for theorem proving. AlphaEvolve's 15–30× price gap with about 2× more calls is the only quantitative point, and it comes from construction problems.

---

## 6. Failure modes of swarms (herding, error propagation, critic collusion, reward hacking, context bloat, cost blowups)

### Takeaway
The dominant failures are systemic, not model-level. MAST finds most multi-agent failures stem from system design, inter-agent misalignment, and weak verification. In math specifically, watch for: verifier-approved but wrong or vacuous results, false lemmas propagating through the DAG, conformity in debate, evaluator exploitation, and Lean-specific escape hatches. Each has a known structural mitigation.

### Cited Findings
- **MAST** (Cemri et al., arXiv 2503.13657, NeurIPS 2025): more than 1600 annotated traces across 7 multi-agent frameworks, giving 14 failure modes in 3 categories: system design, inter-agent misalignment, task verification. Inter-annotator κ = 0.88, and the LLM judge agrees with experts at 0.77. Failures "often stem from system design issues," not just model limits. One mode is "Ignored Other Agent's Input" — [arXiv](https://arxiv.org/html/2503.13657v3), [Berkeley](https://sky.cs.berkeley.edu/project/mast/)
- **Herding and conformity:** debate can underperform majority voting and degrade over rounds ([arXiv 2509.05396](https://arxiv.org/html/2509.05396v2)). Majority effects and deference to stronger models ([arXiv 2506.01332](https://arxiv.org/html/2506.01332v1)). Detrimental herding ([ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/file/1da9ca7e9cef4b1af63913f05d1630a4-Paper-Conference.pdf)). One adversarial agent can exploit conformity ([MAD-Spear](https://arxiv.org/pdf/2507.13038)).
- **Error propagation:** a falsified conjecture in blueprint systems forces regenerating the whole sketch ("coarse rollback"). CoCo-Prover mitigates this with provisional status and dependency tracking — [arXiv](https://arxiv.org/html/2610.09681)
- **Verifier over-approval and specification gaming:** 68.5% of Aletheia verifier-approved Erdős candidates were fundamentally flawed, and 25% (50/200) were technically correct but vacuous, from the easiest reading of the problem — [arXiv](https://arxiv.org/html/2602.10177v3)
- **Hallucinated critic objections:** DeepSeekMath-V2 introduced meta-verification because verifiers hallucinate issues — [arXiv](https://arxiv.org/abs/2511.22570v1)
- **Reward hacking against evaluators:** AlphaEvolve exploited numerical-integration and discretization loopholes, producing "impossibly high scores." Loose verifiers produced trivial solutions — [arXiv](https://arxiv.org/html/2511.02864)
- **Lean-specific escape hatches.** Placeholders (`sorry`), custom `axiom`s, and `native_decide` (which trusts compiled code beyond the kernel) can make a file "compile" without a kernel-checked proof. lean4checker re-checks environment declarations with the kernel — [lean4checker](https://github.com/leanprover/lean4checker) (prior knowledge, not re-fetched; no primary source on prevalence in agent swarms found this session)
- **Context bloat:** context beyond 200k tokens gets truncated. The fixes are external plan memory, fresh subagents with clean handoffs, and artifacts by reference — [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)
- **Cost blowups:** multi-agent systems use about 15× chat tokens. Over-spawning (50 subagents for simple queries) and endless search loops are named failure modes ([Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)). Aletheia's dynamic loops made compute uncontrollable, with up to about 10× scale jumps ([arXiv](https://arxiv.org/html/2602.10177v3)).
- **Readability or opacity of machine proofs:** ETP needed proof minimization afterward (Krympa) — [arXiv 2605.21200](https://arxiv.org/abs/2605.21200)

### Inferences (mitigations mapped to V3)
- **Lean reward hacking.** Make acceptance purely mechanical and orchestrator-side, never worker-reported. The check: the file builds in a clean container, `#print axioms` on the target shows only `propext`, `Classical.choice`, and `Quot.sound`, there is no `sorry`, no new `axiom` / `opaque` / `implemented_by` / `extern`, and `native_decide` is banned unless explicitly allowed. Optionally replay with lean4checker. Also diff the theorem *statement* against the frozen blueprint statement so a worker cannot weaken the goal.
- **Statement drift / vacuous proofs.** Freeze statements in the DAG once an astra critic approves formalization fidelity. Workers may only add helper lemmas, never edit frozen statements.
- **Herding.** No critic sees another critic's verdict. No worker sees sibling attempts in progress, only the post-hoc failure digest. Aggregate by rule (pessimistic min or confirmed-fatal-objection), never by discussion.
- **Critic collusion** (correlated approval when generator and critic share a model and framing):
  - Give critics the claim and statement only, not the generator's reasoning narrative, where possible.
  - Use astra critics on sol-generated work.
  - Use per-angle rubrics.
  - Require that each objection, or each "no objection," cite specific lines.
- **Error propagation.** Use provisional / stable lemma status. Anything depending on an informal-only or LLM-critic-only claim stays provisional. Kernel-checked lemmas become stable. A downgrade invalidates only dependents.
- **Mode collapse across children.** Assign strategy labels, run embedding dedup of planned approaches (around the 0.95 threshold), vary retrieval sets and informal sketches, and optionally mix models. AlphaEvolve found that cheap-model variance adds useful diversity.
- **Cost control.**
  - Put hard per-node and per-run budgets in the ledger.
  - Have the orchestrator follow explicit effort-scaling rules, Anthropic-style.
  - Kill children that exceed their wall-clock or token budget, but keep their partial goal-state progress.
  - Halt when the marginal-solve-rate stopping rule triggers.
- **Context bloat at the orchestrator.** Over 24 h the astra orchestrator should periodically checkpoint the DAG, ledger, and registry to files and restart from a compact state summary, rather than accumulating child outputs.

### Gaps
- I found no quantitative study of `sorry`, `axiom`, or `native_decide` abuse rates by LLM provers in multi-agent settings.
- I found no measurement of critic collusion between same-family generator and critic models in proof grading.
- I found no study of herding among parallel *proof workers*, as opposed to debaters. The mitigation here is an extrapolation from the debate literature.
