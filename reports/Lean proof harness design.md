# Route Discovery Through a Kernel-Gated Swarm

The lab should build a **blueprint-DAG swarm**. A thin, model-free scheduler owns all state. Short astra subagents plan, critique and judge statements, and up to 20 rolling sol workers attack one lemma or one construction each. Workers check Lean through a Lean runtime image (a warm REPL per worker at 4,096 MB) or a central check service. Neither loads all of Mathlib. Nothing is labelled "proved" until an orchestrator-side gate (build, axiom allowlist, forbidden-construct scan, statement diff, and for anything published, `comparator` with a second kernel) accepts it against a **human-signed, frozen challenge statement**. Three findings drive this design. First, every strong 2025–2026 system converges on the same loop: informal draft, then lemma sketch with `sorry`, then parallel per-lemma proving with compiler feedback, then local repair, then caching ([Seed-Prover 1.5](https://arxiv.org/html/2512.17260v1); [Goedel-Architect](https://arxiv.org/pdf/2606.06468)). Second, the system the user called "abilich", most plausibly DeepMind's **Aletheia**, shows how weak informal verification is on its own: **68.5% of its verifier-approved Erdős answers were fundamentally flawed, and 50 of the 63 technically correct ones were vacuous misreadings** ([arXiv 2602.10177](https://arxiv.org/html/2602.10177)). Third, the kernel will happily certify a misformalized statement, so the hardest engineering lies in the statement-faithfulness and novelty pipelines more than in proof search. The platform's production limits (512 MB per job, at most 4,096 MB by manifest, 20 GiB scratch, read-only root, no Lean in the approved images) rule out Lean in a default job. Measured locally, core Lean alone peaks near 300–480 MB, and a narrow Mathlib import peaks at 1.3–1.7 GB working set. `import Mathlib` is out of reach even at 4,096 MB. The harness therefore needs a **Lean runtime image or service** and a fixed, narrow **domain prelude** of imports. That is the one piece of infrastructure everything else depends on. For the lab's inverse-problem domain, the construction branch should turn numerical counterexamples into **exact rational certificates**, such as intertwiners, kernel vectors and nonzero minors, which Lean checks with `norm_num`-class tactics. This lets the harness serve both purposes the lab has: discovering identifiability results, and measuring how computational feedback, counterexamples and human guidance change AI proof development under matched budgets.

## Frontier systems share one loop, and Aletheia exposes its weak joint

The identification question comes first, because the user asked for the design to learn from "abilich". No system by that name exists in any source the researchers searched. The best match is **Aletheia** (Google DeepMind, built on Gemini Deep Think), at roughly **40–50% confidence**. It is phonetically closest, it is the most prominent 2026 "AI mathematician" agent, and its Generator → Verifier → Reviser loop matches the user's description ([arXiv 2602.10177](https://arxiv.org/html/2602.10177)). The alternatives are Logical Intelligence's Aleph Prover (~15%) ([Logical Intelligence](https://logicalintelligence.com/aleph-prover-final.html)), AlphaProof Nexus (~15%), or a garbled "ablation". The last is possible because the lab tracks V3 ablations. The design below does not depend on which reading is right: it adopts Aletheia's separate-context verifier, Nexus's "general LLM editing Lean in a tight compile loop", and Aleph's hard dollar caps. The lab should still confirm the name with the user. One naming collision should also be flagged. Quanta reports an unreleased OpenAI model called "Astra" (Aug 2026), which the researchers could not confirm on openai.com **[press]** ([Quanta](https://www.quantamagazine.org/how-ai-tore-through-a-mathematical-community-20260803/)). It is unrelated to the lab's "astra" plan tier.

Aletheia teaches by contrast. It is fully natural-language, with three subagents that loop until the verifier approves or an attempt cap is hit. Its central design finding is that **separating verification from the generator's thinking tokens** catches flaws the generator overlooks ([arXiv 2602.10177](https://arxiv.org/html/2602.10177)). Its Erdős sweep also shows the limits of that separation. Of 700 open problems, the verifier passed 212. Of 200 that could be graded, **137 were fundamentally flawed and only 13 (6.5%) were meaningfully correct**. Of those 13, just 2 were autonomous novel resolutions and 2 were partial. The other 9 were rediscoveries or identifications of existing literature ([arXiv 2602.10177](https://arxiv.org/html/2602.10177)). The companion paper says the hardest task was "not verification, but determining if the solutions already existed in the literature" ([arXiv 2601.22401](https://arxiv.org/html/2601.22401)). OpenAI's retracted First Proof P2 claim makes the same point from another lab ([OpenAI](https://openai.com/index/first-proof-submissions/)). A university harness should therefore treat an informal critic as a **filter that saves Lean budget, never as a certificate**, and should make literature search a first-class stage, not an afterthought.

The formal systems agree on a skeleton. Seed-Prover 1.5 has an NL prover that drafts, a sketch model that writes a Lean file with `sorry`-admitted lemmas, and an agentic prover that attacks every open lemma in parallel at Pass@3×3. It decomposes failed lemmas recursively, sends disproved lemmas back for re-sketching, caches compiled lemmas, and restarts at depth 8 after a depth-4 failure ([arXiv 2512.17260](https://arxiv.org/html/2512.17260v1)). Hilbert adds a clean escalation ladder: whole proof, then shallow decomposition, then recursive decomposition ([arXiv 2509.22819](https://arxiv.org/html/2509.22819v1)). Aristotle adds a **negation branch on every goal** and runs its Lean REPLs on stateless **CPU-only** machines ([arXiv 2510.01346](https://arxiv.org/html/2510.01346v1)). That last detail matters because the lab's servers are CPU-only. Goedel-Architect argues that an explicit blueprint DAG beats unstructured recursion, which "can inefficiently loop on dead-end strategies" ([arXiv 2606.06468](https://arxiv.org/pdf/2606.06468)). CoCo-Prover (Oct 2026) adds **stable / provisional / discarded** lemma status, so that rollback after a falsified lemma touches only its dependents ([arXiv 2610.09681](https://arxiv.org/html/2610.09681)). AlphaProof Nexus is reported to be Gemini 3.1 Pro editing Lean directly, with Lean checking every edit and AlphaProof available as an optional tool. Reportedly it solved its 9 Erdős problems even without AlphaProof, at "a few hundred dollars" per problem. All Nexus internals come from **[press]** coverage, and the *Science* paper was not read ([The Decoder](https://the-decoder.com/google-deepminds-alphaproof-nexus-solved-dozens-of-open-math-problems-and-actually-got-peer-reviewed/)).

The most decision-relevant evidence for a lab that only has general models is AxProverBase. A simple open agent around Claude Opus 4.5 scored **54.7% pass@1 on PutnamBench, 66% on FATE-H and 24% on FATE-X**. Specialist open provers scored 0–3% on FATE-H/X, and Goedel-Prover-V2 reached 13.0% at pass@184 on PutnamBench. The same paper finds that compiler-feedback iteration is the largest gain, that a self-managed "lab notebook" memory added about 7% more theorems at about 20% lower cost, and that library search helps only modestly ([arXiv 2602.24273](https://arxiv.org/html/2602.24273v2)). Together with the Nexus reports, this supports building on astra/sol general models plus a Lean service. GPU-hosted specialist provers would add little for research-style graph statements that need custom definitions. One caveat: the notes contain no benchmark of Claude-class models on research-level discrete inverse problems, so this is an extrapolation.

## A model-free scheduler spends astra on judgment and sol on volume

The platform allows only one level of fan-out: a parent with up to 20 concurrent children and 500 per run, where children cannot spawn. That constraint dictates the architecture. Recursion has to live at the parent. Goedel-Architect's evidence that planner-side DAG refinement beats worker-side recursion suggests this is the better design anyway ([arXiv 2606.06468](https://arxiv.org/pdf/2606.06468)). The parent should therefore be a **deterministic Python scheduler**, not a long-lived LLM. It holds the lemma DAG, claim registry, failure log, lemma cache and cost ledger as files. It computes the ready frontier by topological sort with zero model calls, as CoCo-Prover's symbolic scheduler does ([arXiv 2610.09681](https://arxiv.org/html/2610.09681)). It invokes **short astra subagents** only for decisions that need judgment. This reuses V3's existing routing of orchestrator and critic calls to short astra subagents with sol fallback. It also avoids the context-bloat failure Anthropic documents for long-lived leads, where context past 200k tokens is truncated and the fix is external plan memory plus fresh subagents with clean handoffs ([Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)). Every astra call is itself a child and counts against the 500, so the scheduler must budget them explicitly.

| Role | Tier | Runs as | Responsibility | Evidence |
|---|---|---|---|---|
| Scheduler | none | parent process | DAG frontier, rolling dispatch, ledger, gate calls, checkpoints | CoCo-Prover zero-call scheduler ([arXiv](https://arxiv.org/html/2610.09681)) |
| Planner / sketcher | astra | short child | Problem framing, blueprint DAG and Lean skeleton (≥3 `sorry` lemmas), refinement of stalled nodes | Seed-Prover sketch model ([arXiv](https://arxiv.org/html/2512.17260v1)); Goedel-Architect |
| Librarian | sol | child | TheoremSearch + web + Mathlib search at intake and at claim time | Aletheia literature lesson ([arXiv](https://arxiv.org/html/2601.22401)) |
| Explorers | sol (astra for the hardest) | 3–6 children with strategy labels | Informal proofs, numerical experiments in Python | Aletheia generator; Hilbert reasoner |
| Critics | astra | child, fresh context, one rubric angle each | Logical gaps, intended-statement check, statement fidelity, literature | Aletheia separation; independent critics over debate ([arXiv 2509.05396](https://arxiv.org/html/2509.05396v2)) |
| Meta-verifier | sol | child | Confirms each objection exists by quoting the line before it downgrades a claim | DeepSeekMath-V2 ([arXiv](https://arxiv.org/abs/2511.22570v1)) |
| Statement formalizers | sol | 3–5 children | Candidate Lean statements against the vetted definitions file | ReForm, MathForm ([arXiv](https://arxiv.org/abs/2510.24592)) |
| Formal workers | sol | up to 20 rolling, 4,096 MB on the Lean image | One DAG node each, compile loop against the domain prelude, notebook memory | AxProverBase ([arXiv](https://arxiv.org/html/2602.24273v2)) |
| Constructors | sol | island children | Counterexample and construction search, exact snapping, certificate extraction | AlphaEvolve ([arXiv](https://arxiv.org/html/2511.02864)) |
| Auditor | none | Lean service + scripts | All acceptance gates | Lean reference ([4.36.0-rc2](https://lean-lang.org/doc/reference/4.36.0-rc2/ValidatingProofs/)) |
| Human | — | checkpoints | Top-level statement sign-off, novelty and significance claims | Gauss blueprint supervision ([Zulip](https://leanprover-community.github.io/archive/stream/219941-Machine-Learning-for-Theorem-Proving/topic/Math.2C.20Inc.2C.20and.20Gauss.20discussion.html)) |

The control loop has six stages, and the scheduler can resume any of them from checkpoint.

**Intake.** The librarian asks whether the problem is already known. The planner restates the problem and, following Price's observation that telling the model a problem is unsolved made it less productive, frames it as "not known to be open" in worker briefs ([Quanta](https://www.quantamagazine.org/how-ai-tore-through-a-mathematical-community-20260803/)).

**Exploration.** Explorers with distinct strategy labels draft informal arguments and run small numerical experiments. In parallel, constructors look for counterexamples to the conjecture itself. Astra critics in fresh contexts review the surviving drafts, a reviser addresses confirmed objections, and the loop is capped at k rounds. Without that cap, Aletheia-style dynamic loops make compute "cannot be precisely controlled" ([arXiv 2602.10177](https://arxiv.org/html/2602.10177)).

**Statement.** The faithfulness pipeline described below produces a frozen, human-signed challenge file.

**Blueprint.** The astra planner turns the accepted informal proof into a DAG. Each node holds a Lean statement, declared dependencies, an informal proof hint and retrieval hints. A node is admitted only if it elaborates, keeps the graph acyclic, survives a quick counterexample search, and passes back-translation. This is CoCo-Prover's admission rule, and it stops a false lemma from attracting twenty workers ([arXiv 2610.09681](https://arxiv.org/html/2610.09681)).

**Formal proving.** The scheduler refills each of the 20 slots as soon as a child finishes. Anthropic found synchronous batches bottleneck on the slowest child ([Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)). Each brief stays well under 64 KiB: the node statement, the signatures of its dependencies, retrieval hits, and a few-KiB digest of prior failures. Children return structured results ("proved", "false: counterexample X", "needs intermediate fact Y", "stuck at goal Z"), never transcripts.

**Audit and write-up.** Acceptance gates run, the librarian performs a second novelty check, and the run produces a human-readable summary with an autonomy/significance card in the style of Aletheia's ([arXiv 2602.10177](https://arxiv.org/html/2602.10177)).

When a node fails, the scheduler follows an escalation ladder synthesized from Hilbert, Seed-Prover and CoCo-Prover. First it tries deterministic automation (`exact?`, `aesop`, `grind`, `hammer`, `omega`, `decide`). Next comes a fresh sol worker with a new astra-written sketch, then astra decomposition into helper lemmas, then a counterexample search if falsity is suspected, and finally "parked". A disproved node is marked discarded, and only its dependents are downgraded to provisional and re-planned. This dependency-scoped rollback maps exactly onto V3's convention that critic objections downgrade typed claims.

Diversity has to be imposed when work is fanned out. Temperature alone does not provide it. ShinkaEvolve rejects candidates whose embeddings sit above **0.95 similarity**, and its bandit over model ensembles beat fixed ensembles ([arXiv 2509.19349](https://arxiv.org/abs/2509.19349)). AlphaEvolve found that mixing in cheaper models added useful variance ([arXiv 2511.02864](https://arxiv.org/html/2511.02864)). Workers on the same node should therefore get different strategy labels, retrieval sets or informal sketches. They should never see sibling attempts in progress, only the post-hoc failure digest, which guards against the herding documented in multi-agent debate ([arXiv 2509.05396](https://arxiv.org/html/2509.05396v2)). Critics follow the same rule. Run 2–3 independent astra critics, each on a distinct rubric angle and blind to the others' verdicts. Aggregate pessimistically, so that one meta-verified fatal objection downgrades the claim, following DeepSeekMath-V2 ([arXiv 2511.22570](https://arxiv.org/abs/2511.22570v1)). Give critics the claim and the statement, not the generator's reasoning narrative, to limit correlated approval between same-family models. No study in the notes measures that collusion directly.

## Lean runs in a dedicated image or service, never in a default 512 MB job

These are the platform's production container limits, as the operator reported them on 2026-12-01:

- **Memory:** 512 MB per job (`MAX_MEMORY_MB=512`). A manifest may request up to 4,096 MB, but the 512 MB is probably a cap that the request cannot raise, so the operator may have to raise it before Lean can run. A child's `memory_mb` can only lower the manifest value.
- **Scratch:** 20 GiB per run across `/work` and `/tmp`, with `HOME=/tmp/home`. This is on disk, not in memory.
- **Free-disk guard:** a job stops when its server has less than 3 GiB of free disk.
- **Root filesystem:** read-only.
- **Images:** neither approved image contains Lean or SymPy.

`agents/instructions.md` §4 and §10 still say 2,048 MiB and 64 MiB of in-memory scratch, so they are out of date.

The public evidence says `import Mathlib` is heavy. Mathlib's `.olean` files were already about 3.1 GB on disk in 2023 ([Lean WITS 2023](https://lean-lang.org/talks/WITS2023.pdf)). Zulip users report that 8 GB is "not enough to reliably `import Mathlib`" ([Zulip](https://leanprover-community.github.io/archive/stream/113489-new-members/topic/Memory.20consumption.20of.20mathlib.html)). Kimina's default cap is 8 GB per REPL ([Kimina](https://github.com/project-numina/kimina-lean-server)). To check what a *narrow* import costs on the lab's own pin, I measured local runs on 2026-12-01: Windows, Lean 4.36.0-rc2, Tau Ceti's Mathlib, peak memory sampled every 100 ms.

| Lean workload | Peak working set | Peak committed (private) | Wall time |
|---|---|---|---|
| Core Lean only, no imports | ~300 MB | ~480 MB | 42 s (cold, includes `lake env` start-up) |
| Domain prelude: `Matrix.Rank`, `NonsingularInverse`, `LinearCombination`, `NormNum`, `FinCases` | 1.3 GB | 3.0 GB | 25 s |
| Tau Ceti `MarkovChain.FirstPassage` plus `SpecialFunctions.Pow.Real` | 1.7 GB | 4.0 GB | 30 s |
| `import Mathlib` | not measurable locally | — | — |

The local Mathlib build is partial: 2,830 of 8,696 modules, taking 2.5 GB on disk. A full build therefore extrapolates to about 7–8 GB, and the Windows toolchain is 3.2 GB. Windows working set and Linux cgroup accounting differ. In particular, it is unknown whether memory-mapped `.olean` pages count toward the job limit, which would mean thrashing rather than an out-of-memory kill. Phase 0 must repeat this on doppio, reading `memory.peak`.

Five design rules follow.

1. **No Lean in a default 512 MB job.** Core Lean alone nearly fills it.
2. **No `import Mathlib`, even at 4,096 MB.** Every Lean file the harness compiles starts from a fixed **domain prelude**: a short, versioned list of Mathlib and Tau Ceti modules covering matrices, finite sums, `norm_num`, `linear_combination`, `fin_cases` and the Tau Ceti Markov-chain files. The librarian filters Mathlib search hits to the prelude's import closure. Widening the prelude is a deliberate planner decision that triggers a rebuild, never something a worker does on its own. A narrow prelude also cuts import time and limits the surface for statement tricks.
3. **No per-child Mathlib download.** Twenty children each holding a toolchain plus Mathlib (about 10 GB each) would need about 200 GB of server disk and trip the 3 GiB free-disk guard. They would also spend minutes downloading before doing any work.
4. **Read-only root.** `elan` can install only under `HOME=/tmp/home`, and only for the life of one run. Anything permanent has to come from an image or a service.
5. **Non-Lean roles stay small.** The scheduler, librarian, critics and NumPy construction search fit in 512 MB on small graphs. Roles that wrap the Node-based `claude` or `codex` CLI need measuring. `astra_swarm.py` already requests 1,024 MB per astra child, so the manifest must declare at least that much.

The design depends on one choice: where Lean runs. There are three options, in order of preference.

- **Option 1, preferred: a Lean runtime image.** The operator builds an approved `research-agent-lean:v1`. It is the runtime image plus Lean 4.36.0-rc2, the lab's Lake project with prebuilt Mathlib and Tau Ceti `.olean` files, `leanprover-community/repl`, and SymPy.
  - The read-only root is no obstacle, because Lean only reads `.olean` files, and image layers are shared, so twenty children add no disk.
  - Formal-worker children declare 4,096 MB. Each starts one REPL with the prelude, paying about 25–30 s once, and keeps it warm for every attempt in that child. This restores in-worker compile feedback, the largest single gain AxProverBase measured.
  - At about 1.5–2 GB per warm REPL, twenty Lean workers at once need about 30–40 GB on doppio. The scheduler can cap how many Lean children run at once if that is too much.
- **Option 2: a central check service outside the job system.** The operator runs a persistent Kimina Lean Server, FastAPI over warm REPLs with header caching and `MAX_REPL_USES` recycling ([arXiv 2504.21230](https://arxiv.org/html/2504.21230)), rebuilt with `LEAN_SERVER_LEAN_VERSION=v4.36.0-rc2` on doppio.
  - Workers stay at 512 MB and call `POST /verify`.
  - With the prelude instead of `import Mathlib`, 8–12 warm REPLs need roughly 16–24 GB. This replaces this report's earlier 64–96 GB estimate.
  - **Not possible under the current platform rules.** `agents/instructions.md` §5 says jobs cannot reach lab machines, including the server they run on. This option would need the operator to change that rule.
  - It also requires an operator decision, because it runs outside platform sandboxing. It must reject `import` lines that do not match the prelude, enforce timeouts and `maxHeartbeats`, and run builds in a sandbox, because "Lean tactics and other meta-code can perform arbitrary actions when run" ([Lean reference](https://lean-lang.org/doc/reference/4.36.0-rc2/ValidatingProofs/)).
  - A thin wrapper over LeanInteract is the alternative, but its documented support ends at v4.36.0-rc1 ([LeanInteract](https://github.com/augustepoiroux/leaninteract)).
- **Option 3: parent-hosted checking.** This works today, without operator help. The parent declares 4,096 MB and installs `elan`, the toolchain and `lake exe cache get` into its 20 GiB scratch once, about 10 GB and several minutes. It becomes the only process that runs Lean.
  - Workers turn into proposers: they return candidate proofs, the scheduler compiles them, and a follow-up child gets the errors.
  - Every repair round costs a child start-up of minutes and uses the 500-child budget faster, and Lean shares 4 GB with the scheduler.
  - Use it for phase 0 and bootstrapping only.

**Overflow.** AXLE, Axiom's free hosted service with 14 Lean tools and an MCP server ([arXiv 2606.26442](https://arxiv.org/abs/2606.26442)), can absorb public, non-sensitive checks only. Code sent there leaves the lab, and its support for rc2 or Tau Ceti is unconfirmed.

**Goal-state inspection.** lean-lsp-mcp gives planner children a way to inspect goal states ([lean-lsp-mcp](https://pypi.org/project/lean-lsp-mcp/)), but it is practical only under Option 1 at 4,096 MB or as part of the Option 2 service. Its memory caps are not enforced on Windows, and local Loogle alone needs 7–13 GiB, so Loogle stays remote.

**Shared-dataset bundle.** A dataset holding a trimmed toolchain plus the prelude's `.olean` closure could fit under the 4 GiB dataset cap. That would be a stopgap between Options 1 and 3, but only if datasets are not copied once per child, which the operator would need to confirm.

Retrieval belongs to the same shared-service layer. LeanSearch answered natural-language queries in about 0.4 s and Lean Finder in about 1.4 s. Loogle took 0.7 s but is rate-limited to 3 requests per 30 s remotely ([provers notes, own probes](https://leansearch.net/search); [Loogle](https://loogle.lean-lang.org/json?q=Real.sqrt,%20Real.exp)). LeanHammer runs premise selection locally as of v4.36.0, but needs a version pin matched to rc2 ([LeanHammer](https://github.com/JOSHCLUNE/LeanHammer)). All of these calls should go through a caching proxy, so twenty agents do not hammer public endpoints. The cautionary precedent is `polyrith`: its SageMathCell backend shut down after being overwhelmed, possibly by AI agents spamming calls, and the tactic is now unsupported ([Zulip](https://leanprover-community.github.io/archive/stream/239415-metaprogramming-/-tactics/topic/Is.20there.20a.20substitute.20for.20polyrith.20yet.3F.html)). Certificates such as `linear_combination` coefficients should therefore be computed locally in SymPy.

## Nothing counts as proved until a mechanical gate and a frozen statement agree

The Lean 4.36.0-rc2 reference explicitly counts "un-reviewed AI-generated proofs" as potentially malicious. It defines four assurance levels: build, `#print axioms`, `lean4checker --fresh` replay, and `comparator`. The last is the "gold standard" for "unaligned AI" ([Lean reference](https://lean-lang.org/doc/reference/4.36.0-rc2/ValidatingProofs/)). This threat model is grounded in incidents. A front-end bug in `apply?` before Lean 4.20 silently dropped theorems, which let three DeepSeek-Prover-V2 "proofs" through ([arXiv 2606.29493](https://arxiv.org/pdf/2606.29493)). Kimina models habitually used `native_decide` ([Zulip](https://leanprover-community.github.io/archive/stream/219941-Machine-Learning-for-Theorem-Proving/topic/A.20more.20robust.20RL.20pipeline.3F.html)). In January 2026 Hanson posted a declaration that fools both lean4checker and SafeVerify through environment hacking, and its patch status is unknown ([Zulip](https://leanprover-community.github.io/archive/stream/270676-lean4/topic/SafeVerify-passing.20kernel.20soundness.20exploit.html)). One more detail matters for the axiom check. Since Lean 4.29, native evaluation adds **per-proof axioms with `_native` in the name**, and `Lean.trustCompiler` was removed in 4.35.0 ([Lean reference](https://lean-lang.org/doc/reference/4.36.0-rc2/ValidatingProofs/); [Zulip](https://leanprover-community.github.io/archive/stream/270676-lean4/topic/Heads.20up.3A.20changes.20to.20native_decide.20(and.20bv_decide).html)). A deny-list written for older Lean will miss these axioms. The gate must use an **allowlist**. This has been confirmed on the lab's toolchain. Locally on 4.36.0-rc2, `theorem natTest : 2 ^ 10 = 1024 := by native_decide` reports `'natTest' depends on axioms: [propext, natTest._native.native_decide.ax_1_1]`.

| Gate | When | Check | Who runs it |
|---|---|---|---|
| G0 worker loop | Every attempt | Compiles against the domain prelude (worker REPL or check service); target statement hash unchanged; no `sorry` in the submitted node | Worker REPL or service, reported to the worker |
| G1 node acceptance | Before a node becomes "stable" | Build in the canonical context; `#print axioms` ⊆ {`propext`, `Classical.choice`, `Quot.sound`}; scan rejects `axiom`, `sorry`, `native_decide`/`decide +native`/`bv_decide`, `implemented_by`, `extern`, `unsafe`, `debug.skipKernelTC`, `run_cmd`/`elab` environment edits, and local `notation`/`macro`/`instance` touching statement symbols; statement diff against the frozen DAG | Scheduler; worker reports are never trusted |
| G2 milestone | Whole-project assembly | `lake build` with zero warnings, `autoImplicit false`, `lean4checker --fresh`, static misformalization checkers | Scheduler / CI |
| G3 release | Anything reported externally or sent to Tau Ceti | `comparator` against the human-owned challenge file in a `landrun` sandbox, with nanoda as a second kernel; Tau Ceti `correctness` rubric | Human-triggered |
| Canaries | Every run | Known-false statements and statement/negation pairs; any "success" means the checker was gamed | Scheduler |

The trust base the lab should state publicly is Lean's logic, the kernel plus nanoda, comparator's plumbing and sandbox, and the challenge statement. The challenge statement is the one assumption comparator cannot discharge ([comparator README](https://raw.githubusercontent.com/leanprover/comparator/master/README.md)). Comparator's maturity on rc2 is itself unverified. A February 2026 Zulip thread reports a v4.27.0-rc1 tag and setup friction ([Zulip](https://leanprover-community.github.io/archive/stream/113488-general/topic/Does.20anyone.20use.20Comparator.3F.html)), so G3 should be built and tested on a toy project early. Unsolved DAG nodes should be declared with `proof_wanted` wherever possible rather than as `sorry` theorems. Then an unproved statement cannot become a usable fact for an unrelated task ([arXiv 2606.29493](https://arxiv.org/pdf/2606.29493)), and G1's transitive axiom trace catches any `sorryAx` that leaks through declared dependencies.

Typed claims in the registry should encode *how* something was verified. Only the top tier may be called "proved". This extends V3's claim types:

| Claim type | Meaning | Promotion requirement |
|---|---|---|
| `kernel_verified` | G1 passed (G3 for release) | Mechanical only |
| `kernel_disproved` | Negation or counterexample proved in Lean | Mechanical only |
| `exact_certified` | Independent exact Python check (SymPy `Rational`) of a computation | Two implementations agree |
| `critic_agreed` | 2–3 independent astra critics, no surviving meta-verified objection | Pessimistic aggregation |
| `single_critic` / `numerically_observed` / `unreviewed` | Weaker evidence | — |

Lemma status (stable / provisional / discarded) is tracked separately from claim type. Anything that depends on a node below `kernel_verified` stays provisional.

### Statement faithfulness is where the swarm will fail first

The kernel certifies proofs, not meaning. The measured defect rates are large. About **40% of miniF2F statements** contained an error ([arXiv 2511.03108](https://arxiv.org/html/2511.03108v1)). **56% of ProofNet formalizations** are unfaithful and 28% are outright false ([ICML 2026](https://icml.cc/virtual/2026/82611)). Human experts err on up to **38.5%** of ReForm's ConsistencyCheck items ([arXiv 2510.24592](https://arxiv.org/abs/2510.24592)). At research scale, Aristotle settled Erdős #124 through a weaker formulation than Erdős intended ([arXiv 2606.29493](https://arxiv.org/pdf/2606.29493)). Gauss produced misformalized lemmas that "simply skipped" content ([Zulip](https://leanprover-community.github.io/archive/stream/219941-Machine-Learning-for-Theorem-Proving/topic/Math.2C.20Inc.2C.20and.20Gauss.20discussion.html)). Seed-Prover's Erdős claims included simplified versions "due to mis-formalization" ([arXiv 2512.17260](https://arxiv.org/html/2512.17260v1)). The 2025–26 literature converges on a layered pipeline: generate several candidates, compile them, check semantic consistency by back-translation and an LLM judge, then repair locally ([arXiv 2603.24372](https://arxiv.org/abs/2603.24372); [arXiv 2604.25031](https://arxiv.org/abs/2604.25031)).

The harness should run that pipeline in eight steps, which together are the most important process in the design.

1. **Vetted definitions file.** The lab first writes, by hand, a Lean file defining finite weighted graphs with boundary, transition matrices, reversibility, the boundary observation K_t = (P^t)|_{B×B}, first-passage quantities and the gauge normalization. Each definition carries sanity lemmas and a nontrivial witness. Workers formalize against these definitions and never invent their own.
2. **Statement-shape library.** The lab also maintains statement shapes such as `Identifiable` and `NonIdentifiable`.
3. **Search before drafting.** The librarian searches existing names through LeanSearch, Lean Finder and TheoremSearch `formality=formal` before anything is drafted.
4. **Candidate drafts.** Three to five sol formalizers draft candidate statements with `autoImplicit false`.
5. **Compile and screen.** Each candidate is compiled with `sorry`, then run through static checkers. These are the Faults paper's semantic-guard checkers for Nat subtraction, division by zero, vacuous hypotheses and empty domains. Their 76% precision means a sol filter should triage the hits ([atp-checkers via arXiv 2606.29493](https://arxiv.org/pdf/2606.29493)).
6. **Short Lean probes.** Short Lean attempts try to prove `False` from the hypotheses, prove the negation, and exhibit a satisfying instance.
7. **Back-translation and judgment.** A different model, or at least a stripped-context sol call, back-translates each survivor to avoid the "echo" failure. An astra judge then compares all candidates against the source, and disagreements between candidates mark the ambiguous parts of the source.
8. **Human sign-off.** A human signs the top-level statement, which is then frozen as the comparator challenge file and becomes read-only to every worker.

Lemma statements inside the DAG get steps 4–7 automatically, without human sign-off. A "**suspiciously easy**" alarm, which fires when a node closes instantly by `simp`, `omega` or `exfalso`, or the main theorem falls far below its expected cost, triggers a re-audit. This is the Aletheia "easiest reading" failure translated into Lean.

The lab's domain makes these hazards concrete. Blåsten–Isozaki–Lassas–Lu's Theorem 1.5 recovers the graph and weights **"up to a constant"** under a Two-Points Condition ([TheoremSearch hit for arXiv 2107.00494](https://api.theoremsearch.com/search)). A non-identifiability statement that does not quotient out joint scaling of μ and c is therefore vacuous. Positivity of μ, nonnegativity and symmetry of c, connectivity, the exact boundary set, discrete versus continuous time, and Laplacian normalization all have to appear in the statement. Each one is a place where an agent will pick the easy reading. Tau Ceti's `correctness` rubric already encodes the right adversarial stance. It hunts quantifier and edge-case errors, flags "real content moved into assumptions", and requires every new `Prop`-valued definition to have a consuming theorem or a nontrivial witness, "since otherwise its faithfulness is unfalsifiable" ([TauCetiReview](https://github.com/TauCetiProject/TauCetiReview/blob/main/rubrics/correctness.md)). The harness's fidelity critic should use that rubric verbatim, so that output arriving at Tau Ceti has already survived the review it will face.

## Counterexamples become exact certificates, not floating-point screenshots

Construction discovery has its own loop and its own trust problem: **the evaluator is the specification**. AlphaEvolve's study of 67 problems documents "leaky verifiers". Discretized positivity and numerical integration were exploited to produce impossible scores, and kissing configurations needed floating-point loss below about 1e-20 before simple arguments could make them exact. Only one result, finite-field Kakeya in d=3, was fully formalized in Lean ([arXiv 2511.02864](https://arxiv.org/html/2511.02864)). A Lean-first construction branch would therefore exceed the current state of the art, and that is a defensible research contribution in itself. The notes found **no published Lean formalization of a graph inverse-problem counterexample**, so this is open territory.

The branch has six steps, and every artifact is untrusted until the last one.

1. **Explore numerically.** Constructors search with NumPy/SciPy, which fits in 512 MB containers for small graphs. The search runs over small graph structures (enumeration, or Wagner/PatternBoost-style local search plus learned sampling ([arXiv 2104.14516](https://arxiv.org/pdf/2104.14516); [arXiv 2411.00566](https://arxiv.org/abs/2411.00566))) and over weights. A typical objective is min over μ′ ≠ μ of the boundary-data discrepancy under explicit gauge normalization, or the smallest singular value of the identifiability Jacobian.
2. **Snap to exact values.** The best approach is to fix c and μ as rationals up front and solve for the free parameters symbolically. Non-identifiability is algebraic, and Cayley–Hamilton reduces "for all t" to t < n.
3. **Re-check exactly.** An independent exact re-check uses SymPy `Rational`. SymPy is not in the approved images. With 20 GiB of disk scratch, `pip install --target /work/pkgs sympy mpmath` is feasible per run, since both are pure Python, until the operator adds SymPy to the image. The second, independent implementation can use the standard library's `fractions.Fraction` for exact matrix products and powers, so that check needs no third-party code at all. The kernel-certified Erdős-364 work did the same, cross-checking against an independent Python engine and proving generator completeness once ([arXiv 2609.25011](https://arxiv.org/abs/2609.25011)).
4. **Extract a certificate.** The certificate takes one of several forms: an intertwiner S with S P₁ = P₂ S acting as the identity on the boundary, explicit kernel vectors, a nonzero minor with its index sets, an explicit inverse, `linear_combination` coefficients, LP duals, or a Peyrl–Parrilo-rounded SOS ([Peyrl–Parrilo](https://www.mit.edu/%7Eparrilo/pubs/files/PeyrlParrilo-ComputingSumOfSquaresDecompositionsWithRationalCoefficients.pdf)).
5. **Emit Lean.** The certificate is written into a fixed Lean template from the statement-shape library. The search agent never writes the theorem statement freely.
6. **Gate.** The emitted file passes through G1 plus a vacuity check that the witness satisfies positivity and connectivity.

Certificates are necessary, not just elegant, because Lean cannot compute what the agent will want it to. `Matrix.rank` is noncomputable ([Mathlib docs](https://leanprover-community.github.io/mathlib4_docs/Mathlib/Data/Matrix/Rank)). `decide` hits recursion limits on 6–8-dimensional determinants, and Mathlib maintainers handled E8 by exhibiting an integer inverse and checking the product ([Zulip](https://leanprover-community.github.io/archive/stream/287929-mathlib4/topic/Tactic.20for.20determinants.html)). Kernel reduction behavior also shifts across versions, as when well-founded definitions became opaque in 4.19 ([Zulip](https://leanprover-community.github.io/archive/stream/270676-lean4/topic/decide.20regression.html)). The harness should prefer, in order:

1. short `norm_num`/`ring`/`linear_combination` proofs over small certificates;
2. `decide +kernel` on denominator-cleared Nat or Int data, which is GMP-accelerated;
3. reflection with a verified checker;
4. `native_decide` only for exploration, never past G1.

The lab's own `Lean Formalization/PROOF_AUDIT.md`, item 11, already plans to prove generic rank from "one full-rank witness". That is exactly this construction-to-certificate step. Dettling et al.'s non-identifiable graph family (arXiv 2209.03835, Cor. 38) is a model for stating counterexamples as parametric families ([arXiv](http://arxiv.org/abs/2209.03835v2)).

Two scheduling choices tie this branch to the proof branch. First, **disproof-first triage**. Aristotle's negation branch and Seed-Prover's use of a cheap NL prover to kill bad lemmas both say that every proposed lemma should face a counterexample search before formal effort is invested in it ([arXiv 2510.01346](https://arxiv.org/html/2510.01346v1); [arXiv 2512.17260](https://arxiv.org/html/2512.17260v1)). Second, the scale of evolutionary search. LLM program evolution with islands is warranted only when the lab wants *parametric families* of counterexamples. That is AlphaEvolve's "finite cases → formula for all n" mode, which works best for "a clever combination of standard ideas" ([arXiv 2511.02864](https://arxiv.org/html/2511.02864)). Otherwise classical search plus symbolic solving is cheaper. When islands are used, each child is one island's generation batch, the scheduler holds the program database, and the scorer uses exact or rational arithmetic with explicit non-degeneracy constraints. For a problem family with many small, similar statements, the Equational Theories Project shows the right order of operations: run brute-force finite search and ATPs first, and call LLMs only on the residue ([arXiv 2512.07087](https://arxiv.org/html/2512.07087v2)).

## TheoremSearch guards novelty at both ends of every run

Literature failure is the most embarrassing failure mode in the field, and also the most common. OpenAI's October 2025 claim of 10 "solved" Erdős problems turned out to be literature finds, and the tweet was deleted ([arXiv 2601.22401](https://arxiv.org/html/2601.22401)). Nine of Aletheia's 13 "meaningful" results were already in the literature ([arXiv 2602.10177](https://arxiv.org/html/2602.10177)). One hobbyist "fell for this twice" on Erdős #333, which Erdős himself had settled in 1977 ([Quanta](https://www.quantamagazine.org/how-ai-tore-through-a-mathematical-community-20260803/)). TheoremSearch is well suited to guarding against this. It indexes about 9.2M theorem statements at theorem granularity, mostly arXiv plus ProofWiki and Stacks, with LLM-written "slogans". It reaches **45.0% Hit@20** on mathematician-written queries, against 19.8% for ChatGPT 5.2 with search ([arXiv 2602.05216](https://arxiv.org/abs/2602.05216)). In the researchers' live test it returned Blåsten–Isozaki–Lassas–Lu (arXiv 2107.00494) at **rank 1** for the lab's vertex-weight reconstruction query ([own test](https://api.theoremsearch.com/search)).

The librarian should call TheoremSearch at two points in every run. At **intake**, it asks whether the problem is known, which theorems it resembles, and which dependency lemmas they use. At **claim time**, before any "new" label, it asks whether the result has already been done. Each novelty verdict is logged as "prior art found", "rediscovered", or "no prior art found after queries X on date D", following Aletheia's categories. The integration details come from the live probes. Call `GET /warm` at startup. Use `POST /search` first, and fall back to `GET /graph/embedding`, which returns 405 on POST; the lab's client already does this correctly. Set timeouts of at least 30 s, since latency ran 3.5–23 s cold. Cache results across children. Never threshold on absolute score, because scores sat in a narrow 0.59–0.75 band and citation counts were often 0 ([openapi.json](https://api.theoremsearch.com/openapi.json)). `GET /graph/statement/{id}?direction=src` pulls a known theorem's dependency lemmas. The planner can use them as blueprint seeds, and `/statement/{id}` returns proof text that explorers can adapt. Both uses are untested. With `formality=formal`, TheoremSearch also finds Mathlib declarations. Its snapshots ("Mathlib_v427–v429") lag the lab's toolchain, though, so every name must be re-checked with `#check` on rc2 ([own test](https://api.theoremsearch.com/graph/embedding)). Three gaps remain: it did not index Tau Ceti, its corpus is arXiv-heavy, and its rate limits are undocumented. Web search and a human check therefore remain mandatory for any claim the lab publishes. Aletheia's authors themselves call their own novelty classifications "at best, an upper bound" ([arXiv 2601.22401](https://arxiv.org/html/2601.22401)).

## Hard budgets, stopping rules and provenance make conditions comparable

The literature gives budget reference points rather than prescriptions:

- Seed-Prover 1.5 spent about 10–40 H20-GPU-days per problem. Its solves grew log-linearly, and most arrived early, with a tail to hour 53 ([arXiv 2512.17260](https://arxiv.org/html/2512.17260v1)).
- CoCo-Prover capped runs at **$30 per problem** and optimized "1[solve] − λ·Cost" ([arXiv 2610.09681](https://arxiv.org/html/2610.09681)).
- Aleph publishes caps of $100, $300 and $1,000 ([Logical Intelligence](https://logicalintelligence.com/aleph-prover-final.html)).
- AxProverBase averaged about $12.6 per sample ([arXiv 2602.24273](https://arxiv.org/html/2602.24273v2)).
- Anthropic found that token usage explained **80%** of variance in research-agent performance, and that multi-agent runs cost about 15× the tokens of chat ([Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)).

Given 500 children and 20 concurrent slots, a 24-hour run is about 25 "waves". The proposed allocation below is an inference, not a measured optimum. No source gives an astra:sol ratio for theorem proving.

| Bucket | Children | Tier |
|---|---|---|
| Intake and claim-time literature checks | 20 | sol |
| Statement QA (formalizers, back-translation, probes) | 40 | sol, plus astra judge |
| Informal exploration and revision | 60 | sol, astra for the hardest |
| Planning, sketching, refinement of stalled nodes | 30 | astra |
| Formal lemma workers | 235 | sol |
| Construction / counterexample search | 50 | sol |
| Critics and meta-verification | 45 | astra / sol |
| Final audit write-up and late-run reserve | 20 | mixed |

Each node gets 3–4 diverse sol attempts per round. Each attempt is capped at Seed-Prover's ≤28 tool calls and 64K-token context, with self-summarization into the node's notebook when the budget runs out. A node escalates up the ladder after R rounds. Allocation across open nodes should favour nodes that unblock many downstream nodes, have a reasonable estimated success rate and are cheap. This is a UCB-style rule extrapolated from ShinkaEvolve's model bandit and CoCo-Prover's cost-weighted router; no proof-DAG study validates it. Following AlphaEvolve's thread-count finding, run wide (all 20 slots) during exploration, then fewer, longer children once a line looks promising ([arXiv 2511.02864](https://arxiv.org/html/2511.02864)).

Stopping rules:

1. Stop the run when the target passes G1 with a clean axiom audit.
2. Park a node whose budget is exhausted after k planner reviews with no new refinement.
3. Halt globally when the marginal solve rate per dollar over the last W waves falls below a threshold.
4. Always checkpoint the DAG, lemma cache, failure log and ledger, so a later run can resume at greater depth, as in Seed-Prover's 4→8 restart.

Provenance has to be designed around the artifact limit of **≤50 MiB and ≤100 files**. Every attempt, failures included, writes one JSONL record. Failures are what give the success rates proper denominators and expose reward hacking. Each record holds:

- the task ID and the hashes of the statement and challenge files;
- the `lean-toolchain` string, the Mathlib SHA and `lake-manifest.json`;
- the harness git SHA, condition flags and seed;
- the role, model and tier, and the prompt hash, with full prompts stored once;
- all tool calls, including Lean inputs and outputs;
- tokens and cost, under a pinned price-table hash (Tau Ceti's `prices_sha` pattern ([TauCetiReview](https://github.com/TauCetiProject/TauCetiReview)));
- wall-clock time and slot;
- the final `.lean` file, the build log, the `#print axioms` output, and the lean4checker and comparator verdicts;
- the static-checker report and the judge verdicts with model IDs;
- human reviewer minutes and verdict;
- the literature log;
- a final label (proved / disproved / faithful? / novel?).

These fields follow the Faults paper's call to "record the exact proof artifact" and the toolchain fork ([arXiv 2606.29493](https://arxiv.org/pdf/2606.29493)). They also follow Tao's suggestion to keep the prompt as an artifact, measuring "AI complexity" as the smallest prompt that reliably reconstructs the proof ([MIT notes of Tao talk](https://web.mit.edu/~ywang02/www/blog/nas-formalization/posts/01-tao-introduction-and-motivations.html)). The run packs these records into a handful of compressed files: attempt records, the Lean project, certificates, and the report. If the lab has durable storage outside the artifact store, full transcripts should go there.

### An evaluation plan built for the lab's actual research question

The lab wants to know how AI proof development changes with **computational feedback, counterexamples and human guidance under matched budgets**. Public benchmarks cannot answer that question. Competition sets are saturated and carry 10–60% statement defects. Research-level formal sets are nearly unsolved: FATE-X is 0% for specialist provers and RLMEval's best is 10.3% ([arXiv 2511.02872](https://arxiv.org/abs/2511.02872); [arXiv 2510.25427](https://arxiv.org/abs/2510.25427v1)). Defects also bias scores asymmetrically. Weakened statements inflate scores and unprovable ones deflate them ([arXiv 2606.29493](https://arxiv.org/pdf/2606.29493)).

The lab should build an **in-domain, version-pinned benchmark** of 30–100 tasks following RLMEval's "lemmas from real blueprints" template. Sources are the two anchor papers (arXiv 2107.00494 and 2407.17222), `PROOF_AUDIT.md` and Tau Ceti roadmap items. Each statement is written as a `proof_wanted` / comparator challenge file, passed through the statement-QA pipeline and signed by a human. The set should be split into public and private halves and seeded with false and vacuous canaries. Task types should be mixed: true lemmas, false conjectures with small counterexamples, and identifiability claims that need certificates.

Each condition varies one factor from a fixed full-harness baseline under identical caps on children, tokens, dollars and wall-clock time:

- Lean feedback during search on or off. Final scoring still uses the same gate.
- The counterexample and compute tools on or off.
- Human hints on or off. Hints follow a fixed protocol of minutes at fixed checkpoints, logged as text so the human's contribution is measurable.
- Component ablations: critic on or off, and diversity enforcement on or off.

The lab already runs three-seed ablations of this shape for V3. Each cell needs at least three seeds.

Metrics:

- solve-rate curves over cost rather than single pass@k numbers;
- cost per solved task;
- disproofs counted separately from proofs, since counterexample tools will "solve" false statements that pure provers fail on;
- **kernel-accepted versus accepted-and-faithful**, where a gap between the two is the reward-hacking signal;
- human minutes per accepted result;
- critic block rate by rubric angle;
- bootstrap confidence intervals.

A small external slice, such as ProofNet-Verified or a FATE-M subset, anchors the harness against published systems. Tau Ceti's finding that an author checklist and plain review "each caught defects the other missed" in a 16-PR pre-launch test is the right kind of small, decisive ablation to copy ([TauCetiReview rubrics](https://github.com/TauCetiProject/TauCetiReview/blob/main/rubrics/README.md)).

## Risks, unresolved questions and a six-phase build

**Misformalization** is the top risk. It is the failure every frontier system has shown and the one the kernel cannot catch. The mitigations are the human-signed challenge file, the frozen-statement diff and the fidelity critic. Expert bandwidth, not compute, becomes the binding constraint, as it did for Aletheia and Erdős.

**Checker gaming** grows with tool access. That is why canaries matter most in the "computational feedback on" condition.

**Mathlib coverage** is thin for finite Markov chains. TheoremSearch's formal search returned only weak matches for stationary-distribution uniqueness, so the definitions file and Tau Ceti's first-passage work are on the critical path.

**Social debt** is real. The 24-dimension sphere-packing team found Math Inc's AI-generated code "difficult to read" and is building on its own earlier code instead ([CMU](https://www.cmu.edu/math/news-events/articles/2026/0908_hariharan-fields-formalizing-proofs.html)). Tao observes that agents fail to factor out shared lemmas and loop instead of asking for help ([MIT notes](https://web.mit.edu/~ywang02/www/blog/nas-formalization/posts/01-tao-introduction-and-motivations.html)). The harness should therefore enforce Mathlib naming, lemma deduplication, Tau Ceti's 1,250-line PR cap and a "request human help" exit on every parked node.

**Multi-agent systems fail through system design more than model limits.** MAST attributes most of the failures in 1,600 traces to design and inter-agent misalignment ([arXiv 2503.13657](https://arxiv.org/html/2503.13657v3)). The structured child-result schema is the main defense against this.

Several questions remain open:

- **The name.** Does "abilich" mean Aletheia?
- **Where Lean runs.** Will the operator approve a Lean runtime image (Option 1) or a persistent check service (Option 2)? On Linux under cgroup accounting, what is the real peak memory of the domain prelude, and do mapped `.olean` pages count toward the 4,096 MB cap? Are datasets copied once per child?
- **Toolchain.** Do Kimina, LeanInteract, `repl`, LeanHammer, lean4checker (possibly renamed) and comparator build on 4.36.0-rc2?
- **Tau Ceti's axiom allowlist.** The exact list is not public. Its README says axiom checks run in `lake test` and staging CI ([Tau Ceti](https://github.com/TauCetiProject/TauCeti)).
- **Back-translation.** Is a second model family available for it, or will same-family echo bias the check?
- **Model capability and scale.** How do sol-tier workers compare with astra on research-style Lean nodes? How large can n and t get before `norm_num` matrix-power proofs time out?

| Phase | Deliverable | Exit criterion |
|---|---|---|
| 0. Infrastructure | Operator request for a Lean runtime image (Option 1) or check service (Option 2), with parent-hosted checking (Option 3) as the interim; versioned domain prelude; G0–G2 gate scripts with allowlist; canary suite; caching retrieval proxy (TheoremSearch, LeanSearch, Loogle) | Prelude REPL `memory.peak` measured on doppio within the 4,096 MB cap; canaries all rejected; the `_native` axiom (already confirmed locally on rc2) is blocked by the allowlist |
| 1. Single-node loop | Sol worker with compile feedback, notebook memory, statement-unchanged check | Closes a target fraction of ~20 known lemmas from `PROOF_AUDIT.md` / Tau Ceti |
| 2. Swarm core | Model-free scheduler, DAG with stable/provisional/discarded status, rolling 20-slot dispatch, failure digests, lemma cache, ledger, checkpoint and resume, astra planner children | 24-h run completes within 500 children with no lost state; resume works |
| 3. Faithfulness and informal layer | Vetted definitions file, statement-shape library, static checkers, back-translation, astra judge, human sign-off step; explorer → critic → meta-verifier → reviser loop | Benchmark statements pass QA; seeded misformalizations caught |
| 4. Construction branch | Numeric search, exact snapping, SymPy re-check, certificate emitters (intertwiner, kernel vector, minor, inverse), Lean templates | One graph non-identifiability counterexample `kernel_verified` end to end |
| 5. Release and evaluation | comparator + nanoda in landrun; provenance packing within artifact limits; in-domain benchmark; matched-budget ablations | Ablation table with CIs; one result submitted through Tau Ceti review |

## Conclusion

The field's lesson is that discovery and verification have separated. Frontier models now generate plausible mathematics cheaply, so the scarce goods are faithful statements, honest novelty judgments and expert attention. A university lab cannot out-compute DeepMind, but it can out-*audit* most published systems. The steps that make this possible are freezing human-signed challenge statements, refusing any "proved" label short of an orchestrator-side kernel gate, scoring disproofs separately, and logging every failed attempt with its cost. The combination is uncommon in the published record, where AlphaEvolve formalized one construction in 67 and Aletheia's verifier passed mostly flawed or vacuous answers.

That reframes the lab's research question. "Does computational feedback help AI prove theorems?" is only measurable if the harness can tell a real proof from a gamed checker and a faithful statement from an easy misreading. The gap between kernel-accepted and accepted-and-faithful results is therefore likely to be the lab's most informative metric, more so than raw solve rate. Graph inverse problems are a good place to measure it. Their failure modes (gauge symmetry, positivity, boundary choice) are concrete enough to check mechanically, and their counterexamples reduce to small exact certificates Lean can verify. No published counterpart was found for this domain.
