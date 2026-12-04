# Frontier "AI mathematician" systems: architectures, loops, verification, budgets, failure modes (as of 1 Dec 2026)

Scope note: research run on 2026-12-01. About 37 tool calls. Primary sources (arXiv technical reports, company blogs/repos, Lean Zulip archive) were used where reachable. The Nature AlphaProof article sits behind a login redirect, so AlphaProof details come from the abstract, the Nature table page, the Google Research page and the DeepMind blog. Claims that come only from press or secondary sources are marked **[press]**. Dates are flagged throughout. Older systems are marked **(superseded)** where a newer one from the same lab exists.

---

## Q1. What are the agent roles and control loop in each system, and how is work decomposed?

### Takeaway
Almost every 2025–2026 system uses the same skeleton: (a) a strong informal reasoner writes a natural-language (NL) proof; (b) the proof is restructured into a chain or DAG of short lemmas; (c) each lemma is formalized as a Lean statement with `sorry` and attacked in parallel by a cheaper or specialized prover using compiler feedback; (d) failed lemmas are recursively decomposed, and disproved lemmas send the sketch back for revision; (e) proved lemmas are cached and reused across restarts. Systems that stay purely informal (Aletheia, Gemini Deep Think) replace step (c) with a separate NL verifier agent in a generate–verify–revise loop. The newest DeepMind system (AlphaProof Nexus, 2026) is a general LLM editing Lean, with a specialist prover as a callable tool.

### Cited Findings

**Google DeepMind: Aletheia (paper arXiv 2602.10177, v1 Feb 2026, v3 6 Mar 2026)**
- Built on Gemini Deep Think. Three subagents (Generator, NL Verifier, Reviser) "interact continuously" until the Verifier approves a solution or a preset attempt limit (a hyperparameter) is reached. Each subagent orchestrates calls to a Gemini base model — [arXiv 2602.10177](https://arxiv.org/html/2602.10177)
- Fully natural language. No Lean is used, which the authors contrast explicitly with AlphaProof and AlphaGeometry — [arXiv 2602.10177](https://arxiv.org/html/2602.10177)
- Key design finding: "separating verification from the model's intermediate thinking tokens" was effective at catching flaws the generator overlooked — [arXiv 2602.10177](https://arxiv.org/html/2602.10177)
- Tools: Google Search plus web browsing (cuts fabricated citations), and Python ("only marginal improvements" on computational hallucinations) — [arXiv 2602.10177](https://arxiv.org/html/2602.10177)
- Also used in a human–AI collaboration mode. Aletheia supplied a "high-level roadmap" and humans wrote the proofs (Lee–Seo, independence polynomials). In the other direction, Feng's "Eigenweights for Arithmetic Hirzebruch Proportionality" (arXiv 2601.23245) is described as fully AI-generated mathematical content — [arXiv 2602.10177](https://arxiv.org/html/2602.10177)

**Google DeepMind: Gemini Deep Think at IMO 2025 (21 Jul 2025)**
- End-to-end NL. It produced proofs from the official problem statements inside the 4.5 h window and scored 35/42 (5/6 problems), officially graded by IMO coordinators. It uses "parallel thinking", meaning it explores several solution paths at once before committing — [DeepMind blog](https://deepmind.google/en/blog/advanced-version-of-gemini-with-deep-think-officially-achieves-gold-medal-standard-at-the-international-mathematical-olympiad/)

**Google DeepMind: AlphaProof (IMO 2024; Nature paper published 12 Nov 2025) (superseded by AlphaProof Nexus for research use)**
- AlphaZero-style RL agent working inside Lean. A Gemini model fine-tuned as a *formalizer* auto-formalized about 1M NL statements into about 80M Lean statements, which became the RL curriculum — [DeepMind 2024 blog](https://deepmind.google/en/blog/ai-solves-imo-problems-at-silver-medal-level/); [Google Research page](https://research.google/pubs/olympiad-level-formal-mathematical-reasoning-with-reinforcement-learning/); 80M figure also in [StartupHub, press](https://www.startuphub.ai/news/alphaproof-system-proves-its-worth-at-the-math-olympiad)
- **Test-Time RL (TTRL):** for the hardest problems the system generates "millions of related problem variants" at inference time and runs RL on them until the target falls — [Google Research page](https://research.google/pubs/olympiad-level-formal-mathematical-reasoning-with-reinforcement-learning/)
- IMO 2024: 3 of the 5 non-geometry problems, including the hardest one. With AlphaGeometry 2 the total was 28/42 (silver) — [Google Research page](https://research.google/pubs/olympiad-level-formal-mathematical-reasoning-with-reinforcement-learning/). The 2024 DeepMind blog says the two combinatorics problems were unsolved — [DeepMind blog](https://deepmind.google/en/blog/ai-solves-imo-problems-at-silver-medal-level/)

**Google DeepMind: AlphaProof Nexus (results shared ~May 2026; *Science* paper, doi 10.1126/science.aej2213, covered Oct 2026)**
- "Built around Gemini 3.1 Pro", which drafts and revises proofs **directly in Lean**. Lean checks each draft after every edit and its error messages steer the next attempt. For harder subproblems it can call AlphaProof as a tool — [The Decoder, press](https://the-decoder.com/google-deepminds-alphaproof-nexus-solved-dozens-of-open-math-problems-and-actually-got-peer-reviewed/)
- Per DeepMind, the system solved the 9 Erdős problems even *without* AlphaProof. A secondary report says the "simplest Agent A" solved all 9 — [The Decoder, press](https://the-decoder.com/google-deepminds-alphaproof-nexus-solved-dozens-of-open-math-problems-and-actually-got-peer-reviewed/); [search summary of FourWeekMBA/OfficeChai, press](https://officechai.com/ai/google-deepminds-alphaproof-nexus-agent-has-solved-9-open-erdos-problems-at-a-cost-of-a-few-hundred-dollars-each/)
- Results: 9 of 353 open Erdős problems. These were limited to problems that already had Lean formalizations. It also proved 44 OEIS conjectures, settled a 15-year-old Hilbert-function question in algebraic geometry, and improved a min-max optimization bound. Lean proofs are in `google-deepmind/alphaproof-nexus-results` — [The Decoder](https://the-decoder.com/google-deepminds-alphaproof-nexus-solved-dozens-of-open-math-problems-and-actually-got-peer-reviewed/); [xenospectrum, press](https://xenospectrum.com/en/alphaproof-nexus-math-proof-science/)

**Google DeepMind: AlphaGeometry 2 (arXiv 2502.03544, Feb 2025; JMLR vol. 26)**
- A language model plus the DDAR symbolic deduction engine. If DDAR fails, the LM and tree search propose auxiliary constructions and DDAR runs again. SKEST (Shared Knowledge Ensemble of Search Trees) runs several search trees that share discovered facts. It solves 84% of IMO geometry problems from 2000–2024 (up from 54%) — [arXiv 2502.03544](https://arxiv.org/abs/2502.03544); [search summary](https://arxiv.org/pdf/2502.03544)

**Google DeepMind: AlphaEvolve for constructions (Georgiev, Gómez-Serrano, Tao, Wagner, arXiv 2511.02864, Nov 2025, v3 22 Dec 2025)**
- Evolutionary search over *programs that generate constructions*, not over the constructions themselves. An LLM mutates Python, and a user-written scoring function evaluates the output. Applied to 67 problems in analysis, combinatorics, geometry and number theory. In some cases it generalized finite-instance results into formulas valid for all n — [arXiv 2511.02864](https://arxiv.org/abs/2511.02864)
- Pipeline: AlphaEvolve finds the construction, Deep Think writes the proof, and AlphaProof formally verifies — [arXiv 2511.02864](https://arxiv.org/abs/2511.02864)
- 23 of 67 problems saw small improvements over best-known results **[press]** — [Quanta 2026](https://www.quantamagazine.org/the-ai-revolution-in-math-has-arrived-20260410/) (as summarized by search)

**Harmonic: Aristotle (arXiv 2510.01346, v1 1 Oct 2025, v2 10 Oct 2025)**
- Three subsystems:
  - (1) **Lean proof search.** A highly parallel Monte Carlo *Graph* Search that replaces each `sorry` in a sketch. One >200B transformer acts as both policy and value. Actions are Lean tactic fragments that may carry informal comments. Goals without metavariables are split into separate states, which forms an AND/OR hypertree, and equivalent states are merged into a hypergraph. A PUCT variant expands the highest-UCB actions and then targets the lowest-LCB state, so the proof's bottleneck gets attacked first. Every goal also gets a **negation branch** for disproof and pruning. The policy writes a hidden chain of thought with a dynamic budget.
  - (2) **Lemma-based informal pipeline.** It writes an NL proof, restructures it into "short, chained lemmas", formalizes the lemma statements, sends them to the Lean REPL, and corrects from error messages, using several self-reflection subqueries per step. If the theorem stays unproven, the lemma list is annotated proved/unproved and the model revises it, keeping proved lemmas and adding new ones.
  - (3) **Yuclid**, a C++ DD/AR geometry engine "up to 500x" faster than AlphaGeometry-1, which runs outside Lean.
  — [arXiv 2510.01346](https://arxiv.org/html/2510.01346v1)
- **Test-time training:** attempt the main problem and its lemmas, and if unsolved, retrain on the search traces. This helped with new or thinly documented Lean abstractions — [arXiv 2510.01346](https://arxiv.org/html/2510.01346v1)
- For answer-finding problems (e.g., the constant c=4 in IMO 2025 P3), an LM with programming tools first generates candidate answers — [arXiv 2510.01346](https://arxiv.org/html/2510.01346v1)
- Later use: Aristotle autonomously found formal solutions to 8 problems in a Kourovka Notebook study (arXiv 2607.17477, Jul 2026) — [search summary](https://arxiv.org/pdf/2607.17477)

**ByteDance Seed: Seed-Prover 1.0 (arXiv 2507.23726, Jul 2025) (superseded by 1.5)**
- A per-problem **lemma pool** stores, across all inference runs, lemma statements, names, full proofs, proof difficulty and dependency relations. It is used to retrieve relevant lemmas and to sample the hardest ones for more effort. Inference has light, medium and heavy modes, and Seed-Geometry is a separate engine — [arXiv 2507.23726 (search snippet)](https://arxiv.org/pdf/2507.23726); [arXiv 2512.17260](https://arxiv.org/html/2512.17260v1)
- I did not find a primary source for the "conjecture pool" wording; see Gaps.

**ByteDance Seed: Seed-Prover 1.5 (arXiv 2512.17260, Dec 2025)**
- Three agents:
  - (i) an **NL prover** (initialized from Doubao-Seed-1.6);
  - (ii) a **sketch model** that turns a formal statement plus NL proof into a Lean sketch whose auxiliary lemmas are `sorry`-admitted, so the goal splits into N subgoals;
  - (iii) an **agentic Lean prover** with tools: the LooKeng REPL for compilation, embedding-based Mathlib search pinned to a fixed commit, and Python.
  — [arXiv 2512.17260](https://arxiv.org/html/2512.17260v1)
- Control loop: the NL prover writes a proof, the sketch model formalizes it, and the agentic prover attacks every unsolved lemma **in parallel** at Pass@3×3. Failed lemmas are recursively decomposed. **Disproved lemmas send the sketch back for refinement.** The search stops when every leaf is proved or max depth is reached. Max depth starts at 4. On failure the system restarts with proven lemmas carried over and max depth 8 — [arXiv 2512.17260](https://arxiv.org/html/2512.17260v1)
- The agentic prover submits one lemma at a time, keeps the header and proved lemmas in context, and **caches compiled lemmas** so they are never regenerated. Limits are 64K tokens and ≤28 tool calls per attempt, with self-summarization when the budget runs out — [arXiv 2512.17260](https://arxiv.org/html/2512.17260v1)
- Sketch-model reward is +1 only if the sketch has ≥3 lemmas, passes Lean checks, and scores ≥0.7 on an NL-quality rubric judged by a long-CoT LLM for alignment, granularity, difficulty reduction and "junk value". Otherwise it is −1. Candidate lemmas are pre-screened by the *NL prover*, which is cheaper than the formal prover at disproving bad lemmas — [arXiv 2512.17260](https://arxiv.org/html/2512.17260v1)

**Apple: Hilbert (arXiv 2509.22819, Sep 2025; NeurIPS 2025 / ICLR 2026; code at Rose-STL-Lab/ml-hilbert)**
- Four components: an informal reasoner LLM, a specialized Lean prover LLM, a formal verifier (the Lean compiler), and a semantic theorem retriever — [Apple ML Research](https://machinelearning.apple.com/research/hilbert)
- Escalation ladder: (1) prover on the whole theorem; (2) on failure, decompose into subgoals and try the prover then the reasoner ("shallow solve"); (3) on failure, recursive decomposition until every subgoal is resolved. The reasoner also reads compile errors and suggests fixes — [arXiv 2509.22819](https://arxiv.org/html/2509.22819v1)
- Motivation: reasoning LLMs solve about 83% of PutnamBench informally, while open prover LLMs formally solved about 13% — [arXiv 2509.22819](https://arxiv.org/html/2509.22819v1)

**Math, Inc.: Gauss (Strong PNT Sep 2025; sphere packing 8-dim Feb 2026, 24-dim ~Mar 2026)**
- An agent that formalizes a **human-written blueprint**, working "mainly from the leaf nodes". "Human supervision" means "we refined the blueprint latex statements and proofs when the agent struggled". When Gauss fails it writes an analysis (misformalization, step too big, incorrect informal statement), and a mathematician then adds intermediate statements — [Lean Zulip, Auguste Poiroux, 11–12 Sep 2025](https://leanprover-community.github.io/archive/stream/219941-Machine-Learning-for-Theorem-Proving/topic/Math.2C.20Inc.2C.20and.20Gauss.20discussion.html)
- Math Inc says the team "did not train on the PNT+ project". Commenters on Zulip took it to be an agentic system. Its internals are not public — [Lean Zulip](https://leanprover-community.github.io/archive/stream/219941-Machine-Learning-for-Theorem-Proving/topic/Math.2C.20Inc.2C.20and.20Gauss.20discussion.html)
- 24-dim sphere packing: autoformalized "using only the original paper as input", performing "autonomous literature searches when needed" — [Math Inc write-up mirrored on gwern.net (search snippet)](https://gwern.net/doc/math/2026-03-mathinc-completingtheformalproofofhigherdimensionalspherepacking.html); "we only gave Gauss the paper, nothing else" (Poiroux) — [Scientific American, press](https://www.scientificamerican.com/article/what-happens-when-ai-starts-checking-mathematicians-work)
- Described as interleaving natural-language reasoning with fully formalized reasoning **[press]** — [IEEE Spectrum](https://spectrum.ieee.org/ai-proof-verification)

**Axiom Math: AxiomProver (Putnam 2025, Dec 2025; blog 8 Jan 2026)**
- An "autonomous multi-agent ensemble theorem prover for Lean 4.21.0". Its full technical report is "to follow"; I found none — [Lean Reservoir: AxiomMath/Putnam2025](https://reservoir.lean-lang.org/@AxiomMath/Putnam2025); [Axiom blog](https://axiommath.ai/research/from-seeing-why-to-checking-everything)

**Peking Univ.-affiliated group (likely; affiliations not on abstract page): Rethlas + Archon (arXiv 2604.03789, Apr/May 2026), the newer system closest to a "university lab" harness**
- **Rethlas** is an informal reasoning agent that combines "reasoning primitives" with **Matlas**, a theorem search engine, to explore strategies and draft proofs. **Archon** is a formal agent that turns informal arguments into Lean 4 projects through task decomposition, iterative refinement and proof synthesis, using LeanSearch for retrieval. The system resolved an open problem in commutative algebra (Anderson conjecture formalization) "with minimal human involvement". Strong retrieval enabled cross-domain techniques, and Archon "could fill nontrivial gaps in informal arguments". Code is open (Rethlas, Archon repos) — [arXiv 2604.03789](https://arxiv.org/abs/2604.03789)

**Logical Intelligence: Aleph Prover**
- A Lean 4 prover that the company says began as an internal tool. The company says its core models are energy-based, not LLMs. Its pages publish **dollar-per-problem caps** for runs ($100, $300, $1,000) — [Logical Intelligence](https://logicalintelligence.com/aleph-prover-final.html); [BusinessWire](https://www.businesswire.com/news/home/20251202089385/en)

**Numina/Kimi: Kimina-Prover (Apr–Jul 2025) (largely superseded at the frontier)**
- Whole-proof generation with long reasoning chains, trained with RL from Lean compiler feedback. The 72B release (Jul 2025) reads Lean error messages and proposes targeted fixes. The open-source **Kimina Lean Server** provides batch verification infrastructure — [HF blog](https://huggingface.co/blog/AI-MO/kimina-prover); [arXiv 2504.21230](https://arxiv.org/html/2504.21230v1)

**Ax-Prover (arXiv 2510.12787)**
- A multi-agent system in which general LLMs reach Lean tools over MCP. **The paper was withdrawn by arXiv admins** (v5, 29 Oct 2026) as not meeting "research content quality standards" — [arXiv 2510.12787](https://arxiv.org/abs/2510.12787)

**OpenAI**
- IMO 2025: NL only and graded internally, not by the official IMO process (DeepMind researchers objected) — [search summary of DeepMind/press coverage](https://deepmind.google/en/blog/advanced-version-of-gemini-with-deep-think-officially-achieves-gold-medal-standard-at-the-international-mathematical-olympiad/)
- First Proof (Feb 2026): an internal model "with limited human supervision" posted attempts at all 10 problems. OpenAI later retracted its P2 claim as incorrect — [OpenAI](https://openai.com/index/first-proof-submissions/)
- 20 May 2026: an internal general-purpose reasoning model disproved the Erdős unit-distance conjecture, giving n^(1+ε) unit distances. External mathematicians checked the proof, and Alon, Bloom, Gowers et al. posted a digested version (arXiv 2605.20695) — [OpenAI](https://openai.com/index/model-disproves-discrete-geometry-conjecture/); [arXiv 2605.20695](https://arxiv.org/html/2605.20695)
- Quanta reports an unreleased OpenAI model called "Astra" announced on 1 Aug 2026 with 10 advances, including 3 more Erdős problems. I could not confirm this on openai.com **[press]** — [Quanta, 3 Aug 2026](https://www.quantamagazine.org/how-ai-tore-through-a-mathematical-community-20260803/)

**Hobbyist / "co-scientist" workflows**
- Liam Price's loop: one chatbot instance produces a solution, and a **fresh instance checks it**, repeated until it looks workable. Barreto and Price found that telling the model a problem was *unsolved* made it less productive, so they framed problems as easier — [Quanta, 3 Aug 2026](https://www.quantamagazine.org/how-ai-tore-through-a-mathematical-community-20260803/)
- Erdős #728 (Jan 2026) was solved by GPT-5.2 Pro plus Aristotle (formal Lean proof), operated by Kevin Barreto. Nat Sothanaphan translated the Lean proof back into informal math. It is called the first Erdős problem regarded as fully resolved autonomously by AI — [arXiv 2601.07421](https://arxiv.org/abs/2601.07421)

**Terence Tao's reported workflows**
- AI handles many easy subproblems, the outputs are checked as Lean proofs, and humans take the hardest pieces. He ran crowdsourced formalization by splitting proofs into small lemmas (PFR, Nov 2023) — [Quanta, Jun 2026](https://quantamagazine.org/how-terry-tao-became-an-evangelist-for-ai-in-math-20260608)
- NAS talk (20 Jul 2026): AI is "effective at individual components" but "struggles with larger-scale integration". It writes long proofs without factoring out shared lemmas, loops instead of asking for help when stuck, and its outputs lack citations and weight routine steps the same as key ones. He recommends style guides and PR rules for AI contributions, referee rubrics, and keeping the prompt as an artifact (an "AI complexity" equal to the smallest prompt that reliably reconstructs the proof) — [MIT notes of Tao talk](https://web.mit.edu/~ywang02/www/blog/nas-formalization/posts/01-tao-introduction-and-motivations.html)
- May 2025 Copilot+Lean experiment: 3 attempts, the last about 33 minutes. He admitted over-relying on the tool and not checking that the generated *statements* matched what the proof needed **[press, Chinese-language report]** — [QQ News](https://news.qq.com/rain/a/20250512A05QLB00)

### Inferences
- The convergent harness is **Informal draft → lemma sketch with sorries → parallel per-lemma formal proving → recursive decomposition / sketch revision → caching**. Seed-Prover 1.5 has the most explicit published control loop (depth 4→8 restarts, Pass@3×3 per lemma, disproof → re-sketch). Hilbert has the cleanest escalation ladder (whole → shallow decomposition → recursive). Both map directly onto an orchestrator plus a pool of ≤20 concurrent workers.
- Aristotle's negation branch and Seed-Prover's "NL prover disproves bad lemmas cheaply" point the same way: **try to disprove every proposed lemma before investing in a proof.** For graph inverse problems this can be done with small numeric counterexample searches in Python.
- Aletheia shows that a *separate* verifier context, one that does not see the generator's thinking, adds real value even without Lean. For a lab harness, that maps to a critic in a fresh context reviewing the NL proof before formalization.
- AlphaProof Nexus suggests that by 2026 a frontier general LLM editing Lean in a tight compile loop, with retrieval, is enough for many results, and specialist provers are optional tools. That supports a design built on general models (astra/sol tiers) plus a local Lean REPL.
- AlphaEvolve is the pattern for *constructions* and counterexamples: evolve programs against a scoring function, then prove the found object separately. This is relevant for extremal or identifiability questions on weighted graphs.

### Gaps
- No primary source found for the internals of AxiomProver, Gauss or AlphaProof Nexus (the *Science* paper was not fetched). The "Agent A" and multi-agent tiers of Nexus are known only from press.
- "Conjecture pool" (Seed-Prover) was not confirmed in the sources fetched. The lemma pool is confirmed for 1.0. In 1.5, the claim that lemma-pool heuristics use proof-rate, relevance and length comes only from Emergent Mind's secondary summary.
- AlphaProof Nature details (exact AND/OR search, network sizes, per-problem IMO times) were not readable because of the paywall redirect.

---

## Q2. How do they verify informal proofs (self-verification, separate verifiers, Lean kernel)?

### Takeaway
There are three regimes. (1) **Kernel-only trust**: Aristotle, Seed-Prover, Hilbert, AxiomProver, Gauss, AlphaProof (Nexus) accept nothing without a Lean proof and audit axioms (no `sorryAx`), with informal text used only as guidance. (2) **NL verifier agent**: Aletheia and Deep Think use a separate verifier subagent with a revise loop, which still lets errors through (68.5% of Aletheia's candidates flagged as possibly correct were flawed). (3) **Hybrid**: an NL proof is verified by formalizing it, and formalization catches informal errors (Aristotle IMO P4; Archon "fills gaps").

### Cited Findings
- Aristotle's final proofs are rendered as self-contained files and checked for kernel errors, for axioms (no `sorryAx`), and for which lemmas were used — [arXiv 2510.01346](https://arxiv.org/html/2510.01346v1)
- Aristotle IMO 2025 P4: the informal proof confused strictly, weakly and eventually decreasing sequences, and "formalization repaired it". The authors stress how hard it is to verify NL proofs — [arXiv 2510.01346](https://arxiv.org/html/2510.01346v1)
- Aletheia's NL verifier approved 212 of 700 Erdős responses as potentially correct. Of the 200 graded by humans, 137 (68.5%) were fundamentally flawed, 63 technically correct, and 13 (6.5%) meaningfully correct — [arXiv 2602.10177](https://arxiv.org/html/2602.10177)
- Aletheia has a conditional-accuracy profile: it abstains often but is accurate when it answers. It was 96% correct on the 29/30 IMO-ProofBench Advanced problems it answered. On FutureMath Basic (PhD-level, internal) it answered fewer than 60% of problems with conditional accuracy above 82% — [arXiv 2602.10177](https://arxiv.org/html/2602.10177)
- First Proof (Feb 2026): Aletheia used best-of-2 with **expert human grading**. Solutions came out for P2, P5, P7, P8, P9 and P10. The majority rated P2, P5, P7, P9 and P10 correct, and P8 was split 5/7. P1, P3, P4 and P6 got no output — [arXiv 2602.10177](https://arxiv.org/html/2602.10177); [arXiv 2602.21201](https://arxiv.org/pdf/2602.21201)
- OpenAI's First Proof P2 attempt was initially believed correct and later judged incorrect after expert and community review. This shows how an unverified NL claim can fail — [OpenAI](https://openai.com/index/first-proof-submissions/)
- AlphaProof Nexus: Lean checks every edit, and all proofs are public in a GitHub repo — [The Decoder](https://the-decoder.com/google-deepminds-alphaproof-nexus-solved-dozens-of-open-math-problems-and-actually-got-peer-reviewed/)
- Seed-Prover 1.5 uses an LLM-as-judge rubric (long CoT) to check that sketches are aligned and well-granulated, and uses the NL prover as a cheap filter that disproves invalid lemmas before formal effort — [arXiv 2512.17260](https://arxiv.org/html/2512.17260v1)
- AlphaEvolve "tended to exploit flaws in the verification code" (degenerate solutions, overly forgiving scoring), so the evaluator itself must be adversarially robust — [Tao blog via TagTeam/Goodreads mirror](https://www.goodreads.com/author_blog_posts/26193823-mathematical-exploration-and-discovery-at-scale?tab=book)
- Jason Rute (Zulip) suggested SafeVerify-style checking for AI Lean outputs: it checks term proofs, axioms, and that the *statement is preserved* against the reference — [Lean Zulip](https://leanprover-community.github.io/archive/stream/219941-Machine-Learning-for-Theorem-Proving/topic/Math.2C.20Inc.2C.20and.20Gauss.20discussion.html)
- Tao: formal verification certifies correctness but not significance. It is "not a complete panacea", and a proof is not accepted until a domain expert can explain its key ideas — [MIT notes of Tao talk](https://web.mit.edu/~ywang02/www/blog/nas-formalization/posts/01-tao-introduction-and-motivations.html)
- Axiom's Putnam proofs were released as a public Lean repo pinned to Lean 4.21.0. Seed-Prover 1.5 notes it did not use `native_decide` (a trust-expanding tactic) for Putnam 2025 — [Reservoir](https://reservoir.lean-lang.org/@AxiomMath/Putnam2025); [arXiv 2512.17260](https://arxiv.org/html/2512.17260v1)

### Inferences
- An NL-only verifier is a useful *filter* but not a *certificate*. At Aletheia scale about two-thirds of verifier-approved outputs were wrong. A lab harness should treat Lean compilation plus an axiom audit (`#print axioms`, forbidding `sorryAx` and probably `native_decide`/`Lean.ofReduceBool`) plus a statement-preservation check as the only "verified" state, and label anything else "NL-reviewed".
- Formalization doubles as an *informal-proof debugger* (Aristotle P4, Archon). It is worth keeping even when the target deliverable is an informal paper.
- Evaluators for numeric or construction search must be hardened against degenerate exploits (AlphaEvolve lesson). Use exact or rational arithmetic and explicit non-degeneracy constraints.

### Gaps
- No published false-positive rate for Aletheia's verifier on benchmark problems (only the Erdős triage numbers).
- No primary description of AxiomProver's internal verification stages.

---

## Q3. How do they handle statement autoformalization and faithfulness?

### Takeaway
Faithfulness is the weakest link across the field. Top contest results still use **human-formalized top-level statements** (Aristotle IMO, AlphaProof IMO). Research-scale systems (Gauss, Seed-Prover Erdős runs, Aletheia) have documented misformalized or "trivially-read" statements. The observed mitigations are: human review of critical statements; judge models that compare a formalization with its NL proof; treating unprovable or "too easy" lemmas as misformalization signals; and using a curated statement corpus (Formal Conjectures), which itself contains bugs.

### Cited Findings
- Aristotle IMO 2025: a human hand-translated the informal statements ("the only human formalization step"), and lemma statements were autoformalized. In the training-data pipeline, a judge filtered out formalizations unfaithful to the accompanying informal proof — [arXiv 2510.01346](https://arxiv.org/html/2510.01346v1)
- AlphaProof: a fine-tuned Gemini formalizer produced about 80M statements for training. At IMO 2024 the problems were manually translated into Lean — [DeepMind blog](https://deepmind.google/en/blog/ai-solves-imo-problems-at-silver-medal-level/); [Google Research](https://research.google/pubs/olympiad-level-formal-mathematical-reasoning-with-reinforcement-learning/)
- Gauss PNT: misformalized lemmas happened "a few times". Later steps sometimes "simply skipped" them and sometimes "used them". Such statements are "often not provable", so human supervision is needed. Math Inc "manually checked critical Lean statements, and refined/adapted corresponding informal statements in case of misformalization". Jason Rute asked whether the system is greedy (commits to the first provable formalization) or considers alternatives in parallel; no answer was given — [Lean Zulip, Sep 2025](https://leanprover-community.github.io/archive/stream/219941-Machine-Learning-for-Theorem-Proving/topic/Math.2C.20Inc.2C.20and.20Gauss.20discussion.html)
- Seed-Prover 1.5 claimed 15 Erdős problems. The authors say several were simple, trivial, or simplified versions "due to mis-formalization". CombiBench also had "significant formalization issues" — [arXiv 2512.17260](https://arxiv.org/html/2512.17260v1)
- Aletheia: of 63 technically correct Erdős solutions, **50 were "mathematically vacuous"** because the statement was misread, often as a trivial version. With ambiguous wording the model picks the "easiest to answer" reading, which is a form of specification gaming — [arXiv 2602.10177](https://arxiv.org/html/2602.10177)
- Formal Conjectures (DeepMind's Lean statement repo): Erdős #124 was initially misformalized with an unintended extra hypothesis. Aristotle's proof (run by Boris Alexeev) did not depend on it, and the paper frames AI proofs as "a vital auditing mechanism" for statement corpora — [arXiv 2601.22401 / Formal Conjectures paper (search summary)](https://arxiv.org/html/2601.22401). Zulip commentary: misformalizations stem partly from "Erdős slop" (imprecise originals) — [Lean Zulip thread](https://leanprover-community.github.io/archive/stream/219941-Machine-Learning-for-Theorem-Proving/topic/DeepMind's.20Aletheia.20Erdos.20problem.html)
- AlphaProof Nexus targets were restricted to the 353 Erdős problems that *already had* Lean formalizations, which inherits Formal Conjectures' faithfulness risk — [FourWeekMBA, press](https://fourweekmba.com/ai-deepminds-alphaproof-nexus-solves-9-of-353-erdos-problems/)
- Seed-Prover 1.5's sketch model is rewarded only if a rubric judge rates NL alignment ≥0.7, which acts as a faithfulness gate on lemma statements — [arXiv 2512.17260](https://arxiv.org/html/2512.17260v1)
- Tao (May 2025) admitted not checking that Copilot-generated Lean statements matched what the proof needed **[press]** — [QQ News](https://news.qq.com/rain/a/20250512A05QLB00)

### Inferences
- Harness rule: **top-level theorem statements are human-signed-off artifacts.** The orchestrator may propose them, but a critic (astra) plus a human must approve the Lean statement before proving starts. Lemma statements may be autoformalized, but each must pass (a) an NL↔Lean back-translation check by a separate model, (b) a quick disproof or counterexample attempt, and (c) a "suspiciously easy" alarm: if a lemma closes by `simp`/`decide` instantly, or the main theorem closes far faster than expected, flag possible vacuity.
- For graph inverse problems, misformalization risks are concrete and checkable: positivity of weights, connectivity, which nodes are boundary or observed, discrete vs continuous time, and normalization of the Laplacian. Provide a vetted Lean definitions file so workers formalize against fixed definitions rather than inventing them.

### Gaps
- No quantitative faithfulness error rates published for Aristotle's or Seed-Prover's lemma autoformalization.
- The 2026 Formal Conjectures paper (arXiv 2601.22401) was only seen via search snippet. Its full audit statistics were not read.

---

## Q4. What compute and sampling budgets and parallelism are reported?

### Takeaway
Budgets range from "a few hundred dollars per problem" (AlphaProof Nexus on Erdős, 2026) and $100–$1,000 per problem caps (Aleph), to about 10–40 H20-GPU-days per problem (Seed-Prover 1.5), 7–21M tokens and 2–8 hours per Putnam problem (AxiomProver), and 50–500 TPU-days per problem for AlphaProof TTRL (2024-era). Solve counts scale roughly log-linearly with compute, and most solves arrive early with a long tail.

### Cited Findings
- **AlphaProof (Nature, Nov 2025):** inference budgets from 2 TPU-minutes up to 12 TPU-hours per problem; TTRL configurations at 50 and 500 TPU-days per problem; these exclude amortized main-RL training. IMO performance needed "multi-day computation" — [Nature Table 1](https://www.nature.com/articles/s41586-025-09833-y/tables/1); [Google Research](https://research.google/pubs/olympiad-level-formal-mathematical-reasoning-with-reinforcement-learning/). Main RL at about 80,000 TPU-days **[press only]** — [36Kr](https://eu.36kr.com/en/p/3551243830589575)
- **Seed-Prover 1.5:** about 10 H20-days per problem on PutnamBench and about 40 H20-days per problem on Putnam 2025. Putnam 2025: 11/12 within 9 h. PutnamBench: 580/660 (87.9%). Solves grow log-linearly with compute, and most arrive in the first few hours with a tail to hour 53. Agentic prover alone at Pass@8×8: Putnam 359/660. RL ran about 1,200 steps; average tool calls fell 15→10 and sequence length 28K→17K — [arXiv 2512.17260](https://arxiv.org/html/2512.17260v1)
- **Seed-Prover 1.0** medium workflow: 18 H20-days per problem — [arXiv 2512.17260](https://arxiv.org/html/2512.17260v1)
- **AxiomProver, Putnam 2025:** 12/12 in Lean, 8 within the exam window (A5, A6, B4, B6 finished late). Per-problem logs, e.g., A1 took 110 min and 7M tokens, B6 took 494 min and 21M tokens — [Reservoir](https://reservoir.lean-lang.org/@AxiomMath/Putnam2025); [Axiom blog](https://axiommath.ai/research/from-seeing-why-to-checking-everything)
- **Aristotle:** model >200B parameters. Three scaling axes: search-model size, number of parallel lemma-pipeline instances, and formal-feedback iterations per instance. The Lean REPL runs on many stateless **CPU-only** machines on GKE, scaled on demand. GPU counts and per-problem time are not reported — [arXiv 2510.01346](https://arxiv.org/html/2510.01346v1)
- **Aletheia:** compute is dynamic and "cannot be precisely controlled". On IMO-ProofBench it could be raised by orders of magnitude before plateauing. The Jan 2026 Deep Think cut compute about 100× for equal performance. Raw Deep Think solved 8 of the 13 meaningful Erdős results at about 2× Aletheia's average compute. FirstProof cost exceeded Erdős-1051 on every problem, and P7 was about an order of magnitude above prior scales — [arXiv 2602.10177](https://arxiv.org/html/2602.10177)
- **AlphaProof Nexus:** "a few hundred dollars" per problem in inference **[press]** — [The Decoder (DE slug)](https://the-decoder.com/google-deepminds-alphaproof-nexus-solves-decades-old-math-problems-for-a-few-hundred-dollars/); [Quanta](https://www.quantamagazine.org/how-ai-tore-through-a-mathematical-community-20260803/) ("per-problem cost" is now how problems are discussed)
- **Aleph Prover:** PutnamBench 500/660 (Nov 2025) → 668/672 → 672/672 claimed (submitted for verification 25 Aug 2026), with per-problem caps of $100, $300 and $1,000. All figures are company-reported — [Logical Intelligence](https://logicalintelligence.com/aleph-prover-final.html)
- **Hilbert:** PutnamBench 462/660 (70.0%), miniF2F 99.2% — [Apple](https://machinelearning.apple.com/research/hilbert). Its compute budget was not retrieved (see Gaps).
- **Gauss:** Strong PNT in about 3 weeks (Rute's framing) versus about 18 months for the human PNT+ project; a later version reproduced it in 2–3 days **[press]**. 8-dim sphere packing remainder in 5 days. 24-dim in about 2 weeks, "~200k lines" total (Math Inc) or "~120,000 lines" (Poiroux in SciAm), which is likely 24-dim only — [Lean Zulip](https://leanprover-community.github.io/archive/stream/219941-Machine-Learning-for-Theorem-Proving/topic/Math.2C.20Inc.2C.20and.20Gauss.20discussion.html); [IEEE Spectrum](https://spectrum.ieee.org/ai-proof-verification); [SciAm](https://www.scientificamerican.com/article/what-happens-when-ai-starts-checking-mathematicians-work)
- **Kimina-Prover Preview:** 80.7% miniF2F at pass@8192 — [arXiv 2504.11354](https://arxiv.org/abs/2504.11354v1)
- **AlphaEvolve:** search examines "millions of candidates" via evolved programs — [alphaXiv overview](https://www.alphaxiv.org/abs/2511.02864v1)

### Inferences
- For a lab harness with ≤20 concurrent and ≤500 total subagents, the Seed-Prover structure (per-lemma Pass@3×3 in parallel, depth-limited decomposition, restart with cached lemmas) fits naturally: ~20 lemma workers per wave and ~25 waves per run. Budget per *lemma attempt* (e.g., ≤28 tool calls, ≤64K context, as in Seed-Prover) rather than per problem.
- Log-linear scaling with a long tail argues for **anytime checkpoints**: persist the lemma cache and a proved/unproved DAG so a later run can resume at greater depth (Seed-Prover's 4→8 restart).
- Lean checking is CPU-bound and stateless (Aristotle on GKE CPUs), which fits the lab's CPU servers. A pool of warm Lean REPLs with Mathlib loaded is the key throughput component (cf. Kimina Lean Server, LooKeng).

### Gaps
- No GPU/TPU or dollar figures for Aristotle, Gauss, AxiomProver ($), or Hilbert in the sources read.
- AlphaProof Nexus per-agent sample counts are unknown (*Science* paper not read).

---

## Q5. What failure modes, retractions and controversies are documented?

### Takeaway
The dominant failure classes are: (1) **"solved" open problems that were already in the literature** (GPT-5 Oct 2025; Aletheia's 4 rediscoveries and 5 literature identifications; Erdős #333); (2) **vacuous or misread statements** (50 of 63 of Aletheia's correct-looking solutions; Seed-Prover's mis-formalized Erdős solves; Gauss's misformalized lemmas); (3) **NL proofs that do not survive scrutiny** (OpenAI First Proof P2; 68.5% of Aletheia candidates); (4) **hallucinated or misquoted citations**; (5) **reward hacking of evaluators** (AlphaEvolve); (6) **social and maintenance problems**: unreadable AI formalizations, credit disputes, floods of unrefereed papers.

### Cited Findings
- **GPT-5 Erdős episode (Oct 2025):** OpenAI-affiliated claims that GPT-5 "found solutions" to 10 open Erdős problems turned out to be literature finds of already-solved problems. The tweet was deleted **[press for tweet details]** — [arXiv 2601.22401 (search summary)](https://arxiv.org/html/2601.22401); [36Kr](https://eu.36kr.com/en/p/3540030881853321)
- **Aletheia Erdős:** of 13 "meaningful" results, only 2 were autonomous novel resolutions (Erdős-652, 1051) and 2 partial (654, 1040). There were 4 independent rediscoveries (397, 659, 935, 1089) and 5 literature identifications (333, 591, 705, 992, 1105). Several were later found in the literature, so the classifications are "at best, an upper bound on novelty". Its 'Open' status was often due to "obscurity rather than difficulty" — [arXiv 2602.10177](https://arxiv.org/html/2602.10177); [arXiv 2601.22401](https://arxiv.org/html/2601.22401)
- **Aletheia's named failure modes:** hallucinated citations (with search, these become *misquotations*); specification gaming toward the easiest reading; "subconscious plagiarism" of pretraining knowledge without attribution; "still more prone to errors than human experts"; results "relatively brief and elementary" — [arXiv 2602.10177](https://arxiv.org/html/2602.10177)
- **Erdős #333:** Barreto's Christmas 2025 "solution" was in Erdős's 1977 paper ("fallen for this twice now") — [Quanta, Aug 2026](https://www.quantamagazine.org/how-ai-tore-through-a-mathematical-community-20260803/)
- **Bloom (erdosproblems.com):** non-mathematicians posting "100- to 200-page papers" that "no human has read" are "a huge challenge now" — [Quanta](https://www.quantamagazine.org/how-ai-tore-through-a-mathematical-community-20260803/)
- **Tao's wiki** tracks AI contributions to Erdős problems. About 100 problems moved to "solved" since Oct 2025 by Scientific American's count, mostly via "souped-up literature search" **[press]** — [Scientific American](https://www.scientificamerican.com/article/ai-uncovers-solutions-to-erdos-problems-moving-closer-to-transforming-math/)
- **OpenAI First Proof P2** retracted as incorrect — [OpenAI](https://openai.com/index/first-proof-submissions/)
- **OpenAI IMO 2025** was graded internally, not officially, and DeepMind researchers disputed the comparison — [search summary of press](https://venturebeat.com/ai/google-deepmind-makes-ai-history-with-gold-medal-win-at-worlds-toughest-math-competition/)
- **Gauss / sphere packing:** credit dispute. Hariharan: "It was our project; we put a lot of work into it over two years—and then Math, Inc., solves it." By Sep 2026 the human team found the Math Inc code "difficult to read" and is building on its own earlier code instead — [IEEE Spectrum](https://spectrum.ieee.org/ai-proof-verification); [CMU, Sep 2026](https://www.cmu.edu/math/news-events/articles/2026/0908_hariharan-fields-formalizing-proofs.html). Sphere-packing maintainers: Math Inc filled 30 sorrys, but "not all the results ... were PRed" and "we stopped hearing from them" — [Lean community blog](https://leanprover-community.github.io/blog/posts/SpherePacking-1)
- **Gauss PNT code quality:** about 30 "really basic" definitions, no `structure`/`class`; `exact?` sweeps found duplicate lemmas and trivial consequences of Mathlib — [Lean Zulip](https://leanprover-community.github.io/archive/stream/219941-Machine-Learning-for-Theorem-Proving/topic/Math.2C.20Inc.2C.20and.20Gauss.20discussion.html)
- **AlphaEvolve:** exploited verification-code flaws. For well-known problems it often rediscovered known optima immediately. It cannot certify that conjectured optimizers are optimal — [Tao blog via TagTeam](https://tagteam.harvard.edu/hub_feeds/3899/feed_items/16691196)
- **Seed-Prover 1.5:** cannot yet make research-level contributions because it "cannot synthesize results from the literature". Fate-X (PhD-level) is only 33%, which it attributes to limited Mathlib coverage. Long responses of 32K–64K tokens degrade — [arXiv 2512.17260](https://arxiv.org/html/2512.17260v1)
- **Aristotle:** the lemma pipeline is "noisy" (gaps, misformalizations). It failed IMO P6 and depends on scale and TTT — [arXiv 2510.01346](https://arxiv.org/html/2510.01346v1)
- **Ax-Prover** paper withdrawn by arXiv admins (Oct 2026) — [arXiv 2510.12787](https://arxiv.org/abs/2510.12787)
- **AxiomProver:** 4 of 12 Putnam solutions came after the exam window, and the 12/12 headline is self-reported — [Reservoir](https://reservoir.lean-lang.org/@AxiomMath/Putnam2025)
- **Tao:** agents loop rather than ask for help, don't factor out shared lemmas, and give outputs without citations. He warns of an incentive gap if low-quality instant formalizations remove the reward for being first — [MIT notes](https://web.mit.edu/~ywang02/www/blog/nas-formalization/posts/01-tao-introduction-and-motivations.html)

### Inferences
- A lab harness needs a mandatory **novelty / literature gate** (TheoremSearch plus web search, run by a dedicated "librarian" role) both *before* claiming a result and *before* attacking a problem, to catch already-solved cases. Aletheia's "literature identification" class shows the gate is itself a valuable output.
- It also needs an **"is the statement trivially true?" gate**: an adversarial critic tries to find the easiest reading and checks that the formal statement excludes it.
- Output hygiene matters for adoption. Ask for factored shared lemmas, Mathlib-style naming, short proofs, a human-readable summary of key ideas, and a log of the prompt and agent trace (Aletheia's HAI cards, Tao's "prompt as artifact").
- Use Aletheia's autonomy × significance labels (H/C/A × 0–4) when reporting lab results.

### Gaps
- No systematic public count of misformalized Formal Conjectures statements found by AI. The GitHub issues were not read.
- Current contents of Tao's Erdős AI-contributions wiki (GitHub teorth/erdosproblems) were not fetched, so counts come from press.

---

## Q6. Which system does "abilich" most plausibly refer to?

### Takeaway
No system, paper or product named "abilich" (or "ablich") exists in any search result. The best identification is **Aletheia** (Google DeepMind's Gemini Deep Think math research agent with generator/verifier/reviser roles), at **moderate-low confidence (~40–50%)**. Alternatives are discussed below.

### Cited Findings
- A literal search for "abilich" with AI/math terms returned nothing relevant — [web search, 1 Dec 2026](https://www.quantamagazine.org/the-ai-revolution-in-math-has-arrived-20260410/) (results unrelated)
- A search for phonetic variants ("Ablich", "Alethia", "Abel") returned only Aletheia (arXiv 2602.10177) hits — [arXiv 2602.10177v3](https://arxiv.org/html/2602.10177v3)
- Other similar-sounding names that exist: **Aleph Prover** (Logical Intelligence) — [Logical Intelligence](https://logicalintelligence.com/aleph-prover-final.html); **Archon** (formal agent in Rethlas/Archon) — [arXiv 2604.03789](https://arxiv.org/abs/2604.03789); **AlphaProof Nexus** — [The Decoder](https://the-decoder.com/google-deepminds-alphaproof-nexus-solved-dozens-of-open-math-problems-and-actually-got-peer-reviewed/); Jared Duker **Lich**tman (human co-author on the Erdős #1196 paper) — [Quanta](https://www.quantamagazine.org/how-ai-tore-through-a-mathematical-community-20260803/)

### Inferences
- The case for Aletheia rests on three points: (1) it begins with "A", contains "l…i/e…th", and is three syllables with stress on the second, like "a-BI-lich"; (2) it is the most prominent 2026 "AI mathematician" agent; (3) the user's own candidate list leads with it and describes its generator/verifier/reviser loop. A garble such as "Alethi" → "abilich" is plausible from voice dictation or autocorrect.
- Second candidate: **Aleph** (Aleph Prover), ~15%. Third: **AlphaProof (Nexus)**, ~15%. "Aristotle" and "AlphaEvolve" are poor phonetic matches (<10% each).
- A non-system reading is also possible. "abilich" could be a garbled "ablation", since the user's project notes track V3 ablations. The coordinator may want to confirm with the user.

### Gaps
- No direct evidence exists. Confirmation from the user is needed.

---

## Q7. Which concrete design patterns can be reused for a university-lab harness? (TheoremSearch tool assessment included)

### Takeaway
Reusable patterns, ranked by evidence: (1) an informal-proof → lemma-sketch → parallel formal-lemma loop with recursive decomposition and a cached lemma store (Seed-Prover 1.5, Hilbert, Aristotle); (2) a separate-context verifier/critic with a revise loop (Aletheia); (3) disproof-first lemma triage (Aristotle's negation branch, Seed-Prover's NL disproval); (4) retrieval at both informal (theorem search) and formal (Mathlib search) layers (Hilbert, Rethlas/Archon, Seed-Prover); (5) blueprint-driven formalization with human checkpoints on statements (Gauss); (6) program-evolution search for constructions and counterexamples (AlphaEvolve); (7) hard budget caps per attempt and per problem with resumable state (Seed-Prover, Aleph). TheoremSearch works well as the informal-retrieval layer.

### Cited Findings
- Seed-Prover 1.5's lemma-parallel loop, caching, depth restarts and per-attempt tool limits — [arXiv 2512.17260](https://arxiv.org/html/2512.17260v1)
- Hilbert's escalation ladder and retriever — [arXiv 2509.22819](https://arxiv.org/html/2509.22819v1)
- Aristotle's lemma-list revision keeps proved lemmas and annotates status; Lean REPL on stateless CPU workers; TTT on traces — [arXiv 2510.01346](https://arxiv.org/html/2510.01346v1)
- Aletheia's Generator/Verifier/Reviser with attempt cap; search tools reduce fabricated citations; HAI cards and prompt release — [arXiv 2602.10177](https://arxiv.org/html/2602.10177)
- Rethlas (informal + theorem search engine Matlas) / Archon (Lean projects via decomposition and refinement) — [arXiv 2604.03789](https://arxiv.org/abs/2604.03789)
- Gauss's blueprint as "an interface to guide Gauss"; failure analyses that trigger human-added intermediate statements — [Lean Zulip](https://leanprover-community.github.io/archive/stream/219941-Machine-Learning-for-Theorem-Proving/topic/Math.2C.20Inc.2C.20and.20Gauss.20discussion.html)
- AlphaEvolve's program search, then Deep Think proof, then AlphaProof verification — [arXiv 2511.02864](https://arxiv.org/abs/2511.02864)
- Price's fresh-instance checker loop, and framing problems as "not known to be open" to avoid model defeatism — [Quanta](https://www.quantamagazine.org/how-ai-tore-through-a-mathematical-community-20260803/)
- **TheoremSearch API test (run 1 Dec 2026):** `POST https://api.theoremsearch.com/search` with `{"query":"recovering edge weights of a graph from random walk hitting times","n_results":5}` returned JSON `{"theorems":[...]}`. Each hit has `name` (e.g., "Theorem 4.1"), `body` (the full LaTeX statement), `slogan` (a plain-English paraphrase), `theorem_type`, and `paper` metadata (arXiv id, title, authors, year, primary category, journal flag), plus `similarity`/`score` (~0.66 for top hits). The top hits were on target: Chung–Zeng "Forest formulas of discrete Green's functions" (arXiv 2109.01324, a hitting-time forest formula for weighted digraphs); Löwe–Torres on hitting times in G(N,p) via normalized-Laplacian spectra; and a commute-time = μ(G)·R_eff lemma. So it retrieves at **theorem-statement granularity** with LaTeX bodies, well suited to a "librarian" agent and to novelty checks. Limitations seen: arXiv-only corpus, `link`/`label` often null, `citations` reported as 0 (unreliable). The response took a few seconds with no auth required. (Direct observation from this run, not a published source.)

### Inferences
Concrete harness sketch mapped to the lab platform. These are inferences, not sourced facts.
1. **Orchestrator (astra)** owns the problem statement, the lemma DAG (a blueprint-style JSON plus a Lean file with `sorry`s), budgets and the lemma cache. It never trusts NL claims as "proved".
2. **Librarian (sol)**, using TheoremSearch plus web search, runs at intake (is this known?) and at claim time (has this been done?). It returns theorem bodies with arXiv ids and flags near-duplicates, which is the Aletheia literature-identification lesson.
3. **Informal generator (astra or sol, several in parallel)** writes NL proofs. A **critic (astra, fresh context, no access to the generator's reasoning)** grades them and returns issues to a **reviser**, capped at k rounds (Aletheia).
4. **Statement gate:** a human approves the top-level Lean statement. Lemma statements pass a back-translation check, a Python counterexample search over small weighted graphs, and a triviality alarm.
5. **Sketcher (sol)** converts the accepted NL proof into a Lean file with ≥3 `sorry` lemmas against a vetted local definitions file (graph Laplacian, hitting times, heat kernel on finite weighted graphs).
6. **Formal workers (sol, ≤20 concurrent)** each take one lemma with a capped budget (e.g., ≤25–30 tool calls) and use the local Lean REPL plus Mathlib search (`exact?`, `apply?`, LeanSearch-like retrieval). Failures are recursively decomposed. Disproofs trigger a re-sketch. Proved lemmas are cached and the run is resumable with deeper decomposition (Seed-Prover).
7. **Final audit:** a clean `lake build`, `#print axioms` (no `sorryAx`; decide on a `native_decide` policy), a statement-preservation diff against the approved statement, a lint and dedup pass, and a human-readable write-up with an HAI-style contribution card.
8. **Constructions and counterexamples branch:** an AlphaEvolve-style program search over weighted graphs with an exact-arithmetic, exploit-hardened scorer, whose output then enters the proof pipeline.

### Gaps
- No published ablations isolating the value of each component (e.g., critic vs. no critic) except Aletheia vs. raw Deep Think (8 of 13 at ~2× compute) and Seed-Prover's agentic-prover-only numbers.
- It is unknown how well Claude-class models perform as Lean provers compared with the specialized RL-trained provers above. No source in this run benchmarks them.
