# Open Lean Provers, Statement Autoformalization, and Lean 4 Tooling/Retrieval for an Agent Harness

*Research notes compiled 2026-12-01. Every claim is sourced. "Own test" means a live probe I ran from this machine on 2026-12-01; the latencies are single samples from a residential connection, not benchmarks. Harness context: Linux CPU containers (2 GB default RAM, 64 MB scratch), astra = lead/frontier tier, sol = cheaper worker tier, up to 20 concurrent subagents, lab pins Lean 4.36.0-rc2 + Mathlib.*

---

## Q1. Provers: open-weight models vs. agentic frontier-LLM proving; what can be called as a tool

### Takeaway
By late 2026 the strongest results on hard benchmarks come from **agentic loops around frontier LLMs with compiler feedback**, not from open-weight specialist provers. An open simple agent (AxProverBase, Claude Opus 4.5) scores 54.7% pass@1 on PutnamBench, while Goedel-Prover-V2 gets 13.0% at pass@184 and DeepSeek-Prover-V2 7.1% at pass@1024. Open-weight provers (Goedel-V2 8B/32B, BFS-Prover-V2 7B/32B, DeepSeek-Prover-V2 7B/671B, Kimina) are still useful as cheap, GPU-hosted "close this competition-style subgoal" tools. None of them runs usefully on the lab's CPU containers.

### Cited Findings
**Benchmark landscape (dates and pass@k budgets differ, so these numbers are not directly comparable)**
- Goedel-Prover-V2 (Princeton et al., Aug 2025; ICLR 2026): 32B scores 88.1% on miniF2F pass@32 in standard mode and 90.4% with self-correction. 8B scores 84.6%, versus DeepSeek-Prover-V2-671B at 82.4% and Kimina-Prover-8B at 78.3%. — [arXiv 2508.03613](https://arxiv.org/abs/2508.03613); [ICLR 2026 poster](https://iclr.cc/virtual/2026/poster/10007912)
- Goedel-Prover-V2 on PutnamBench: 32B solves 43 at pass@32 and 57 with self-correction at pass@32, beating DeepSeek-Prover-V2-671B at pass@1024. Its headline is 86 at pass@184. — [arXiv 2508.03613](https://arxiv.org/abs/2508.03613); [GitHub](https://github.com/Goedel-LM/Goedel-Prover-V2)
  - Discrepancy: the README gives 84.6% for the 8B miniF2F score and the HF model card gives 83.0%. The 32B score appears as 88.0% in one place and 88.1% in another. — [GitHub](https://github.com/Goedel-LM/Goedel-Prover-V2); [HF card](https://huggingface.co/Goedel-LM/Goedel-Prover-V2-8B)
- DeepSeek-Prover-V2 (Apr 2025): its cold-start pipeline has DeepSeek-V3 write a natural-language sketch plus a Lean statement with `sorry` for each subgoal. A 7B prover then solves the subgoals recursively, and data is kept only when every subgoal closes. 671B scores 82.4% on miniF2F-test at pass@32 and 88.9% at pass@8192. — [arXiv 2504.21801](https://arxiv.org/abs/2504.21801)
- BFS-Prover-V2 (ByteDance Seed): open weights on HF at 7B and 32B. It is a **step-level** tactic prover with best-first search plus a planner. 32B scores 95.08% on miniF2F and 41.4% on ProofNet. The tactic model alone scores 86.1% on miniF2F, and 7B scores 82.4%. — [HF BFS-Prover-V2-32B](https://huggingface.co/ByteDance-Seed/BFS-Prover-V2-32B); [GitHub](https://github.com/ByteDance-Seed/BFS-Prover-V2)
- Seed-Prover (ByteDance, Jul 2025): a lemma-style whole-proof model reporting 99.6% on miniF2F-test (medium setting). I found no evidence that its weights are open. — [arXiv 2507.23726](https://arxiv.org/abs/2507.23726)
- Seed-Prover 1.5: 87.9% on PutnamBench, 80% on FATE-H, 33% on FATE-X (as cited by Axiomatic AI). An early-2026 snapshot cites it at 581/672 PutnamBench, with Hilbert at 462 and DeepSeek-Prover-V2 at 47. — [AxProverBase arXiv 2602.24273](https://arxiv.org/html/2602.24273v2)
- Kimina-Prover (Moonshot/Numina): a secondary course page lists 72B at 84.0% pass@32, 86.4% with error correction, and 87.7% at pass@1024, plus 92.2% with a test-time-RL search framework. **This is not a primary source.** — [UVA course page](https://www.cs.virginia.edu/~rmw7my/Courses/AgenticAISpring2026/Major%20Breakthroughs%20in%20Lean%204-Based%20Auto-Formalized%20Mathematics.html)
- Comparison table from AxProverBase, on PutnamBench / FATE-M / FATE-H / FATE-X:

  | System | PutnamBench | FATE-M | FATE-H | FATE-X |
  |---|---|---|---|---|
  | DeepSeek-Prover-V2 | 7.1% (pass@1024) | 62.7% (pass@64) | 3.0% | 0.0% |
  | Goedel-Prover-V2 | 13.0% (pass@184) | 48.7% | 2.0% | 0.0% |
  | Kimina-Prover | 1.5% (pass@192) | 36.0% | 2.0% | 0.0% |
  | Hilbert | 70.0% (pass@1840) | — | — | — |
  | AxProverBase (Opus 4.5) | 54.7% (pass@1) | 98.0% | 66.0% | 24.0% |

  It also reports 59% on LeanCat versus 14% for Gemini 3 Pro alone. — [arXiv 2602.24273](https://arxiv.org/html/2602.24273v2)
- Pythagoras-Prover (2026) claims 93 PutnamBench problems at pass@2048 as the best open-source result, above Goedel-V2's 86. This is a single-paper claim. — [arXiv 2606.12594](https://arxiv.org/html/2606.12594v1)
- Frontier/agentic systems at the top of PutnamBench in late 2026:
  - Humanfia reports 670/672 using GPT-5.5 and #1 on the official leaderboard. — [X article](https://x.com/LigengZhu/article/2086357664183849243)
  - EUREKA reports 99.7% using DeepSeek-V4.1-Flash, described as open weights. — [arXiv 2611.41292](https://arxiv.org/pdf/2611.41292)
  - Aleph Prover (closed) led the early-2026 table at 668. — [arXiv 2602.24273](https://arxiv.org/html/2602.24273v2)

**Paradigms**
- **Whole-proof generation:** DeepSeek-V2, Goedel-V2, Kimina and Seed-Prover generate an entire proof that is then compiled.
  - Goedel-V2 adds "self-correction": it revises the proof using Lean compiler errors. — [arXiv 2508.03613](https://arxiv.org/abs/2508.03613)
  - DeepSeek-V2 adds `have`/`sorry` subgoal decomposition. — [arXiv 2504.21801](https://arxiv.org/abs/2504.21801)
- **Step-wise tactic search:** BFS-Prover-V2 runs best-first search over goal states, which needs a tactic-level interface such as Pantograph or the REPL proofState. — [HF](https://huggingface.co/ByteDance-Seed/BFS-Prover-V2-32B)
  - LeanDojo-v2 ships HFProver, RetrievalProver and ExternalProver on top of Pantograph, with DFS and MCTS. — [arXiv 2611.09048](https://arxiv.org/abs/2611.09048); [GitHub](https://github.com/lean-dojo/LeanDojo-v2)
- **Agentic (tool-calling) proving:** AxProverBase has three parts. — [arXiv 2602.24273](https://arxiv.org/html/2602.24273v2)
  - A ReAct proposer.
  - A `lake build` check that returns errors, plus goal states for each `sorry` via LeanInteract.
  - A reviewer that confirms the statement is unchanged and no loopholes were used, backed by deterministic checks.

  Its tools are a custom LeanSearch deployment over Mathlib and Tavily web search. It is open source.
- **Design lessons from AxProverBase:** — [arXiv 2602.24273](https://arxiv.org/html/2602.24273v2)
  - Iterating on compiler feedback is the largest gain: one pass@1 agent beats many one-shot samples.
  - Memory prevents repeated mistakes. A self-managed "lab notebook" context gave about 7% more theorems at about 20% lower cost than a raw attempt history.
  - Library and web search help only modestly.
  - Stronger models gain more from scaffolding.
  - Gemini 3 often hallucinated outdated imports, and Claude solved about 3x more.
  - Cost averaged about $12.6 per sample, with wall time about 10x lower than Hilbert.
- Other harness designs exist but I did not read them: MerLean-Prover (a recursive looping harness), Numina-Lean-Agent (Claude Code + an extended Lean MCP) and UlamAI (an open prover/formalizer with a LeanDojo-v2 runner). — [MerLean arXiv 2605.26959](https://arxiv.org/pdf/2605.26959); [UlamAI GitHub](https://github.com/ulamai/ulamai); [LeanDojo-v2 survey context](https://arxiv.org/abs/2611.09048)

### Inferences
- **Recommended paradigm for this lab:** an astra-led agentic loop. It sketches a `have`-decomposition with `sorry` (the DeepSeek-V2 pattern), and sol workers close the subgoals through a central Lean-check service, with compiler feedback, a per-subgoal "notebook" memory, and a reviewer check that the statement is unchanged.
  - This matches the AxProverBase evidence, needs no GPU, and keeps working when Lean/Mathlib versions change. Specialist provers are trained on fixed toolchains, and their syntax drifts with newer Mathlib.
- **Open-weight provers as optional tools:** Goedel-V2-8B or BFS-Prover-V2-7B can be added as a "cheap subgoal closer" only if a GPU endpoint (vLLM) is available. 7–8B models need a GPU for useful throughput because pass@32 sampling of long CoT proofs on CPU is impractical.
  - Their strength is competition-style algebra and number theory (miniF2F, Putnam). FATE-H/X, which is closer to research algebra, is near 0% for them. That suggests low value on graph inverse problems that need custom definitions.
- The PutnamBench leaderboard (trishullab.github.io/PutnamBench) is the authoritative live source. The figures above come from papers.

### Gaps
- I did not verify the following:
  - Kimina-Prover's primary numbers and open-weight status (only a secondary source).
  - Leanabell-Prover-V2 results.
  - InternLM2.5-StepProver results.
  - Which parts of Seed-Prover 1.5, if any, are open.
  - Whether DeepSeek released a Prover-V3 in 2026 (no evidence found).
- There is no data on how these provers behave with Lean 4.36 / current Mathlib. All of them were trained on older toolchains: Kimina server defaults to v4.26, and DeepSeek/Goedel were trained around v4.9–v4.15. My figures for their training toolchains come from background knowledge and are unverified.

---

## Q2. Autoformalization of statements: producing faithful Lean statements

### Takeaway
Compiling does not mean faithful. The 2025–26 literature converges on **generate multiple candidates → compile → check semantic consistency (LLM judge and/or back-translation) → localized repair**. Even human experts mis-formalize up to 38.5% of items on a hard consistency benchmark, so a human or lead-model review gate on final statements stays essential.

### Cited Findings
- **ReForm (Oct 2025; ICLR 2026):**
  - Recasts autoformalization as an iterative loop of draft → semantic self-validation → revise, trained with PBSO, an RL method that rewards both the formalization and the critique.
  - ReForm-8B averages 70.3% semantic consistency under the CriticLean judge, a +22.6pp average gain over the strongest baseline across miniF2F, ProofNet, Putnam and AIME-2025 formalization. Open weights are at `GuoxinChen/ReForm-8B`.
  - It introduces ConsistencyCheck, 859 expert-annotated items, on which human experts err in up to 38.5% of cases.
  - Sources: [arXiv 2510.24592](https://arxiv.org/abs/2510.24592); [HF ReForm-8B](https://huggingface.co/GuoxinChen/ReForm-8B); [GitHub](https://github.com/Chen-GX/ReForm)
- **Cycle-consistency / back-translation:** a Lean statement is scored by back-translating it to natural language and comparing embeddings with the original. Using this as an RL reward improves round-trip fidelity.
  - Failure modes: the back-translator sometimes echoes the original verbatim and earns a perfect reward, and the reward gets noisier at higher difficulty. — [arXiv 2603.24372](https://arxiv.org/abs/2603.24372)
- **Roundtrip verification and repair:** no decision procedure exists for NL↔NL entailment, so faithfulness is *estimated* by a learned metric. The contribution is to localize the error to one translation step and repair only that step. — [arXiv 2604.25031](https://arxiv.org/abs/2604.25031)
- **MathForm (2026):**
  - Uses knowledge retrieval plus verification-guided refinement.
  - Applies a binary LLM semantic-consistency judge three ways: to filter data, as a reward term, and for evaluation.
  - Source: [arXiv 2608.14221](https://arxiv.org/abs/2608.14221)
- **Robustness of proof autoformalization:** under small local edits to an informal proof, existing methods show limited faithfulness. One model family's Faithful Rate was 6.3% for number and symbol edits. — [arXiv 2606.14867](https://arxiv.org/abs/2606.14867)
- **Critique:** Lean verification of an AI autoformalization does not guarantee that the natural-language result is correct, and back-translation needs further checks. — [arXiv 2610.08144](https://arxiv.org/abs/2610.08144)
- **Statement review in agentic provers:** AxProverBase uses an LLM reviewer plus deterministic checks so that the prover cannot alter the theorem statement or use loopholes. — [arXiv 2602.24273](https://arxiv.org/html/2602.24273v2)
- **Not read:** Sage ("Formalization with Semantic Correction") and Numina Fuse ("Interactive Autoformalization in Lean 4") are relevant 2026 systems. I saw only their titles. — [Sage arXiv 2609.35790](https://arxiv.org/pdf/2609.35790); [Numina Fuse arXiv 2610.33860](https://arxiv.org/pdf/2610.33860)

### Inferences
Suggested pipeline for the harness:
1. **Search before formalizing.** Query TheoremSearch (`formality=formal`), LeanSearch and LeanFinder so existing Mathlib definitions and names are reused rather than reinvented. This addresses the stale and hallucinated name failure that AxProverBase reports.
2. **Draft candidates.** sol workers produce k≈3–5 candidate statements.
3. **Compile-check** each one with `sorry` proofs on the central server.
4. **Back-translate** each compiled statement with a *different* model, which reduces the echo failure.
5. **Judge.** astra compares each candidate against the source and the other candidates. Disagreements between candidates point to the ambiguous parts.
6. **Sanity-check with Lean.** Try to prove the negation and trivial instances with `decide`/`simp`/`grind`. A statement that is trivially true or false is a red flag.
7. **Gate.** Final statements need lead-model or human sign-off.

- For definitions not in Mathlib (e.g. weighted graphs with boundary, random-walk first-passage distributions), build on Mathlib's `SimpleGraph`, `Matrix` and `ProbabilityTheory` where possible. Isolate new definitions in a blueprint-style dependency file with sanity lemmas proved about each definition, so that bad definitions surface early.
- This is the leanblueprint workflow pattern. **I did not fetch sources on leanblueprint itself.**

### Gaps
- **Not retrieved:** primary details of FormalAlign, the Kimina-Autoformalizer, and the Lean Workbook pipeline (the searches only showed them in reference lists).
- **Not researched:** symbolic equivalence checking of statements, and the leanblueprint/blueprint tooling itself (time limit).
- **Unknown:** no benchmark covers autoformalization quality for research-level discrete inverse-problem statements.

---

## Q3. Lean interaction tools: parallel checks, header caching, timeouts, memory, containers

### Takeaway
For many parallel checks in CPU containers, the practical architecture is one **central Lean-check service** on a big-RAM node holding a prebuilt Mathlib, with workers calling it over HTTP.
- Kimina Lean Server, with a pool of header-cached REPLs, is the self-hosted option.
- AXLE (Axiom) is the free hosted option.
- lean-lsp-mcp is best for the interactive astra/lead agent (goals, diagnostics, search).
- LeanInteract or PyPantograph fit Python-side tactic-level search.

Each 2 GB/64 MB-scratch job should *not* hold its own Mathlib.

### Cited Findings
**Kimina Lean Server (Project Numina; tech report Apr 2025; Docker image `projectnumina/kimina-lean-server:2.0.0`)**
- **Architecture:** a FastAPI service over a pool of persistent Lean REPL workers. Each REPL is single-threaded and uses at most one core, so the server runs one REPL per core and caches frequently used headers such as `import Mathlib` in memory to avoid paying startup cost per request. — [arXiv 2504.21230](https://arxiv.org/html/2504.21230)
- **Configuration (README):**
  - Default Lean is `v4.26.0`, and other versions can be built via `--build-arg LEAN_SERVER_LEAN_VERSION`.
  - `MAX_REPLS` defaults to CPU count − 1.
  - `MAX_REPL_USES` defaults to −1 (unlimited).
  - `MAX_REPL_MEM` defaults to **8G per REPL** and is enforced on Linux only.
  - `MAX_WAIT` is 60 s; `INIT_REPLS` pre-warms specific headers; `API_KEY` is optional.
  - Commands run with `gc: true` to discard environments.

  — [GitHub](https://github.com/project-numina/kimina-lean-server)
- **API:** `POST /verify` with `{"codes":[{"custom_id":..,"proof":..}], "infotree_type":"original"}`.
  - The client is `pip install kimina-client` (`KiminaClient`, `AsyncKiminaClient`). Use the async client at high concurrency, because the sync client hits "too many open files".
  - The README has no numeric throughput (charts only), and its tests expect an average under 10 s per proof.
  - Windows is not mentioned.

  — [GitHub](https://github.com/project-numina/kimina-lean-server)

**AXLE, Axiom Lean Engine (preprint 24 Jun 2026; ICML 2026 AI4Math workshop)**
- A cloud service with 14 Lean metaprogramming tools:
  - strict verification;
  - declaration metadata extraction;
  - semantic source manipulation;
  - deterministic proof repair and simplification;
  - lemma extraction.
- It offers a Python SDK (`axiom-axle` on PyPI), a CLI, a web UI, an **MCP server** and an HTTP API. It is free, needs no local Lean, and supports multiple Lean/Mathlib versions concurrently.
- It reports over 500M requests served, with per-request isolation. No latency figures are given.

— [arXiv 2606.26442](https://arxiv.org/abs/2606.26442)

**lean-lsp-mcp (v0.33.0, released 2026-11-03, beta, MIT)**
- **Interaction tools:** diagnostics, goal states, term info and hover, plus `lean_run_code`, `lean_build`, `lean_local_search` (ripgrep), `lean_verify` and `lean_multi_attempt`.
- **Search tools:** LeanSearch, Loogle, Lean Finder and the Lean Hammer premise server.
- **Requirements:** `uv`, elan/lake, and a project that has *already been built* with `lake build`, because clients time out during `lake serve`.
- **REPL mode** (`--repl`; add the `repl` package and run `lake build repl`; tag must match the toolchain, e.g. v4.35.0):
  - `LEAN_REPL_TIMEOUT` defaults to 60 s.
  - `LEAN_REPL_MEM_MB` defaults to **16384 MiB**. It is enforced on Linux via an address-space limit, sampled on macOS, and **not enforced on Windows**.
  - `LEAN_MCP_SCRATCH_SLOTS` defaults to 1.
- **Remote Loogle limit:** 3 requests per 30 s. Rate limits are skipped when `LOOGLE_URL` or `LEAN_HAMMER_URL` points at a self-hosted backend.
- **Local Loogle:** needs about 13 GiB peak RSS for the first index and about 7 GiB warm, and is Unix-only.
- **Docker image:** mounts the project read-only at `/workspace` with a writable Lake cache volume, and disables `lean_run_code` by default. With `--network none`, the search tools break.
- **HTTP auth:** bearer `LEAN_LSP_MCP_TOKEN`.

— [PyPI](https://pypi.org/project/lean-lsp-mcp/)

**LeanInteract (Python; v0.9.x, 2026)**
- Supports Lean **v4.8.0-rc1 through v4.36.0-rc1**. It runs on Windows, macOS and Linux, with a Windows long-path fix.
- **Features:**
  - pickling and unpickling of environments and proof states;
  - incremental elaboration, plus `Elab.async`, new in v0.9.0;
  - declaration and infotree extraction.
- `AutoLeanServer` recovers from crashes and timeouts and monitors memory.
- **Recommended usage:** one `LeanREPLConfig` created before forking, then one server per process. Reduce parallelism if OOM occurs.

— [GitHub](https://github.com/augustepoiroux/leaninteract)

**Pantograph / PyPantograph and LeanDojo-v2**
- Pantograph is a machine-to-machine interface that exposes proof states for tactic-level tree search. It ships as PyPantograph, a `pantograph-repl` executable, and a C FFI library. — [Springer (TACAS 2025)](https://link.springer.com/chapter/10.1007/978-3-031-90643-5_6)
- LeanDojo-v2 (paper Nov 2026) uses Pantograph as both its search engine and its REPL. — [arXiv 2611.09048](https://arxiv.org/abs/2611.09048)
- A third-party PR pins `lean-dojo-v2==1.0.9` with `pantograph==0.3.15` and says the async API is mandatory in Jupyter. **This source is unofficial.** — [CoursIA PR](https://github.com/jsboige/CoursIA/pull/19057)

**Mathlib cost facts**
- Mathlib `.olean` files took about 3.1 GB on disk in 2023. Memory-mapping cut import allocations from 4.6 GB to 243 MB (zero-copy deserialization). — [Lean WITS 2023 talk](https://lean-lang.org/talks/WITS2023.pdf)
- **User reports from Lean Zulip**, where the attribution to specific threads is approximate:
  - "8 GB RAM not enough to reliably `import Mathlib` downstream"; others recommend 16–32 GB.
  - A file importing only `Mathlib.Data.Set.Basic` used 861 MiB.
  - After `lake exe cache get`, `lake env lean Mathlib.lean` took about 7.2 s on a 12 GB machine.

  — [Zulip: Memory consumption of mathlib](https://leanprover-community.github.io/archive/stream/113489-new-members/topic/Memory.20consumption.20of.20mathlib.html); [Zulip: import Mathlib slows down loading](https://leanprover-community.github.io/archive/stream/287929-mathlib4/topic/import.20Mathlib.20slows.20down.20loading.html)
- **REPL import reuse:** each REPL command returns an environment id, so Mathlib is imported once and later commands reuse that env. This cut waits from minutes to seconds (once Mathlib was prebuilt). — [Zulip: Confusion about Lean REPL](https://leanprover-community.github.io/archive/stream/113489-new-members/topic/Confusion.20about.20Lean.20REPL.html)
- **Snapshotting paper (2026):** reports Mathlib import at about 60 s per theorem when it is not reused. Its approach loads Mathlib once and dispatches branches in parallel from live proof-state snapshots. — [arXiv 2605.25556](https://arxiv.org/pdf/2605.25556)

### Inferences
- **Container sizing:**
  - A 2 GB job cannot host a full `import Mathlib` REPL. Both Kimina and lean-lsp-mcp default caps (8G and 16G) and Zulip experience point to about 4–8+ GB resident per Mathlib REPL in practice. mmap helps allocations, but the mapped pages still count against the container's memory.
  - The 64 MB scratch cannot hold the oleans, which are several GB and larger now than in 2023.
- **Recommended deployment:**
  1. A **central Lean-check server** (Kimina Lean Server or a thin FastAPI wrapper over LeanInteract) on one large-RAM Linux node or a few. Build Mathlib once on Lean 4.36.0-rc2 into a read-only image layer. Pre-warm REPLs with `INIT_REPLS` for the standard header (`import Mathlib` + the Tau Ceti library header). Workers send `{code}` over HTTP and get back diagnostics and goals.
  2. Budget about one core and about 6–8 GB RAM per concurrent REPL. Twenty subagents rarely compile at the same moment, so roughly 8–12 REPLs may serve 20 agents (to be tuned by measurement).
  3. Recycle REPLs after N uses (`MAX_REPL_USES`) to cap memory growth.
  4. Enforce per-request timeouts, and reject `import` lines that do not match a warmed header (otherwise a request pays a cold start).
  5. Use AXLE as overflow or fallback, but **note that it is an external service**. Code sent to it leaves the lab, and its toolchain may not match 4.36.0-rc2.
  6. Give the astra lead (and optionally sol workers) **lean-lsp-mcp in HTTP mode** (bearer token) on the same big node. That gives goal states and hover without per-agent Lean processes. Set `LEAN_MCP_SCRATCH_SLOTS` to a small value.
- **Version compatibility to check:**
  - LeanInteract's documented support ends at v4.36.0-rc1, so test it with rc2.
  - Kimina's default is v4.26, so it must be rebuilt with `LEAN_SERVER_LEAN_VERSION=v4.36.0-rc2`.
  - The `repl` tag must match the toolchain exactly.
- **Windows:** develop under WSL2. lean-lsp-mcp does not enforce memory caps on Windows, and local Loogle is Unix-only.

### Gaps
- **No measured numbers yet** for:
  - Kimina throughput (checks/s per core);
  - per-REPL resident memory on current Mathlib;
  - the current Mathlib olean or cache size on disk;
  - AXLE latency and rate limits.

  All of these should be measured on the lab's own node.
- **Not checked:** whether AXLE supports Lean 4.36.0-rc2 or custom libraries (e.g. Tau Ceti). Its version list was not on the abstract page.
- **Not fetched:** the leanprover-community/repl README itself (exact `pickleTo` and `unpickleEnvFrom` fields; tactic-mode `proofState` usage). From background knowledge only, the REPL supports `{"cmd":..,"env":n}`, tactic mode via `sorry` → `proofState`, and pickling. This needs confirmation against the README.

---

## Q4. Premise and lemma retrieval for Lean, and automation tactics

### Takeaway
Use **LeanSearch and LeanFinder** for natural-language → Mathlib names (both answered in under 1.5 s on my probes) and **Loogle** for type/pattern queries (0.7 s, but rate-limited to 3 requests per 30 s remotely). Use **TheoremSearch `formality=formal`** as a third, combined informal+formal index. Inside Lean, the cheapest closers to try are `exact?`, `apply?`, `aesop`, `grind` and `hammer` (LeanHammer, whose premise selection runs locally as of v4.36.0).

### Cited Findings
- **Loogle** (pattern and type search):
  - JSON API `GET https://loogle.lean-lang.org/json?q=Real.sqrt, Real.exp` returned `{count, header, heartbeats, hits[]}` with 19 hits, each having `name` and `module`, in 0.73 s. — [Own test](https://loogle.lean-lang.org/json?q=Real.sqrt,%20Real.exp)
  - Loogle is good when you know the types but not the name, and can be self-hosted. — [Loogle repo](https://github.com/nomeata/loogle); [Mathlib blog on search](https://leanprover-community.github.io/blog/posts/searching-for-theorems-in-mathlib)
  - Remote limit is 3 requests per 30 s, and local hosting needs 7–13 GiB. — [lean-lsp-mcp PyPI](https://pypi.org/project/lean-lsp-mcp/)
- **LeanSearch** (NL semantic search over Mathlib; paper 2024):
  - `POST https://leansearch.net/search` with `{"query":["a group of prime order is cyclic"],"num_results":3}` returned `isCyclic_of_prime_card` first in 0.40 s.
  - Each result carries `module_name`, `kind`, `name`, `signature`, `type`, `value` (the full proof source), `docstring`, `informal_name` and `informal_description`.
  - Sources: [Own test](https://leansearch.net/search); [arXiv 2403.13310](https://arxiv.org/abs/2403.13310)
- **Lean Finder** (ICLR 2026; SFU): its authors claim it beats prior engines by at least 19% on real mathematician queries.
  - The HF inference endpoint used by lean-lsp-mcp (`POST https://bxrituxuhpc70w8w.us-east-1.aws.endpoints.huggingface.cloud`, body `{"inputs":..., "top_k":3}`) returned `isCyclic_of_prime_card` first in 1.44 s.
  - Each result has `formal_name`, `informal_name`, `type` and `informal_description`.
  - This endpoint is undocumented publicly as far as I found, so it may change.
  - Sources: [arXiv 2510.15940](https://arxiv.org/abs/2510.15940); [leanfinder.github.io](https://leanfinder.github.io); [Own test](https://leanfinder.github.io)
- **LeanExplore** (Jun 2025):
  - Searches formally and informally across select packages.
  - Offered as a website, a Python package and an MCP server.
  - The database is downloadable for self-hosting.
  - An informal Zulip comment says its small bge-base encoder struggles with symbol-heavy queries.
  - My guessed REST path returned the HTML frontend. The API probably needs a key and the package; this is unverified.
  - Sources: [arXiv 2506.11085](https://arxiv.org/abs/2506.11085); [Zulip discussion](https://leanprover-community.github.io/archive/stream/113488-general/topic/Discussion.3A.20LeanExplore.html)
- **LeanHammer** (`hammer` tactic) combines aesop, Duper and grind/SMT backends with premise selection.
  - **Before v4.36.0 it needed an external premise server; it now runs premise selection locally.** Per-backend premise counts are configurable (`aesopPremises`, `duperPremises`, `grindPremises`, `smtPremises`).
  - It builds on the core `Lean.PremiseSelection` API.
  - Sources: [GitHub](https://github.com/JOSHCLUNE/LeanHammer); [Reservoir](https://reservoir.lean-lang.org/@JOSHCLUNE/Hammer); [premise-selection pkg](https://reservoir.lean-lang.org/@hanwenzhu/premise-selection)
- **LeanPremise** (the neural selector) lets LeanHammer solve 21% more goals than earlier selectors. — [arXiv 2506.07477](https://arxiv.org/abs/2506.07477)
- **HammerRank** (symbolic, preprint): proves 33.3% of held-out Mathlib theorems, versus 31.9% for LeanPremise and 23.4% for MePo. — [Zenodo](https://zenodo.org/records/22306209)
- **lean-auto** is the interface between Lean 4 and external automated theorem provers (ATPs), which LeanHammer's SMT/ATP paths use. — [arXiv 2505.14929](https://arxiv.org/abs/2505.14929)
- **AxProverBase** used a custom LeanSearch deployment and found library search gave only modest gains compared with compiler feedback and memory. — [arXiv 2602.24273](https://arxiv.org/html/2602.24273v2)

### Inferences
**Cost and calling summary for the harness:**

| Tool | How to call | Latency (own probe) | Notes |
|---|---|---|---|
| LeanSearch | `POST leansearch.net/search` | ~0.4 s | Free; no rate limit documented |
| Lean Finder | HF endpoint | ~1.4 s | Free; no rate limit documented |
| Loogle | `GET loogle.lean-lang.org/json` | ~0.7 s | 3 req/30 s, so cache results or self-host on the big node |
| `exact?`, `apply?`, `aesop`, `grind`, `hammer` | Inside the central Lean server | — | Cost is CPU seconds on that server |

- `hammer`'s local premise selection may need extra memory. Give the in-Lean automation calls tight `maxHeartbeats` and a timeout.
- Wrap all of these as tools in one sol-tier "search" sub-agent with a result cache, so that 20 agents don't hammer the public endpoints.
- **Pin LeanHammer to a version that matches 4.36.0-rc2.** The v4.36.0 change to local premise selection is relevant, and the rc2 compatibility must be confirmed.

### Gaps
- I found no primary sources on `grind`, Duper, `canonical`, or the `exact?` and `apply?` cost profiles; the searches returned nothing for them. From background knowledge only: `grind` is a core Lean tactic introduced in 2025.
- **Unknown:** rate limits for LeanSearch and LeanFinder, and LeanExplore's API spec.
- **Not checked:** ReProver/LeanDojo retrieval in current versions.

---

## Q5. Informal theorem retrieval: TheoremSearch API (live tests)

### Takeaway
TheoremSearch (theoremsearch.com; paper Feb 2026, ICLR 2026 workshop) is a working, unauthenticated FastAPI service covering about 9.2M theorem statements, mostly from arXiv plus ProofWiki and the Stacks Project. It **also indexes formal Lean declarations** (Mathlib snapshots and Lean Community projects) and exposes dependency graphs and an MCP endpoint.

On the lab's inverse-problem queries it surfaced the exactly right paper (Blåsten–Isozaki–Lassas–Lu) at rank 1 for the random-walk reconstruction query. Latency is 3.5–23 s cold and about 2 s on a repeated query. **The fallback `/graph/embedding` is GET-only:** POST returns 405.

### Cited Findings
**Documentation**
- Paper: "Semantic Search over 9 Million Mathematical Theorems" (arXiv 2602.05216, Feb 2026, revised Mar 2026).
  - Each theorem gets an LLM-written natural-language "slogan", and the slogans are embedded. This beats embedding the raw LaTeX.
  - On 111 queries written by professional mathematicians it reaches 45.0% Hit@20 at theorem level, versus 19.8% for ChatGPT 5.2 with search and 27.0% for Gemini 3 Pro. At paper level it reaches 56.8% Hit@20, versus 37.8% for Google.
  - The site provides the search tool, the dataset, the REST API and an MCP server.
  - Source: [arXiv 2602.05216](https://arxiv.org/abs/2602.05216)
- Live docs: Swagger UI at `https://api.theoremsearch.com/docs` and the schema at `/openapi.json` (FastAPI, version string 0.1.0). The root returns `{"message":"TheoremSearch API","version":"1.0.0"}`. — [Own test](https://api.theoremsearch.com/openapi.json)

**Endpoints (from openapi.json, retrieved 2026-12-01)**
- `GET /ping` returns `{"status":"ok"}` in 0.37 s.
- `GET /warm` pre-warms the connection pools and embedding provider. Repeated calls are debounced. It is useful to call it at harness start.
- `POST /search` (query param `mcp=false`) takes a `SearchRequest`:

  | Field | Default |
  |---|---|
  | `query` | (required) |
  | `n_results` | 10 |
  | `sources` | [] |
  | `authors` | [] |
  | `types` | [] |
  | `tags` | [] |
  | `paper_filter` | null |
  | `year_range` | null |
  | `citation_range` | null |
  | `citation_weight` | 0.0 |
  | `include_unknown_citations` | true |
  | `prompt` | null |
  | `db_top_k` | null |

  It returns `{"theorems":[TheoremResult]}`.
  - `TheoremResult` has `slogan_id`, `theorem_id`, `name` (e.g. "Theorem 1.5"), `body` (the LaTeX statement), `slogan` (the LLM NL summary), `theorem_type` (theorem/lemma/corollary/proposition), `label`, `link`, `paper`, `similarity`, `score` and `has_metadata`.
  - `paper` has `paper_id` (e.g. "2107.00494v2"), `source` ("arXiv" or "proofwiki"), `title`, `authors`, `link`, `summary`, `journal_ref`, `primary_category`, `categories`, `citations`, `year` and `journal_published`.
- `GET /graph/embedding` takes query params: `query`, `n_results` (10), `formality` (`informal`, `formal` or `both`), `sources`, `types`, `authors`, `min_citations`, `citation_max`, `include_unknown_citations`, `citation_weight`, `in_journal`, `categories`, `year_min`, `year_max`, `paper_filter`, and `mode` (`full` or `minimal`).
  - It returns `{"results":[{statement_id, paper_id, name, kind, formality, body, docstring, slogan, source, title, authors, url, external_id, categories, year, journal_ref, citation_count, similarity, score}]}`.
  - With `mode=minimal` it returns only `statement_id`, `paper_id`, `similarity` and `score`.
  - **POST to this path returns 405 Method Not Allowed.**
- **Dependency graph:** `GET /graph/statement/{id}` takes `direction` (`src`, `dep` or `both`), `formality`, `n_representations`, `representation_sources` and `mode`. It returns a subgraph `{root, nodes, edges, representations}`, where edges carry `edge_type`, `cite_key`, `location` and `methods`.
- **Papers:**
  - `GET /graph/paper/{paper_id}` and `GET /graph/paper?external_id=` return a paper with its statements and edges. `PaperItem` includes `lean_toolchain`, `mathlib_rev`, `repo_url` and `git_commit` for Lean sources.
  - `GET /paper-search?q=&limit=` is title/ID autocomplete.
  - `GET /papers` and `POST /papers` list or batch-fetch papers; `GET /paper/{id}` fetches one.
- **Statements:** `GET /statement/{id}` returns a single statement with its `proof`; `POST /statements` batch-fetches them.
- **MCP:** `GET` and `POST /mcp` serve an MCP endpoint.
- Source: [Own test of openapi.json](https://api.theoremsearch.com/openapi.json)

**Live query results** (`POST /search`, `n_results=5`):

| # | Query | Latency | Top hits (score) | My relevance judgment |
|---|---|---|---|---|
| 1 | "reconstruction of vertex weights from random walk return probabilities on graphs" | 10.98 s | **Blåsten, Isozaki, Lassas, Lu, "Inverse problems for discrete heat equations and random walks for a class of graphs", arXiv 2107.00494, Thm 1.5 (0.706)**: first-passage probabilities on boundary B under a Two-Points Condition determine the graph and the weights up to a constant. Next: Allen et al. 1605.06530 (0.657), "Forest formulas of discrete Green's functions" 2109.01324 (0.643) | Rank 1 is exactly on target |
| 2 | "Gelfand inverse problem on graphs uniqueness" | 4.94 s (2.02 s on repeat) | "An inverse problem for fractional random walks on finite graphs" 2408.05072 Thm 6.1 (0.646). Then cavity reconstruction 1904.00999, Gilbert–Steiner 1901.10924, matrix-valued inverse problems on graphs 1806.07046 | Top hit relevant; ranks 2–3 off-topic. I believe a Blåsten–Isozaki–Lassas–Lu "Gelfand's inverse problem for the graph Laplacian" paper exists but did not see it in the top 5 (unverified) |
| 3 | "first passage times Markov chain determine transition matrix" | 3.53 s | Mean first passage times via least squares 1808.03950 (0.731), InfoMap absorbing walks 2112.10953, Markov binomial risk 2507.16448, first return times on grids 2505.00641 | Topically related, but no "MFPT matrix determines P" theorem in the top 5 |
| 4 | "Calderon problem resistor network recovery of conductances" | 23.05 s | "Inverse problems related to electrical networks and the geometry of non-negative Grassmannians" 2502.16710 (Thms 5.3, 3.2, Prop 4.18; 0.725), discrete Liouville identity 1601.07603 | Good |
| 5 | Control query: "every finite group of prime order is cyclic" | 18.16 s | ProofWiki "Prime Group is Cyclic" and related ProofWiki and arXiv items (0.73–0.75) | Correct |

Source: [Own test](https://api.theoremsearch.com/search)

- Scores sat in a narrow band (0.59–0.75), and `citations` was often 0. **Do not threshold on absolute score.**
- **Formal coverage** (`GET /graph/embedding?formality=formal`):
  - "a group of prime order is cyclic" returned Mathlib `isCyclic_of_prime_card` (0.852) with its full Lean signature, `external_id` "Mathlib_v427", source "Lean Repo", in 4.6 s.
  - "stationary distribution of irreducible finite Markov chain is unique" returned only weak matches (≤0.544, e.g. `ProbabilityTheory.Kernel.instIsIrreducibleIdOfSubsingleton`) in 8.5 s, which suggests Mathlib lacks a direct finite Markov chain stationary-uniqueness lemma under that phrasing.
  - `/paper-search` lists Lean sources "Mathlib_v427", "Mathlib_v428" and "Mathlib_v429", and Lean Community projects (con-nf, flt-regular, sphere-eversion).
  - Searching for "Tau" found no Tau Ceti library entry.
  - Source: [Own test](https://api.theoremsearch.com/graph/embedding)

### Inferences
- **Role:** TheoremSearch is the best of the tools I tested for **literature grounding** (finding the published theorem a conjecture resembles, plus its exact LaTeX statement and arXiv ID). It is also a useful *combined* informal+formal index.
  - It does not replace LeanSearch or LeanFinder for Mathlib names. Its Mathlib snapshots ("v427–v429", presumably Mathlib built for Lean v4.27–v4.29) lag the lab's 4.36.0-rc2, so declaration names may have been renamed or deprecated. Always re-check them with Loogle or `#check` on the lab's toolchain.
- **Harness integration:**
  - Call `/warm` at startup.
  - Use `POST /search` first. If it fails, fall back to **`GET /graph/embedding`** with URL-encoded params; the task description implies POST, which fails with 405.
  - Use client timeouts of at least 30 s (23 s was observed).
  - Use `mode=minimal` and then `POST /statements` to batch-fetch bodies when bandwidth matters.
  - Use `/graph/statement/{id}?direction=src` to pull a theorem's dependency lemmas when planning a blueprint.
  - Cache results per query across subagents: repeats were about 2x faster, which suggests server-side caching.
- **TheoremSearch → `/statement/{id}`** returns `proof` text. That could give sol workers informal proof sketches to formalize, but this is untested.

### Gaps
- **Untested:**
  - rate limits and quotas (none documented, none hit in about 12 calls);
  - the `/mcp` endpoint;
  - the `prompt` and `tags` request fields;
  - the `sources` filter values (I saw "arXiv", "proofwiki" and "Lean Repo"; the paper mentions the Stacks Project);
  - whether the hosted dataset matches the paper's 9.2M count.
- Latency varied 3.5–23 s with n=1 per query, so the distribution is unknown.
- The absence of the Gelfand graph-Laplacian paper from the query 2 results may reflect ranking or coverage. I did not test a title query for it.
