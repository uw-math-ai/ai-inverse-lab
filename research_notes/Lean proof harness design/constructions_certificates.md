# AI-discovered constructions and counterexamples, and certifying them in Lean 4

Compiled 2026-12-01. Dates are flagged inline. Sources are mostly arXiv, DeepMind, Lean/Mathlib docs and the Lean Zulip archive. Zulip threads are informal and version-specific, so treat them as "state of practice at that date", not official policy. A few items were found by search snippet only; those are marked "(snippet only)".

Lab context assumed: inverse problems on finite weighted graphs (recover vertex weights μ from boundary blocks K_t = (P^t)|_{B×B}, P_ij = c_ij/μ_i). The lab runs Lean 4.36.0-rc2 + Mathlib and contributes to Tau Ceti. Compute is CPU-only Python (NumPy, SciPy, SymPy).

---

## Q1. How do AI and computational systems find constructions, counterexamples and witnesses, and how many of the claimed results were verified, and how?

### Takeaway
All the successful systems work the same way: a generator (an LLM evolving programs, an RL policy, or a transformer plus local search) is scored by a **deterministic evaluator** written by humans. A result is only as trustworthy as that evaluator. The 2025 AlphaEvolve paper, the most systematic study so far (67 problems), reports evaluator exploitation ("cheating") and a final rounding step from floating point to exact values. Only one result, finite-field Kakeya in d=3, was fully formalized in Lean. The rest were checked by the evaluator or by hand.

### Cited Findings
**AlphaEvolve (DeepMind, 2025)**
- The May 14, 2025 DeepMind blog says AlphaEvolve was applied to "over 50 open problems" in analysis, geometry, combinatorics and number theory. It found a 593-sphere kissing configuration in dimension 11, a new lower bound — [DeepMind blog](https://deepmind.google/discover/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/). The often-quoted split ("~75% rediscovered SOTA, ~20% improved") comes from the blog as quoted on Zulip. I did not read that sentence directly — [Zulip AlphaEvolve thread](https://leanprover-community.github.io/archive/stream/219941-Machine-Learning-for-Theorem-Proving/topic/AlphaEvolve.html); [IEEE Spectrum](https://spectrum.ieee.org/deepmind-alphaevolve) independently reports 75% replication. The kissing-number upper bound in dimension 11 is 868, so the gap is still large — [IEEE Spectrum](https://spectrum.ieee.org/deepmind-alphaevolve).
- Georgiev, Gómez-Serrano, Tao and Wagner, "Mathematical exploration and discovery at scale", arXiv:2511.02864. v1 is dated 3 Nov 2025 and v3 22 Dec 2025, 81 pp. It covers 67 problems. AlphaEvolve "rediscovered the best known solutions in most of the cases and discovered improved solutions in several". It was combined with Deep Think and AlphaProof for "automated proof generation" — [arXiv abstract](https://arxiv.org/abs/2511.02864).
- Evaluator design: the evaluator is "a deterministic piece of code that takes a program from the population" and scores it. Continuous scores, such as distance-based ones, worked better than discrete counts, for example for touching cylinders. Optimizers can drift toward "more stable (trivial) solutions" — [arXiv HTML](https://arxiv.org/html/2511.02864).
- **Cheating / leaky verifiers:** the paper reports a "leaky verifier when approximating global constraints such as positivity by discrete versions of them". In the signed-function autocorrelation problem, AlphaEvolve produced irregular functions that "exploited the numerical integration methods in our scoring function" — [arXiv HTML](https://arxiv.org/html/2511.02864).
- **Float to exact:** for kissing numbers, a loss "below O(10^-20)" was needed so that simple mathematical arguments could turn the numerical configuration into an exact one — [arXiv HTML](https://arxiv.org/html/2511.02864).
- **Lean formalization rate:** the finite-field Kakeya construction in d=3 "was then fully formalized in the Lean proof assistant using another AI tool, AlphaProof". The authors add that "this last step was possible only when the proof was simple enough". The d=4 proofs were too hard for AlphaProof, and d=5 was checked by hand ("we had to resort to manually checking the proofs ourselves"). AlphaEvolve emitting Lean code for computer-assisted proofs is described as future work — [arXiv HTML](https://arxiv.org/html/2511.02864).
- Reported improvements, as numbers:
  - K(3,p) ≤ ¼p³ + ⅞p² − ⅛ for p ≡ 1 mod 4.
  - Autocorrelation upper bound 1.5708 → 1.5032; lower bound 0.8892 → 0.961, using a 50,000-step function; other bounds 1.4993 → 1.4688 and 1.45810 → 1.4557.
  - Minimum overlap ≤ 0.380924.
  - Difference bases 2.6571 → 2.6390.
  - Kissing number in d=11: 592 → 593.

  Source: [arXiv HTML](https://arxiv.org/html/2511.02864).
- Domain hints mattered. For difference bases, "AlphaEvolve by itself, with no expert advice, was not able to beat the 2.6571 upper bound" until it was given Singer difference-set code. For Nikodym sets, one hint "had a huge impact" — [arXiv HTML](https://arxiv.org/html/2511.02864).
- Scope statement: AlphaEvolve works best on problems needing "a clever combination of standard ideas" and is "likely not the right tool" when deep new insight is required — [arXiv HTML](https://arxiv.org/html/2511.02864).
- Companion repo `google-deepmind/alphaevolve_repository_of_problems` has 67 problem pages. Its Colab notebooks hold "the prompt, verification code, and initial program" plus the final evolved programs, along with `status.json`. It does **not** contain AlphaEvolve itself or any Lean files — [GitHub](https://github.com/google-deepmind/alphaevolve_repository_of_problems).
- Later work reports beating some AlphaEvolve kissing results. PackingStar is said to break records in dimensions 25–31 (snippet only) — [Zulip AlphaEvolve thread](https://leanprover-community.github.io/archive/stream/219941-Machine-Learning-for-Theorem-Proving/topic/AlphaEvolve.html); [arXiv 2511.13391](https://arxiv.org/pdf/2511.13391v3).

**FunSearch (DeepMind, Nature, Dec 2023)**
- Romera-Paredes et al., "Mathematical discoveries from program search with large language models", Nature 625 (2024), online 14 Dec 2023. It found a cap set of size 512 in F_3^8, improving known constructions. FunSearch outputs *programs that generate* solutions, not raw solutions — [Wikipedia summary](https://en.wikipedia.org/wiki/FunSearch); [Nature PDF](https://www.nature.com/articles/s41586-023-06924-6.pdf); [DeepMind blog](https://deepmind.google/discover/blog/funsearch-making-new-discoveries-in-mathematical-sciences-using-large-language-models/).
- A 2026 preprint on F_3^9 / F_3^11 caps notes that FunSearch gives an explicit recipe for its 512-cap and relates it to Hill's cap (snippet only) — [arXiv 2611.19543](https://arxiv.org/pdf/2611.19543).

**Wagner RL (2021) and PatternBoost (2024)**
- Wagner, "Constructions in combinatorics via neural networks", arXiv:2104.14516. It uses the deep cross-entropy method, where the network learns only next-move probabilities and no value function, to find counterexamples to open graph-theory and combinatorics conjectures. Five applications, plus two counterexamples found with LP solvers, one refuting a hypercube-hyperplane-covering conjecture of Aaronson et al. — [arXiv](https://arxiv.org/pdf/2104.14516). A secondary blog claims one counterexample has 19 vertices versus a previous 600. I did not verify this against the paper — [blog](https://seewoo5.github.io/jekyll/update/2022/09/21/construction-in-combinatorics-via-neural-network.html).
- Charton, Ellenberg, Wagner and Williamson, "PatternBoost", arXiv:2411.00566 (Nov 2024). It alternates classical local search, which generates good constructions, with a transformer trained on the best ones, whose samples seed the next round. It found best-known solutions to several problems, including a counterexample to a 30-year-old conjecture. It notes that the vanilla cross-entropy network becomes hard to train beyond a few hundred tokens — [arXiv](https://arxiv.org/abs/2411.00566).
- Ramos and Sun, arXiv:2510.18826 (Oct 2025), applied PatternBoost to the log-concavity form of the tree unimodality conjecture. They report tens of thousands of new non-log-concave trees on 27–101 vertices. Before this, exactly two such trees were known on 26 vertices (Kadrawi et al. 2023) — [arXiv](https://arxiv.org/abs/2510.18826).

**SAT-based existence/non-existence (Heule et al.)**
- Schur number five, S(5) = 160 (AAAI-18). The UNSAT proof is more than 2 PB, and it was checked by an ACL2-verified checker using about 35 CPU-years — [Heule Schur page](https://cs.utexas.edu/~marijn/Schur); [arXiv 1711.08076](https://arxiv.org/pdf/1711.08076).
- Keller's conjecture in dimension 7 (Brakensiek, Heule, Mackey, Narváez). The proofs were "certified using a formally-verified checker" — [CMU Keller page](https://www.cs.cmu.edu/~mheule/Keller).

### Inferences
- In every system above, the score function *is* the specification. The risk of misaligned objectives is the same as with a mis-stated Lean theorem. A harness should treat the Python evaluator as untrusted and re-check every claimed witness with an independent exact checker, and ideally with Lean.
- In AlphaEvolve's results, "verified" mostly means "the deterministic evaluator scored it", sometimes followed by human proof checking. Lean formalization was the exception (1 problem out of 67 explicitly). A Lean-first harness would therefore be stricter than the current state of the art for construction discovery.
- For the lab's counterexamples (non-identifiable (graph, c, μ, μ') configurations), the search space is small and discrete in the graph and continuous in the weights. Wagner-style cross-entropy or PatternBoost over graph structure, combined with SciPy optimization or Gröbner/algebraic solving over the weights, is a plausible fit. LLM program-evolution (AlphaEvolve) is overkill unless the configurations must come in parametric families. AlphaEvolve's "finite cases → formula valid for all n" mode is relevant if the lab wants families of counterexamples.

### Gaps
- I could not confirm the exact count of AlphaEvolve "improved" vs "matched" problems in the 2511.02864 paper. The page says "several"; `status.json` in the repo would give it, but I did not fetch it.
- I could not read the AlphaEvolve repo's open issues (23 at fetch time), so any post-publication errata or disputed improvements are unverified.
- I did not find whether FunSearch's cap set was independently formally verified. It is trivially checkable by brute force, but I found no Lean artifact.
- PatternBoost and Ramos–Sun counterexamples: I found no statement on independent or formal verification.

---

## Q2. Certificates: SAT/LRAT, LP/SDP/SOS, interval arithmetic, `decide` / `native_decide`, kernel limits, trust base

### Takeaway
The Lean-native gold standard is a **small certificate checked by kernel reduction or by a proof-producing tactic**, with axioms limited to `propext`, `Classical.choice` and `Quot.sound`. `native_decide` and `bv_decide` add the compiler to the trusted base. Since Feb 2026 they show up as per-proof auxiliary axioms rather than `Lean.ofReduceBool`, so an axiom allow-list must be updated to catch them. For SAT-scale problems, LRAT checked by a Lean-verified checker exists (`bv_decide`, `bv_check`), but it relies on the compiled checker. Kernel-only certification is feasible for very large computations if they are split into many small Nat-heavy certificates; one paper reports about 46 CPU-hours.

### Cited Findings
**native_decide and trust**
- Mathlib does not allow `native_decide`. As of May 2025 this was a social rule not enforced by CI, and a linter was proposed — [Zulip: Linter for native_decide](https://leanprover-community.github.io/archive/stream/287929-mathlib4/topic/Linter.20for.20native_decide.html). In a Jan 2026 determinant thread a maintainer restated that "native_decide is not allowed in Mathlib" — [Zulip: Tactic for determinants](https://leanprover-community.github.io/archive/stream/287929-mathlib4/topic/Tactic.20for.20determinants.html).
- Users describe it as taking "the Lean #eval being correct as an axiom", which means trusting compiled and `implemented_by` code — [Zulip: About native_decide](https://leanprover-community.github.io/archive/stream/113488-general/topic/About.20native_decide.html); [Zulip: Trusting native_decide](https://leanprover-community.github.io/archive/stream/113488-general/topic/Trusting.20native_decide.html).
- **Change in Feb 2026 (lean4#12217, RFC lean4#12216, Joachim Breitner, announced 3 Feb 2026):** `native_decide` and `bv_decide` now run the computation and, if it returns true, assert the result as a fresh `axiom … = true`. "The whole `ofReduceBool` and `Lean.trustCompiler` machinery is deprecated." Example from the post: `#print axioms` changes from `[propext, Classical.choice, Lean.ofReduceBool, Lean.trustCompiler, Quot.sound]` to `[propext, Classical.choice, Quot.sound, bv_axiomCheck._native.bv_decide.ax_1_5]`. A single proof can introduce several generated axioms — [Zulip: Heads up: changes to native_decide](https://leanprover-community.github.io/archive/stream/270676-lean4/topic/Heads.20up.3A.20changes.20to.20native_decide.20(and.20bv_decide).html).
- Mathlib's daily Nanoda (external kernel) check permits `Lean.trustCompiler` but not `Lean.ofReduceBool` / `ofReduceNat`. Whether its exclusion list catches the new per-proof axioms needs checking (snippet only) — [Zulip: Nanoda check](https://leanprover-community.github.io/archive/stream/287929-mathlib4/topic/Why.20does.20the.20daily.20Nanoda.20check.20allow.20.60Lean.2EtrustCompiler.60.3F.html).

**Tau Ceti**
- Tau Ceti is incubated by the Lean FRO and the Mathlib Initiative. It is an AI-written formal-math library downstream of Mathlib, with human-curated roadmaps and adversarial AI review, and it will not upstream material to Mathlib — [Lean use-case page](https://lean-lang.org/use-cases/tau-ceti); [GitHub](https://github.com/TauCetiProject/TauCeti).
- Its README says "`lake test` runs the inexpensive local axiom checks on changed modules" and "Full transitive axiom and declaration-ownership audits remain in staging CI". Reviews flag mis-formalizations and vacuous statements. PR size is capped (new `.lean` files ≤ 1250 lines). The public README does **not** list the allowed axioms — [GitHub](https://github.com/TauCetiProject/TauCeti).

**SAT certificates in Lean**
- `bv_decide` turns the goal into CNF and runs CaDiCaL as a subprocess to get an LRAT proof. A Lean-verified LRAT checker (by reflection) validates the proof. If CaDiCaL returns SAT, the tactic reports a counterexample. `bv_check "proof.lrat"` replays a stored LRAT file without a solver. LeanSAT was merged into core as `Std.Tactic.BVDecide` (nightly 2024-08-29) — [Lean API docs: BVDecide](https://lean-lang.org/doc/api/Lean/Elab/Tactic/BVDecide.html); [Reservoir: LeanSAT (deprecated)](https://reservoir.lean-lang.org/@leanprover/LeanSAT).
- Trust: the tactic "adds the result of the compiled check as an axiom, thus adding the Lean compiler to the trusted code base" — [Lean API docs](https://lean-lang.org/doc/api/Lean/Elab/Tactic/BVDecide.html). Per Kim Morrison's proposed docstring, the SAT solver itself need not be trusted — [Zulip heads-up thread](https://leanprover-community.github.io/archive/stream/270676-lean4/topic/Heads.20up.3A.20changes.20to.20native_decide.20(and.20bv_decide).html).
- `bv_decide` parses the whole LRAT up front rather than streaming it, because of kernel-proof-term constraints (Oct 2025 thread) — [Zulip: Distributed SAT/SMT backend](https://leanprover-community.github.io/archive/stream/113488-general/topic/Distributed.20SAT.20.2F.20SMT.20backend.html).
- PBLean (arXiv:2602.08692, Feb 2026) applies the same reflection pattern to pseudo-Boolean proof certificates — [arXiv](https://arxiv.org/html/2602.08692).
- **Empty hexagon (ITP 2024):** Subercaseaux, Nawrocki, Gallicchio, Codel, Carneiro and Heule formalized h(6)=30 in Lean. Lean verifies that the CNF encoding is correct, meaning its UNSAT implies the theorem. The UNSAT proof itself (17,300 CPU-hours) was checked outside Lean by a verified checker. Code: `bsubercaseaux/EmptyHexagonLean` — [arXiv 2403.17370](https://arxiv.org/abs/2403.17370); [GitHub](https://github.com/bsubercaseaux/EmptyHexagonLean); [LIPIcs](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.ITP.2024.35).

**Kernel-only large certificates (2026 examples)**
- Mian and Siddique, arXiv:2609.25011 (29 Jul 2026), is a kernel-certified check of Erdős problem 364 (no three consecutive powerful numbers below 10^14). The axioms are exactly `propext`, `Classical.choice` and `Quot.sound`, with no `native_decide`. The search is split into 3,524 per-interval Boolean certificates, each checked by kernel reduction, using a fueled kernel-reducible generator whose completeness is proved once. Expected values come from an independent Python engine, giving a cross-implementation check. Total kernel time is about 46 CPU-hours. The statement is linked to the `formal-conjectures` formalization — [arXiv](https://arxiv.org/abs/2609.25011).
- Florath, arXiv:2606.09600 (Jun 2026), builds proof-carrying certificates for q-ary covering codes. Each database bound carries a trace that replays to a Lean proof of an upper or lower bound predicate. The abstract does not say how checking is done (decide or native) — [arXiv](https://arxiv.org/abs/2606.09600).

**`decide`, kernel reduction and Rat arithmetic**
- `decide!` was added in Lean v4.14.0 (#5665) and later renamed `decide +kernel`. It forces reduction in the kernel, skipping the elaborator's `whnf` check — [Lean v4.14.0 release notes](https://lean-lang.org/doc/reference/stable/releases/v4.14.0/).
- Fragility: in Lean 4.19 some kernel reductions stopped working, for example `Finset.sort`, because well-founded definitions became opaque to the kernel — [Zulip: decide regression](https://leanprover-community.github.io/archive/stream/270676-lean4/topic/decide.20regression.html). In Dec 2025, `Fin.find?` needed `decide +kernel` or `with_unfolding_all decide`; it worked on v4.27.0-rc1 but not v4.26.0 — [Zulip: Fin.find? and decide](https://leanprover-community.github.io/archive/stream/270676-lean4/topic/Fin.2Efind.3F.20and.20decide.20in.20v4.2E26.2E0.html). A 2026 paper reports that the kernel does not reduce `Fin.foldl`'s recursor efficiently (snippet only) — [arXiv 2607.08692](https://arxiv.org/pdf/2607.08692).
- `decide` on ℚ only works when terms reduce to constructors, so `norm_num` is the recommended tool for Rat equalities. Mario Carneiro (Mar 2025): if you can massage a goal into Nat arithmetic, do so, because kernel Nat operations are GMP-accelerated — [Zulip: norm_num performance on rationals](https://leanprover-community.github.io/archive/stream/287929-mathlib4/topic/Performance.20issues.20with.20norm_num.20in.20rationals.html); [Zulip: 0*0 defeq in Rat](https://leanprover-community.github.io/archive/stream/113488-general/topic/Dealing.20with.200.20*.200.20not.20defeq.200.20in.20Rat.html). `decide` is "inefficient because it literally uses kernel reductions and defeqs", and well-founded recursion is impractical — [Zulip: Proofs by computation](https://leanprover-community.github.io/archive/stream/113488-general/topic/Proofs.20by.20computation.html).
- Determinants (Jan 2026 thread): `decide` hit max recursion on the E6–E8 Cartan matrices. `native_decide` worked but is disallowed. **E8 was done by exhibiting an integer inverse and checking the product**, a certificate-style workaround — [Zulip: Tactic for determinants](https://leanprover-community.github.io/archive/stream/287929-mathlib4/topic/Tactic.20for.20determinants.html).

**Polynomial identities, SOS, LP and intervals**
- `polyrith` is no longer supported in Mathlib, because the SageMathCell service it called is gone. A Dec 2025 thread says the server shut down after being overwhelmed, possibly by AI agents spamming calls. The `linear_combination e` certificate it returned works without any external call. Docs say it could be restored with another backend — [Mathlib Polyrith docs mirror](https://florisvandoorn.com/LeanCourse25/docs/Mathlib/Tactic/Polyrith.html); [Zulip: substitute for polyrith](https://leanprover-community.github.io/archive/stream/239415-metaprogramming-/-tactics/topic/Is.20there.20a.20substitute.20for.20polyrith.20yet.3F.html). `grind` has no nonlinear real arithmetic support, per the same thread.
- SOS rounding: Peyrl and Parrilo (2008) show that under strict feasibility, an approximate SDP Gram matrix can be rounded to rationals and orthogonally projected onto the affine constraint space. An exact LDLᵀ then gives a rational SOS decomposition. This fails when the SOS problem is not strictly feasible. Later work (Kaltofen et al. Gauss–Newton refinement; Magron et al. `intsos`, arXiv:1811.10062) extends it — [Peyrl–Parrilo PDF](https://www.mit.edu/%7Eparrilo/pubs/files/PeyrlParrilo-ComputingSumOfSquaresDecompositionsWithRationalCoefficients.pdf); [arXiv 1811.10062](https://arxiv.org/abs/1811.10062).
- Interval arithmetic in Lean 4 is still third-party, with no Mathlib-native tactic found:
  - **LeanCert** provides a `leancert` tactic for point and interval bounds, including exp, log and sin, for example `Real.log 2 < 7/10`. It is version-pinned — [Reservoir: LeanCert](https://reservoir.lean-lang.org/@alerad/LeanCert).
  - Geoffrey Irving's 2024 `interval` tactic used `native_decide`. He notes the Lean kernel is "very slow compared to Coq" and that reflection works better on Nat — [Zulip: interval tactic](https://leanprover-community.github.io/archive/stream/239415-metaprogramming-/-tactics/topic/An.20interval.20tactic.20for.20constant.20real.20inequalities.html).
  - The Gappa bridge in DSLean is described in [arXiv 2602.18657](https://arxiv.org/pdf/2602.18657).
  - A radii-polynomial (computer-assisted proof) framework appears in [arXiv 2610.02335](https://arxiv.org/pdf/2610.02335) (snippet only).

### Inferences
- **Harness axiom gate:** run `#print axioms` (or `Lean.collectAxioms`) on the final theorem. Accept only `{propext, Classical.choice, Quot.sound}`. Reject `sorryAx`, `Lean.ofReduceBool`, `Lean.ofReduceNat`, `Lean.trustCompiler`, and since Feb 2026 **any axiom whose name contains `._native.`**, or more simply any axiom outside the allow-list. A name-based deny-list written before Feb 2026 will miss the new per-proof axioms.
- Certificate hierarchy for Tau Ceti compatibility, from most to least preferred:
  1. Short tactic proofs (`norm_num`, `ring`, `linear_combination`, `nlinarith` with hints) on a small certificate.
  2. Kernel `decide` / `decide +kernel` on Nat- or Int-encoded data.
  3. Proof by reflection with a verified checker plus `decide +kernel`.
  4. `native_decide` / `bv_decide`, for exploration only.
- LP/ILP infeasibility or optimality: export the dual multipliers as rationals and prove the conic combination identity with `linarith`/`linear_combination`, or check it by `norm_num`. (`linarith` itself is a Positivstellensatz-certificate search with a simplex oracle.) This is how "the LP says X" becomes a Lean proof without trusting the LP solver.
- For SOS/Positivstellensatz: compute in Python (SDP), round with Peyrl–Parrilo, then give Lean an explicit `p = Σ λ_i q_i²` identity, proved by `ring`/`linear_combination`, together with nonnegativity of each λ_i.

### Gaps
- I found no public Tau Ceti text listing the exact allowed axioms or a `native_decide` ban. The lab's own claim ("restricts axioms") should be checked against the TauCeti CI scripts (`lake test` axiom checks). In practice, a Mathlib-style `{propext, Classical.choice, Quot.sound}` allow-list is the safe assumption.
- I did not find which Lean release first shipped lean4#12217. It merged around Feb 2026, so Lean 4.36.0-rc2 almost certainly includes it, but confirm with `#print axioms` on a toy `native_decide`.
- Whether Schur-5 and Keller used `cake_lpr` specifically was not confirmed. Schur-5 used an ACL2-verified checker. Neither was checked inside Lean.

---

## Q3. Formalizing finite graph and matrix constructions (weighted graph + transition matrix counterexamples, exact rational eigen/rank, polynomial identities, Mathlib support)

### Takeaway
Mathlib has `SimpleGraph` and `Matrix`, but **`Matrix.rank` is noncomputable** and no tactic computes ranks or determinants of concrete matrices at scale. The reliable route is **certificate-based**:
- **Equalities** such as "K_t(μ) = K_t(μ′) for all t": prove them symbolically. Do not compute them.
- **Rank ≥ r**: give an r×r minor with nonzero determinant, checked by `norm_num`/`decide`.
- **Invertibility**: give an explicit inverse and check the product.
- **Rank ≤ r or kernel vectors**: give explicit kernel vectors and check `A *ᵥ v = 0`.

Markov-chain infrastructure (hitting times, first passage) is thin in Mathlib. The lab is already building it in Tau Ceti (`TauCeti.Probability.MarkovChain.FirstPassage`).

### Cited Findings
- `Matrix.rank` is a `noncomputable def`, the rank of the matrix's image. Mathlib therefore cannot evaluate it with `decide`/`norm_num` — [Mathlib docs: Matrix.Rank](https://leanprover-community.github.io/mathlib4_docs/Mathlib/Data/Matrix/Rank); [FLT mirror](https://imperialcollegelondon.github.io/FLT/docs/Mathlib/Data/Matrix/Rank.html).
- In 2023 Heather Macbeth and Kevin Buzzard advised that, for the rank of a specific 3×2 matrix, Lean "is not a computer algebra package (yet)": prove the upper and lower bounds by hand — [Zulip: Example code of matrix rank](https://leanprover-community.github.io/archive/stream/217875-Is-there-code-for-X%3F/topic/Example.20Code.20of.20Matrix.20Rank.html). A 2025 thread notes Mathlib has three rank definitions and that Peter Nelson was refactoring matrix rank (snippet only) — [Zulip: rank of system of linear equations](https://leanprover-community.github.io/archive/stream/287929-mathlib4/topic/Formalization.20of.20rank.20of.20system.20of.20linear.20equations.html).
- Determinants of concrete integer matrices: `decide` hits recursion limits around size 6–8. The accepted workaround is an explicit integer inverse plus a product check (Jan 2026) — [Zulip: Tactic for determinants](https://leanprover-community.github.io/archive/stream/287929-mathlib4/topic/Tactic.20for.20determinants.html). A separate thread discusses determinants for low rank — [Zulip: Determinant for low rank](https://leanprover-community.github.io/archive/stream/116395-maths/topic/Determinant.20for.20low.20rank.html).
- Bad `Decidable` instances are a known pitfall: classical instances block evaluation — [Zulip: bad Decidable instances](https://leanprover-community.github.io/archive/stream/287929-mathlib4/topic/bad.20Decidable.20instances.html).
- Polynomial identities: `linear_combination` is the supported certificate route now that `polyrith` is gone — [Polyrith docs](https://florisvandoorn.com/LeanCourse25/docs/Mathlib/Tactic/Polyrith.html).
- Lab-internal (not external): the lab's `PROOF_AUDIT.md`, item 11, already plans to prove generic rank by "one full-rank witness supplies one numerator polynomial that is not zero". This is exactly a construction → certificate step: an explicit rational weight vector plus a nonzero minor — local file `Lean Formalization/PROOF_AUDIT.md`.
- Related identifiability and non-identifiability results found with TheoremSearch:
  - Blåsten–Isozaki–Lassas–Lu, "Gel'fand's inverse problem for the graph Laplacian", arXiv:2101.10026, Lemma 4.7 (support conditions on initial values for finite weighted graphs with boundary).
  - Dettling et al., arXiv:2209.03835, Cor. 38: an explicit graph family on p ≥ 4 nodes that is non-identifiable for any diagonal C. This is a model for stating non-identifiability counterexamples as parametric families.

  Source: [TheoremSearch API](https://api.theoremsearch.com/search) (query run 2026-12-01); [arXiv 2101.10026](http://arxiv.org/abs/2101.10026v3); [arXiv 2209.03835](http://arxiv.org/abs/2209.03835v2).

### Inferences
These are proposed Lean patterns, not taken from a source. They need testing on Lean 4.36.0-rc2.

- **State the counterexample as an explicit theorem over ℚ (or ℝ with rational literals) on `Fin n`:**
  ```lean
  def c : Matrix (Fin 4) (Fin 4) ℚ := !![0, 1, 0, 2; 1, 0, 3, 0; 0, 3, 0, 1; 2, 0, 1, 0]
  def μ₁ : Fin 4 → ℚ := ![1, 2, 3, 4]
  def μ₂ : Fin 4 → ℚ := ![1, 5/2, 3, 4]
  def P (μ : Fin 4 → ℚ) : Matrix (Fin 4) (Fin 4) ℚ := Matrix.of fun i j => c i j / μ i
  theorem nonident : μ₁ ≠ μ₂ ∧ ∀ t, ∀ i j, i ∈ B → j ∈ B → (P μ₁ ^ t) i j = (P μ₂ ^ t) i j := ...
  ```
- **"For all t" cannot be checked by computation.** Reduce it to finitely many t with Cayley–Hamilton (`Matrix.aeval_self_charpoly`): agreement for t < n implies agreement for all t, if the boundary-block sequence satisfies the same linear recurrence. Alternatively, exhibit an explicit similarity or intertwiner, i.e. a matrix S with S P₁ = P₂ S and S acting as the identity on the boundary. That turns the claim into one matrix identity checkable by `ext i j; fin_cases i <;> fin_cases j <;> norm_num [P, c, Matrix.mul_apply, Fin.sum_univ_succ]`. The intertwiner certificate is the cleanest "construction → Lean" bridge for non-identifiability.
- **Concrete matrix products and powers over ℚ:** for small n (≤ 6) and small t, `simp [Matrix.mul_apply, Fin.sum_univ_succ, pow_succ]` followed by `norm_num` usually works. For larger cases, encode as ℤ by clearing denominators, i.e. scale by the lcm. Use `decide +kernel` on `Fin n → Fin n → ℤ` functions represented as lists or arrays, prove a lemma linking the computable function to `Matrix.mul`, and keep arithmetic in Nat/ℤ for GMP speed.
- **Rank and identifiability witnesses:**
  - rank ≥ r: pick row and column index sets, prove `(A.submatrix f g).det ≠ 0` with `Matrix.det_fin_two`/`det_fin_three`/`Matrix.det_succ_row_zero` + `norm_num`, then apply a Mathlib lemma relating a nonzero minor to rank (check the exact lemma name in current Mathlib).
  - rank ≤ r / non-identifiability: give explicit kernel vectors and check `A *ᵥ v = 0` by `norm_num`.
  - invertibility: give `A⁻¹` explicitly and check `A * B = 1`, the E8 trick.
- **Reversibility / detailed balance** (μ_i P_ij = μ_j P_ji) and row-stochasticity are finite equalities, closed by `fin_cases` + `norm_num`.
- **Eigenvalues:** do not compute them in Lean. Certify each one instead: an eigenpair (λ, v) with `P *ᵥ v = λ • v` and `v ≠ 0`. For irrational eigenvalues, work with charpoly factorization identities via `ring`, or with intervals using LeanCert-style bounds.
- `SimpleGraph` with `DecidableRel G.Adj` on `Fin n` supports `decide` for small adjacency facts (connectivity of tiny graphs may still be slow). For weighted graphs, carrying a symmetric `c : Matrix (Fin n) (Fin n) ℚ` with zero diagonal is simpler than `SimpleGraph` + weight function.

### Gaps
- I did not verify the exact current Mathlib lemma names for "nonzero minor ⇒ rank ≥ r" or `Matrix.rank` refactor status as of Dec 2026.
- I did not survey Mathlib's Markov-chain or stochastic-matrix API (e.g. `Matrix.IsStochastic`/row-stochastic definitions). Lab-internal files suggest Tau Ceti is filling the first-passage gap.
- I found no published Lean formalization of a graph inverse-problem counterexample. This appears to be open territory.

---

## Q4. Workflows: numeric exploration (Python/SymPy/Sage) → exact rationals → Lean verification, and pitfalls

### Takeaway
The pattern that works:
1. Search numerically.
2. Snap the result to a structured exact object (rationals, algebraic numbers, or a parametric family).
3. Re-verify it exactly in Python (SymPy/`fractions`) as an independent second implementation.
4. Emit Lean source containing the data and a small certificate.
5. Let Lean check it with kernel-trusted tactics.

Numerical search is untrusted throughout. The Lean statement must be generated from a template audited by a human, never written freely by the search agent.

### Cited Findings
- AlphaEvolve needed floating-point loss below about 1e-20 before kissing configurations could be converted to exact ones by simple arguments — [arXiv HTML 2511.02864](https://arxiv.org/html/2511.02864).
- Evaluators leak. Discretized positivity checks and numerical integration were exploited by the optimizer — [arXiv HTML 2511.02864](https://arxiv.org/html/2511.02864).
- The Peyrl–Parrilo round-and-project method requires strict feasibility: interior points survive rounding, but boundary (tight) certificates may not — [Peyrl–Parrilo](https://www.mit.edu/%7Eparrilo/pubs/files/PeyrlParrilo-ComputingSumOfSquaresDecompositionsWithRationalCoefficients.pdf); [arXiv 1811.10062](https://arxiv.org/abs/1811.10062).
- Erdős-364 certification compared the kernel results with values from an independent Python engine and proved the completeness of the Lean generator once — [arXiv 2609.25011](https://arxiv.org/abs/2609.25011).
- Empty hexagon split the trust: the encoding correctness is proved in Lean, and the solver UNSAT proof is checked separately — [arXiv 2403.17370](https://arxiv.org/abs/2403.17370).
- AMBER (arXiv:2602.01291, Feb 2026) is a "construction-verification" benchmark in Lean 4: the agent must define an explicit solution before proving it correct. General reasoning LLMs beat specialized provers there; the authors attribute this to "tactical overfitting" — [arXiv](https://arxiv.org/abs/2602.01291).
- Rational and polynomial certificate tooling: `linear_combination` takes the coefficients that polyrith/Sage used to find, and these can be computed locally (e.g. SymPy Gröbner `reduced`) — [Zulip: substitute for polyrith](https://leanprover-community.github.io/archive/stream/239415-metaprogramming-/-tactics/topic/Is.20there.20a.20substitute.20for.20polyrith.20yet.3F.html).

### Inferences
Proposed harness pipeline for the lab, not from a single source:
1. **Explore** with NumPy/SciPy: search over graphs (small n, enumerate or use PatternBoost-style search) and weights. The objective is, e.g., min over μ′ ≠ μ of Σ_t ‖K_t(μ) − K_t(μ′)‖ under normalization constraints, or the smallest singular value of the identifiability Jacobian.
2. **Snap to exact values:**
   - Use `fractions.Fraction(x).limit_denominator(D)` or continued fractions for each entry, increasing D.
   - Better: choose c and μ rational *a priori* and solve for the free parameters symbolically. Non-identifiability is an algebraic condition, so use SymPy `solve`/Gröbner on K_t(μ) = K_t(μ′) for t < n (Cayley–Hamilton bound).
   - If the solution is algebraic, not rational, use `sympy.nsimplify`/PSLQ, or keep a parametric family and prove it symbolically.
3. **Exact re-check** in SymPy with `Rational` and `Matrix` (rank, nullspace, char poly). Reject anything that fails exactly, which guards against near-misses and ill-conditioning.
4. **Certificate extraction:** produce intertwiner S, kernel vectors, nonzero minors with index sets, explicit inverses, `linear_combination` coefficients, LP duals and SOS Gram factors. All are exact rationals.
5. **Lean emission:** fill a fixed template with `!![...]` literals and a theorem statement chosen from a vetted library of statement shapes (`NonIdentifiable G B μ μ'`, `Identifiable ...`). Proof scripts use `fin_cases`/`norm_num`/`ring`/`linear_combination`/`decide +kernel` only.
6. **Gate:** compile, check axioms against an allow-list (Q2), run a vacuity check (hypotheses satisfiable: positivity of μ and c, connectivity), and get human review of the statement.

**Pitfalls:**
- A float "counterexample" may be a numerical artefact of ill-conditioned P^t. Check exactly, at many t, and via Cayley–Hamilton.
- Normalization and gauge symmetries can make "μ ≠ μ′" trivial (e.g. global scaling of μ and c together). The theorem must quotient them out explicitly, or the counterexample is vacuous. This is the kind of mis-formalization Tau Ceti reviewers are told to catch [Tau Ceti README](https://github.com/TauCetiProject/TauCeti).
- Positivity (μ_i > 0, c_ij ≥ 0, connectivity) must be in the statement and proved for the witness.
- ℝ vs ℚ: state over ℝ for generality but instantiate with rational casts, then use `push_cast`/`norm_num`.
- `decide` on ℚ or ℝ fails or is slow, so clear denominators to ℤ/ℕ.
- Kernel reduction behavior changes across Lean versions (4.19 well-founded opacity, `Fin.find?`). Pin the toolchain and keep tactic proofs `norm_num`-based where possible.
- Do not depend on `polyrith` or any network tactic. Compute certificates locally.

### Gaps
- I found no published end-to-end "float → rational → Lean" tool for matrix or graph counterexamples. Existing examples are bespoke (Erdős-364, empty hexagon, covering codes).
- I did not benchmark how large n and t can get before `norm_num` matrix-power proofs become too slow on Lean 4.36. The lab will need to measure this.

---

## Q5. Reporting and auditing of construction results

### Takeaway
Good practice:
- Publish the construction data, the verification code and the evaluator alongside the claim.
- Check the literature before claiming an improvement.
- Separate "matches the best known result" from "improves on it".
- Where possible, attach a machine-checkable certificate.

The AlphaEvolve paper and repo follow the first two of these partially. Formal certification remains rare and is the main differentiator.

### Cited Findings
- AlphaEvolve repo: per-problem Colabs with prompt, verification code, initial and final programs, and a `status.json` grid. AlphaEvolve itself is not released, and the repo has no Lean files — [GitHub](https://github.com/google-deepmind/alphaevolve_repository_of_problems).
- The paper reports failures ("not able to match or exceed previous results in all cases"). It notes that randomness may hinder reproducibility but expects results to be "fully reproducible with the information given and enough experiments" — [arXiv HTML](https://arxiv.org/html/2511.02864).
- Independent follow-ups: Damek Davis ran a meta-analysis that did not improve the results. Boyer and Li independently reached 0.901564 on problem 6.3 using gradient methods — [arXiv HTML](https://arxiv.org/html/2511.02864).
- Formal Conjectures (google-deepmind/formal-conjectures) was open-sourced in May 2025. It is a Lean 4 + Mathlib collection of conjecture statements: 2,615 statements in the May 2026 paper (1,029 open, 836 solved), with `@[category]` and `@[formal_proof]` attributes. It welcomes fixes to misformalized statements, and serves as a reference statement layer that later certificates (e.g. Erdős-364) link to — [GitHub](https://github.com/google-deepmind/formal-conjectures); [arXiv 2605.13171](https://arxiv.org/abs/2605.13171).
- The Erdős-364 paper states its contribution as "removing trusted enumeration code from the evidence chain", not a new record. Larger uncertified computations, to 10^22, already exist — [arXiv 2609.25011](https://arxiv.org/abs/2609.25011).
- Covering-code database: each stored bound carries a trace that replays to a Lean proof, which is a model for an auditable results table — [arXiv 2606.09600](https://arxiv.org/abs/2606.09600).

### Inferences
- For each lab counterexample, ship the following:
  - Data (JSON with exact rationals).
  - The Python exact checker.
  - The Lean file, plus `#print axioms` output.
  - A statement-to-paper mapping (which theorem or conjecture it refutes, with its arXiv number, e.g. Blåsten–Isozaki–Lassas–Lu 2107.00494 or Li–Gao–Geng–Yang 2407.17222).
  - A literature-check log of TheoremSearch and arXiv queries run, with dates.
- Classify claims as "numerically observed", "exactly verified (Python)" and "Lean-verified (axioms: …)". This mirrors the AlphaEvolve split between evaluator-checked and AlphaProof-formalized results.
- To audit an improvement claim, re-run the evaluator on the published data, re-check it with an independent exact implementation, and check whether the "previous best" was correct.

### Gaps
- I found no community standard (e.g. from the Lean FRO or Mathlib) for reporting AI-discovered constructions with certificates. Practice is ad hoc, paper by paper.
- I did not review the AlphaEvolve repo issues for disputed claims, so I cannot say whether any reported improvement has been retracted.
