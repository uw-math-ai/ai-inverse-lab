# Hidden-q agent campaign report

Status: **succeeded**. Stop reason: `main_theorem_lean_verified`.

Iterations reserved: **20 / 20**. Model calls reported: **35**; conservatively charged: **44 / 60**.

Campaign deadline (UTC): `2026-12-07T06:04:24.385659+00:00`. No new iteration starts after the deadline.

Interrupted or uncertain attempts consume their reserved iteration and up to three call slots. A reservation is saved before external work, and resume retains the original cap.

## Mathematical outcome

The fixed main theorem has a fresh Lean verification receipt.

Previously available proofs rechecked at campaign start: **0**. New targets verified in this campaign: **6**.

Last proof recheck: `2026-12-07T04:21:55.153269+00:00`. Saved JSON flags and agent claims are not accepted as verification receipts.

## Workflow

1. Recheck retained candidate proofs and their dependencies with Lean.
2. Select one unproved target whose dependencies are verified.
3. Reserve an iteration; run CA or repair, local Lean checking, then SA and VA where the proof interface permits review.
4. Save native run evidence and recheck candidate certificates before crediting progress.
5. After three unsuccessful attempts, reset strategy once. After two more, block that target and try an independent ready target.

## Dependency status

| Target | Status | Dependencies | Proof origin |
| --- | --- | --- | --- |
| q-algorithm-moments | verified | none | newly verified |
| q-algorithm-reconstruction | verified | q-algorithm-moments | newly verified |
| q-algorithm-error-sum | verified | none | newly verified |
| q-algorithm-error | verified | q-algorithm-reconstruction, q-algorithm-error-sum | newly verified |
| q-algorithm-full | verified | q-algorithm-reconstruction | newly verified |
| q-algorithm-main | verified | q-algorithm-reconstruction, q-algorithm-error, q-algorithm-full | newly verified |

## Research question and supplied context

Given the implemented zero-forcing reconstruction, prove recovery of hidden q from exact first-hit observations, its finite-horizon squared-error bound, and full recovery with sufficient observations.

The known Python algorithm, its unchanged Lean definitions, and an assistant-developed foundational library are supplied. The agents must produce the six recovery/assembly proofs. This is proof construction with supplied lemmas, not discovery of a new algorithm or an independent rediscovery of the foundational mathematics.

Supplied foundational theorem declarations: **41**. These are provided context and are not counted as new agent proofs.

Recovery-target proof bodies and the completed reference solution are withheld from model prompts.


## Operational corrections

- 2026-12-07T00:52:01.976834+00:00: Fixed provider returning the old target catalog despite the configured recovery-only selection. The first interrupted reservation remains consumed; no cap or deadline reset.
- 2026-12-07T01:22:16.614590+00:00: Worker process was absent with iteration 3 still reserved. Resume keeps its consumed slot and original deadline. Removed unavailable theorem aliases from advertised language; shortened SA/VA reasoning and output allocation after SA output-cap failure. The mathematical contracts are unchanged.
- 2026-12-07T01:53:11.775490+00:00: Replaced regex tactic/term boundary detection with Lean parser validation for algorithm targets. Saved identical-proof rechecks separately and retained partial CA outputs. Reopened the moment target after host-validation failures; all consumed iterations and calls remain charged, and the original deadline and 20-iteration cap are unchanged.
- 2026-12-07T04:00:35.166022+00:00: Native parser utility validated on long saved proofs and adversarial nested tactics. Identical-proof rechecks show real syntax/type errors; retained error-bound candidate from iteration 9 verifies. UI displays these separately. Resuming the same campaign with all prior slots charged.
- 2026-12-07T04:04:24.385677+00:00: User requested keep going. Host parser repair consumed the wall-clock window; extended time only by two hours from this restart. Previous deadline 2026-12-07T03:51:07.363531+00:00. All 9 consumed slots and the hard 20-iteration/60-call limits remain unchanged.

## Post-run Lean audit

Checked at `2026-12-07T04:21:55.163478+00:00`. Additional targets verified: **0**. Model calls added: **0**; iteration slots added: **0**.

Fresh local Lean replay; no model calls, new proof text, or budget resets. Original iteration outcomes remain in the report.

Post-run validation can verify a retained candidate after an interface repair. The original iteration's recorded result is preserved in the table and evidence below.

## What this campaign established

- The agents produced a proof of the exact full recovery target, independently rechecked with all supplied and agent-proved prerequisites.
- Consumed 20/20 iteration slots; 35 reported model calls and 44 conservatively charged call slots.
- Freshly verified campaign targets: 6. Supplied foundational theorems: 41; these are not agent discoveries.
- Original in-cycle checker outcomes: failed: 9, no completed check: 4, rejected: 2, verified: 5.
- This evaluates proof construction for the supplied algorithm and exact-data zero-forcing assumptions. It does not establish Python-to-Lean execution equivalence or noisy-data stability.
- All three requested measures were observed: four failed-to-verified repair transitions, six accumulating verified campaign targets, and final assembly verified at iteration 20.
- The final CA proof has exactly the same normalized tactic body as the complete repair SA proposed at iteration 19 and Lean checked before iteration 20.
- Host-side validator repairs and restarts occurred, so this is one successful assisted campaign with supplied foundations, not evidence of universally reliable unattended proof discovery.

## Next mathematical steps

- Assess the agent-generated proof against the supplied-library provenance before making a claim of independent proof discovery.

## Verified proof exports

- [q-algorithm-error](checked-proofs/q-algorithm-error.lean)
- [q-algorithm-error-sum](checked-proofs/q-algorithm-error-sum.lean)
- [q-algorithm-full](checked-proofs/q-algorithm-full.lean)
- [q-algorithm-main](checked-proofs/q-algorithm-main.lean)
- [q-algorithm-moments](checked-proofs/q-algorithm-moments.lean)
- [q-algorithm-reconstruction](checked-proofs/q-algorithm-reconstruction.lean)


## All iterations

| Iteration | Target | Strategy | Run status | Lean at the time | Calls | New verified targets | Native evidence |
| ---: | --- | --- | --- | --- | ---: | --- | --- |
| 1 | q-midpoint-squared-error | initial | interrupted | not recorded | unknown | none | none |
| 2 | q-algorithm-moments | initial | failed | failed | 2 | none | [run](attempts/20261207T005203-multi-bcc0351a39/report.md) |
| 3 | q-algorithm-moments | repair | interrupted | not recorded | unknown | none | none |
| 4 | q-algorithm-moments | repair | failed | not recorded | 1 | none | [run](attempts/20261207T012256-multi-58f3919ddb/report.md) |
| 5 | q-algorithm-moments | reset | completed | rejected | 1 | none | [run](attempts/20261207T012728-multi-e3c6d5767f/report.md) |
| 6 | q-algorithm-moments | repair | completed | rejected | 1 | none | [run](attempts/20261207T013344-multi-e281daa6b5/report.md) |
| 7 | q-algorithm-error-sum | initial | completed | failed | 3 | none | [run](attempts/20261207T014019-multi-02eb929e1b/report.md) |
| 8 | q-algorithm-error-sum | repair | completed | failed | 3 | none | [run](attempts/20261207T014608-multi-5027eee04c/report.md) |
| 9 | q-algorithm-error-sum | repair | interrupted | not recorded | unknown | none | [run](attempts/20261207T014941-multi-602a59f5c7/report.md) |
| 10 | q-algorithm-moments | reset | completed | failed | 3 | none | [run](attempts/20261207T040505-multi-790411e93b/report.md) |
| 11 | q-algorithm-moments | repair | completed | verified | 3 | q-algorithm-moments | [run](attempts/20261207T040805-multi-f574723df3/report.md) |
| 12 | q-algorithm-reconstruction | initial | completed | verified | 3 | q-algorithm-reconstruction | [run](attempts/20261207T040933-multi-54865a1d7b/report.md) |
| 13 | q-algorithm-error | initial | failed | verified | 2 | q-algorithm-error | [run](attempts/20261207T041301-multi-01aeccf0c6/report.md) |
| 14 | q-algorithm-full | initial | completed | failed | 1 | none | [run](attempts/20261207T041521-multi-db96890e46/report.md) |
| 15 | q-algorithm-full | repair | completed | failed | 1 | none | [run](attempts/20261207T041554-multi-e1f3755632/report.md) |
| 16 | q-algorithm-full | repair | completed | failed | 1 | none | [run](attempts/20261207T041619-multi-9b2f75ef57/report.md) |
| 17 | q-algorithm-full | reset | completed | failed | 1 | none | [run](attempts/20261207T041645-multi-b324290e46/report.md) |
| 18 | q-algorithm-full | repair | completed | verified | 3 | q-algorithm-full | [run](attempts/20261207T041728-multi-95963f57fb/report.md) |
| 19 | q-algorithm-main | initial | completed | failed | 3 | none | [run](attempts/20261207T041838-multi-36a2207788/report.md) |
| 20 | q-algorithm-main | repair | completed | verified | 3 | q-algorithm-main | [run](attempts/20261207T042031-multi-d0a95cb872/report.md) |

## Representative iterations

### Iteration 1: q-midpoint-squared-error

Strategy: **initial**. Roles recorded: none yet.

Process ended after reservation; calls may have occurred.

[Saved request](attempts/001.request.json)

No native summary is available for this reservation; it is not counted as a completed proof.

### Iteration 5: q-algorithm-moments

Strategy: **reset**. Roles recorded: Repair.

No formal proof has been verified.

[Saved request](attempts/005.request.json) · [Saved result](attempts/005.result.json)

**Exact formal target:** `MathAILab.RecoveredMomentInvariantGoal`.

[Native workflow report](attempts/20261207T012728-multi-e3c6d5767f/report.md) · [Native summary](attempts/20261207T012728-multi-e3c6d5767f/summary.json) · [repair-memory.json](attempts/20261207T012728-multi-e3c6d5767f/repair-memory.json) · [revision-evidence.json](attempts/20261207T012728-multi-e3c6d5767f/revision-evidence.json) · [repair-state.json](attempts/20261207T012728-multi-e3c6d5767f/repair-state.json)

**Repair lineage:** previous campaign iteration 2; normalized proof changed: `True`. Text changes alone do not certify progress.

**Repair proposal:** MathAILab.RecoveredMomentInvariantGoal, i.e. for any finite kernel built from symmetric weights w and potential q, the recoveredState constructed from exact first‑hit data on a zero‑forcing base B satisfies: (i) every base vertex is in the recovered vertex list, (ii) the recovered moment table satisfies the occupancy MomentInvariant up to the remaining horizon 2*T-1 - 2*(forces.take (T-1)).length, and (iii) at every recovered vertex the time‑1 diagonal entry equals capacity w x - q x.

Fix arbitrary N, K, [Lean.Grind.Field K], w, q, B, data, T, and forces satisfying the hypotheses of RecoveredMomentInvariantGoal.

1. **Boundary moments on B.** Consider the killed kernel P := kernel w q and horizon H := 2*T-1. The data hypothesis states that for all n with 1 ≤ n ≤ H and all x,y ∈ B we have
$$\text{data } n\,x\,y = \text{firstHit }(\text{kernel }w q)\,n\,x\,y.$$
Instantiating the supplied renewal lemma boundary_renewal with P, B, data and H gives
$$\text{MomentInvariant }(\text{kernel }w q)\,B\,(\text{boundaryMoment }B\,(\text{truncateData }B\,H\,\text{data}))\,H.$$
Thus the boundaryMoment table built from the truncated data agrees with the occupancy moments of P on B×B up to time H.

2. **Forcing prefix and horizon budget.** From validForcing w B forces and the lemma forcing_prefix we obtain that forces.take (T-1) is a ForcingPrefix w B (forces.take (T-1)). From the horizon_budget lemma applied to the list forces and T we obtain two inequalities:
- a bound ensuring … [excerpt]

Submitted Lean excerpt (the source links contain the complete proof):

```lean
intro N K instK w q B data T forces hBnodup hsym hvalid hT hdata

have hboundary :
    MomentInvariant (kernel w q) B
      (boundaryMoment B (truncateData B (2*T-1) data)) (2*T-1) := by
  refine MathAILab.HiddenQProof.boundary_renewal (kernel w q) B data (2*T-1) ?_
  intro n hn1 hnH x hx y hy
  exact hdata n hn1 hnH x hx y hy

have hprefix : ForcingPrefix w B (forces.take (T-1)) := by
  simpa using (MathAILab.HiddenQProof.forcing_prefix w B forces (T-1) hvalid)

have hbudget :=
  MathAILab.HiddenQProof.horizon_budget (Fin N × Fin N) forces T hT
have hHle :
    2 * (forces.take (T-1)).length ≤ 2*T - 1 := by
  have hineq :
      2 * (forces.take (T-1)).length + 1 ≤ 2*T - 1 := hbudget.1
  omega
have hHpos :
```

**Actual Lean result at this iteration:** `rejected`. No formal proof has been verified.

**First actionable diagnostic:** A newly bound local name cannot introduce a new tactic. Use the documented tactic language.

**SA:** no completed assessment; consult the recorded roles and execution status above.

**VA:** no completed decision was recorded.

**Next attempt on this target:** iteration 6 (repair).

Recorded feedback delivered to that attempt: A newly bound local name cannot introduce a new tactic. Use the documented tactic language.

### Iteration 10: q-algorithm-moments

Strategy: **reset**. Roles recorded: Repair, SA, VA.

Formal proof attempt failed to check; this does not refute the mathematical statement.

[Saved request](attempts/010.request.json) · [Saved result](attempts/010.result.json)

**Exact formal target:** `MathAILab.RecoveredMomentInvariantGoal`.

[Native workflow report](attempts/20261207T040505-multi-790411e93b/report.md) · [Native summary](attempts/20261207T040505-multi-790411e93b/summary.json) · [proof.lean](attempts/20261207T040505-multi-790411e93b/proof.lean) · [repair-memory.json](attempts/20261207T040505-multi-790411e93b/repair-memory.json) · [revision-evidence.json](attempts/20261207T040505-multi-790411e93b/revision-evidence.json) · [repair-state.json](attempts/20261207T040505-multi-790411e93b/repair-state.json)

**Repair lineage:** previous campaign iteration 6; normalized proof changed: `True`. Text changes alone do not certify progress.

**Repair proposal:** MathAILab.RecoveredMomentInvariantGoal: for any N, K, symmetric weights w, potential q, nodup base set B, valid forcing list forces, and exact first-hit data on B×B up to time 2*T-1, the recoveredState has (i) B contained in its recovered vertex list, (ii) a MomentInvariant with respect to kernel w q up to the remaining horizon 2*T-1 - 2*(forces.take (T-1)).length, and (iii) the time‑1 diagonal at every recovered vertex equal to capacity w x - q x.

Fix arbitrary N, K, [Lean.Grind.Field K], w, q, B, data, T, forces satisfying the hypotheses.

Write P := kernel w q and H := 2*T-1. Define

- M₀ :≡ boundaryMoment B (truncateData B H data),
- forcesTake :≡ forces.take (T-1).

1. **Boundary renewal on B.**

By the data hypothesis, for every n with 1 ≤ n ≤ H and x,y ∈ B we have
$$\text{data } n\,x\,y = \text{firstHit }P\,n\,x\,y.$$
Instantiating the supplied lemma `boundary_renewal` with N, K, P := kernel w q, B, data, and H = 2*T-1 yields
$$\text{MomentInvariant }P\,B\,M₀\,H,$$
i.e. M₀ agrees with the occupancy moments of P on B×B up to time H.

2. **Forcing prefix and horizon budget.**

From `validForcing w B forces` and `forcing_prefix` we obtain that
$$\text{forcesTake} = \text{forces.take}(T-1)$$
is a `ForcingPrefix w B forcesTake`.

Applying `horizon_budget` to the list `forces` and T gives
$$2\,(\text{forcesTake.length}) + 1 \le 2T-1, \qquad
1 \le 2T-1 - 2\,(\text{forcesTake.length}).$$
Using basic arithmetic, this implies
$$2\,\ … [excerpt]

Submitted Lean excerpt (the source links contain the complete proof):

```lean
intro N K instK w q B data T forces hBnodup hsym hvalid hT hdata

change
  (∀ x, x ∈ B → x ∈ (recoveredState w B data T forces).1) ∧
    MomentInvariant (kernel w q)
      (recoveredState w B data T forces).1
      (recoveredState w B data T forces).2
      (2*T-1 - 2*(forces.take (T-1)).length) ∧
    (∀ x, x ∈ (recoveredState w B data T forces).1 →
      (recoveredState w B data T forces).2 1 x x = capacity w x - q x)

let M0 : Nat → Matrix N K :=
  boundaryMoment B (truncateData B (2*T-1) data)
let forcesTake : List (Fin N × Fin N) := forces.take (T-1)

have hboundary :
    MomentInvariant (kernel w q) B M0 (2*T-1) := by
  dsimp [M0]

  apply MathAILab.HiddenQProof.boundary_renewal
```

**Actual Lean result at this iteration:** `failed`. Formal proof attempt failed to check; this does not refute the mathematical statement.

**First actionable diagnostic:** Application type mismatch: The argument
  instK
has type
  Lean.Grind.Field K
but is expected to have type
  Matrix N K
in the application
  boundary_renewal N K instK

Failing step: N K instK (kernel w q) B data (2*T-1)

**SA assessment:** The Lean proof attempt for `MathAILab.RecoveredMomentInvariantGoal` is close in structure but fails at key applications of supplied lemmas because of argument-order mismatches. The high-level strategy (boundary renewal → forcing prefix + horizon budget → propagation invariant → diagonal from MomentInvariant at n = 1) aligns well with the specification and uses only allowed dependencies, but the current certificate does not elaborate.

The main formal issue is incorrect partial application of globally quantified lemmas (`boundary_renewal`, `forcing_prefix`, and then `propagation_invariant_of_step`) rather than a problem with the underlying mathematical argument. The goal and its assumptions are kept intact; there is no illicit use of extra premises or a hidden correctness assumption about reconstruction.

Because I cannot see the exact Lean types of the supplied theorems beyond the signat … [excerpt]

- boundary_renewal-application-order (fatal): The proof tries to apply the lemma `MathAILab.HiddenQProof.boundary_renewal` to obtain `MomentInvariant (kernel w q) B M0 (2*T-1)`, but the explicit arguments are passed in an order that does not match the theorem’s Pi-binders. The compiler reports:

"Application type mismatch: The argument
  kernel w q
has type
  Matrix N K
but is expected to have type
  Nat
in the application
  boundary_renewal … [excerpt]
- forcing_prefix-application-order (fatal): The proof also misapplies the lemma `MathAILab.HiddenQProof.forcing_prefix` when deriving that the truncated forcing list is a `ForcingPrefix`. The compiler reports:

"Application type mismatch: The argument
  w
has type
  Matrix N K
but is expected to have type
  Nat
in the application
  forcing_prefix w".

This indicates that the first explicit argument to `forcing_prefix` should be the size `N … [excerpt]

**VA prediction:** `not_verified`; agent advice is not certification.

Lean’s compiler output shows:

"Application type mismatch: The argument
  instK
has type
  Lean.Grind.Field K
but is expected to have type
  Matrix N K
in the application
  boundary_renewal N K instK".

This arises in the line:

```lean
apply MathAILab.HiddenQProof.boundary_renewal
  N K instK (kernel w q) B data (2*T-1)
```

So the explicit arguments do not match the Pi-binders of `boundary_renewal : BoundaryRenewalGoal`. An analogous issue previously occurred with `forcing_prefix`, though the current error log only flags `boundary_renewal`. Because this misapplication blocks the derivation of `hboundary : MomentInvariant (kernel w q) B M0 (2*T-1)`, all downstream uses of the propagation invariant and the final diagonal argument depend on a lemma that was never correctly instantiated. The … [excerpt]

Suggested next step: Repair the lemma instantiations to match their declared binder order and then re-run Lean.

Concretely:

1. Fix `boundary_renewal` application.
   From its Goal definition,
   ```lean
   BoundaryRenewalGoal : Prop :=
     ∀ (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K)
       (B : List (Fin N)) (data : Nat → Matrix N K) (H : Nat),
       (∀ n, 1 ≤ n → n ≤ H → ∀ x, x ∈ B → ∀ y, y ∈ B → data n x y = firstHit P n x y) →
       MomentInvariant P B (boundaryMoment B (truncateData B H data)) H
   ```
   the safe pattern is to *only* supply arguments up through `H`, leaving the last `∀ n … [excerpt]

**Next attempt on this target:** iteration 11 (repair).

Recorded feedback delivered to that attempt: Application type mismatch: The argument
  instK
has type
  Lean.Grind.Field K
but is expected to have type
  Matrix N K
in the application
  boundary_renewal N K instK

### Iteration 11: q-algorithm-moments

Strategy: **repair**. Roles recorded: Repair, SA, VA.

Lean verified the fixed formal target with only standard foundational axioms. Claims beyond that target and the prose/model interpretation require separate review.

[Saved request](attempts/011.request.json) · [Saved result](attempts/011.result.json)

**Exact formal target:** `MathAILab.RecoveredMomentInvariantGoal`.

[Native workflow report](attempts/20261207T040805-multi-f574723df3/report.md) · [Native summary](attempts/20261207T040805-multi-f574723df3/summary.json) · [proof.lean](attempts/20261207T040805-multi-f574723df3/proof.lean) · [verified-proof.lean](attempts/20261207T040805-multi-f574723df3/verified-proof.lean) · [repair-memory.json](attempts/20261207T040805-multi-f574723df3/repair-memory.json) · [revision-evidence.json](attempts/20261207T040805-multi-f574723df3/revision-evidence.json) · [repair-state.json](attempts/20261207T040805-multi-f574723df3/repair-state.json)

**Repair lineage:** previous campaign iteration 10; normalized proof changed: `True`. Text changes alone do not certify progress.

**Repair proposal:** MathAILab.RecoveredMomentInvariantGoal: for any N, K, symmetric weights w, potential q, nodup base set B, valid forcing list forces, and exact first-hit data on B×B up to time 2*T-1, the recoveredState has (i) B contained in its recovered vertex list, (ii) a MomentInvariant with respect to kernel w q up to the remaining horizon 2*T-1 - 2*(forces.take (T-1)).length, and (iii) the time‑1 diagonal at every recovered vertex equal to capacity w x - q x.

Fix arbitrary N, K, [Lean.Grind.Field K], w, q, B, data, T, forces satisfying the hypotheses of RecoveredMomentInvariantGoal.

Write P := kernel w q and H := 2*T-1. Define

- M₀ :≡ boundaryMoment B (truncateData B H data),
- forcesTake :≡ forces.take (T-1).

1. **Boundary renewal on B.**

By the data hypothesis, for every n with 1 ≤ n ≤ H and x,y ∈ B we have
$$data\,n\,x\,y = firstHit\,P\,n\,x\,y.$$
Instantiating the supplied lemma `boundary_renewal : BoundaryRenewalGoal` with
P := kernel w q, B, data, and H := 2*T-1, we obtain
$$MomentInvariant\,P\,B\,M₀\,H,$$
that is, M₀ agrees with the occupancy moments of P on B×B up to time H.

2. **Forcing prefix and horizon budget.**

From `validForcing w B forces` and the lemma `forcing_prefix : ForcingPrefixGoal`, applied with parameters N, K, w, B, forces and k := T-1, we obtain that
$$forcesTake = forces.take (T-1)$$
is a `ForcingPrefix w B forcesTake`.

Applying the horizon-budget lemma `horizon_budget : HorizonBudgetGoal` to the list `forc … [excerpt]

Submitted Lean excerpt (the source links contain the complete proof):

```lean
intro N K instK w q B data T forces hBnodup hsym hvalid hT hdata

change
  (∀ x, x ∈ B → x ∈ (recoveredState w B data T forces).1) ∧
    MomentInvariant (kernel w q)
      (recoveredState w B data T forces).1
      (recoveredState w B data T forces).2
      (2*T-1 - 2*(forces.take (T-1)).length) ∧
    (∀ x, x ∈ (recoveredState w B data T forces).1 →
      (recoveredState w B data T forces).2 1 x x = capacity w x - q x)

let M0 : Nat → Matrix N K :=
  boundaryMoment B (truncateData B (2*T-1) data)
let forcesTake : List (Fin N × Fin N) := forces.take (T-1)

have hboundary :
    MomentInvariant (kernel w q) B M0 (2*T-1) := by
  dsimp [M0]

  apply MathAILab.HiddenQProof.boundary_renewal
```

**Actual Lean result at this iteration:** `verified`. Lean verified the fixed formal target with only standard foundational axioms. Claims beyond that target and the prose/model interpretation require separate review.

**SA assessment:** Lean has now successfully verified the submitted proof of `MathAILab.RecoveredMomentInvariantGoal`. The final certificate matches the fixed formal statement and uses only the supplied definitions and previously rechecked lemmas. The high-level structure—boundary renewal to build a MomentInvariant on the base set, forcing-prefix plus horizon-budget to apply the propagation invariant, then using MomentInvariant at time 1 together with the diagonal of the kernel—aligns with the intended mathematical argument and the reconstruction specification. There are no remaining mismatches between the narrative plan and the formal goal that affect the Lean proof; earlier application-order issues for `boundary_renewal` and `forcing_prefix` have been resolved in the verified version. The target and its assumptions are preserved exactly; no hidden reconstruction-correctness premise is introduced in the p … [excerpt]


**VA prediction:** `verified`; agent advice is not certification.

- The proof compiles and is accepted by Lean 4 (v4.35.0) with no errors.
- The axiom audit reports only standard axioms (`propext`, `Classical.choice`, `Quot.sound`).
- The argument structure matches the intended plan:
  1. Apply `boundary_renewal` with `P := kernel w q` and the exact first-hit data to derive a `MomentInvariant` on B up to horizon `2*T-1`.
  2. Use `forcing_prefix` with `validForcing w B forces` and `k := T-1` to get a `ForcingPrefix` for `forces.take (T-1)`.
  3. Apply `horizon_budget` to obtain both the inequality `2 * (forces.take (T-1)).length ≤ 2*T-1` and the lower bound `1 ≤ 2*T-1 - 2*(forces.take (T-1)).length` needed for the propagation horizon and for evaluating at time 1.
  4. Combine `propagation_invariant_of_step` with `single_forcing_step` to obtain the `Propa … [excerpt]

Suggested next step: No further repair is needed for this target: the formal proof is already accepted. If you are extending the project, you can now safely use `MathAILab.RecoveredMomentInvariantGoal` (and its theorem name `MathAILab.AgentRecoveredMomentInvariant`) as a proven dependency in subsequent Lean developments, or proceed to verify the remaining recovery/error-bound goals that build on this invariant.

### Iteration 12: q-algorithm-reconstruction

Strategy: **initial**. Roles recorded: CA, SA, VA.

Lean verified the fixed formal target with only standard foundational axioms. Claims beyond that target and the prose/model interpretation require separate review.

[Saved request](attempts/012.request.json) · [Saved result](attempts/012.result.json)

**Exact formal target:** `MathAILab.RecoveredReconstructionGoal`.

[Native workflow report](attempts/20261207T040933-multi-54865a1d7b/report.md) · [Native summary](attempts/20261207T040933-multi-54865a1d7b/summary.json) · [proof.lean](attempts/20261207T040933-multi-54865a1d7b/proof.lean) · [verified-proof.lean](attempts/20261207T040933-multi-54865a1d7b/verified-proof.lean) · [repair-memory.json](attempts/20261207T040933-multi-54865a1d7b/repair-memory.json) · [revision-evidence.json](attempts/20261207T040933-multi-54865a1d7b/revision-evidence.json) · [repair-state.json](attempts/20261207T040933-multi-54865a1d7b/repair-state.json)

**CA proposal:** MathAILab.RecoveredReconstructionGoal: for any field kernel w, true hidden potential q, knownQ agreeing with q on B, valid forcing list forces, and exact first-hit data on B up to horizon 2*T-1, the implemented estimate equals q on every vertex in the recoveredState.

Fix N, K, w, q, knownQ, B, data, T, and forces satisfying the hypotheses of RecoveredReconstructionGoal. Let

  recovered := recoveredState w B data T forces.

By the checked result MathAILab.AgentRecoveredMomentInvariant and its specification RecoveredMomentInvariantGoal, instantiated with these parameters, we obtain three facts about recovered:

1. Every boundary vertex is in the recovered set:
   $$\forall x,\ x \in B \to x \in \text{recovered}.1.$$

2. Moment invariance of the recovered moment table with respect to the true kernel $P = \text{kernel}\;w\;q$ up to the remaining horizon (we will not use this part explicitly).

3. A diagonal identity at every recovered vertex:
   $$\forall x,\ x \in \text{recovered}.1 \to \text{recovered}.2\;1\;x\;x = \text{capacity}\;w\;x - q\,x.$$

Now fix an arbitrary vertex $x$ with $x \in \text{recovered}.1$. We must show
$$\text{estimate}\;w\;B\;\text{knownQ}\;\text{data}\;T\;\text{forces}\;x = q\,x.$$
By definition, the estimate at $x$ is
\[
\te … [excerpt]

Submitted Lean excerpt (the source links contain the complete proof):

```lean
intro N K _ w q knownQ B data T forces hBnodup hsym hvalid hT h_known hdata x hx


have hRecAll :
    (∀ x, x ∈ B → x ∈ (recoveredState w B data T forces).1) ∧
      MomentInvariant (kernel w q)
        (recoveredState w B data T forces).1
        (recoveredState w B data T forces).2
        (2*T-1 - 2*(forces.take (T-1)).length) ∧
      (∀ x, x ∈ (recoveredState w B data T forces).1 →
        (recoveredState w B data T forces).2 1 x x = capacity w x - q x) := by
  have h :=
    (MathAILab.AgentRecoveredMomentInvariant
      (N:=N) (K:=K) (w:=w) (q:=q)
      (B:=B) (data:=data) (T:=T) (forces:=forces)
      hBnodup hsym hvalid hT hdata)
  simpa [RecoveredMomentInvariantGoal] using h


have hDiagAll := And.right (And.right hRecAll)
```

**Actual Lean result at this iteration:** `verified`. Lean verified the fixed formal target with only standard foundational axioms. Claims beyond that target and the prose/model interpretation require separate review.

**SA assessment:** The submitted Lean proof of MathAILab.RecoveredReconstructionGoal is kernel-verified and aligns cleanly with the intended mathematical argument. It instantiates the previously checked dependency MathAILab.AgentRecoveredMomentInvariant (which supplies RecoveredMomentInvariantGoal) with the current parameters, extracts the diagonal identity for the recovered moment table at time 1, and then performs a case split on whether the vertex x lies in B. In the B-case, the estimate reduces to knownQ x, which equals q x by hypothesis. In the ¬B-case, the estimate reduces to capacity w x minus the recovered diagonal, and the recovered diagonal is rewritten via the invariant to capacity w x - q x, giving q x by simple field algebra. The proof respects all given hypotheses of RecoveredReconstructionGoal and does not rely on any stronger assumptions than those present in the formal statement. The only … [excerpt]


**VA prediction:** `verified`; agent advice is not certification.

The proof body matches the intended specification of RecoveredReconstructionGoal and has been accepted by the Lean 4 kernel under the repository-owned target. It:

1. Introduces all quantified variables and hypotheses of RecoveredReconstructionGoal.
2. Calls the supplied theorem MathAILab.AgentRecoveredMomentInvariant, which provides RecoveredMomentInvariantGoal for the same parameters (w, q, B, data, T, forces) under the given hypotheses.
3. From that result, extracts:
   - Coverage of B by the recovered state (not used in the final equality, but consistent),
   - A moment-invariance statement (unused here), and
   - The crucial diagonal identity for every x in the recovered state: recovered.2 1 x x = capacity w x − q x.
4. Fixes an arbitrary x in the recovered set and performs a case spl … [excerpt]

Suggested next step: No repair is needed for this target; it is already formally established. If you are continuing the campaign, the natural next step is to use this reconstruction lemma together with the already-verified error bound and coverage lemmas to assemble the full HiddenQRecoveryGoal, or to formalize additional supporting results (e.g., for noisy data or non-zero-forcing sets) as separate, weaker theorems.

### Iteration 13: q-algorithm-error

Strategy: **initial**. Roles recorded: CA, SA.

Lean verified the fixed formal target with only standard foundational axioms. Claims beyond that target and the prose/model interpretation require separate review. SA did not return a valid structured answer; see model_response event.

[Saved request](attempts/013.request.json) · [Saved result](attempts/013.result.json)

**Exact formal target:** `MathAILab.RecoveredErrorBoundGoal`.

[Native workflow report](attempts/20261207T041301-multi-01aeccf0c6/report.md) · [Native summary](attempts/20261207T041301-multi-01aeccf0c6/summary.json) · [proof.lean](attempts/20261207T041301-multi-01aeccf0c6/proof.lean) · [verified-proof.lean](attempts/20261207T041301-multi-01aeccf0c6/verified-proof.lean) · [repair-memory.json](attempts/20261207T041301-multi-01aeccf0c6/repair-memory.json) · [revision-evidence.json](attempts/20261207T041301-multi-01aeccf0c6/revision-evidence.json) · [repair-state.json](attempts/20261207T041301-multi-01aeccf0c6/repair-state.json)

The native review cycle did not complete; the retained checkpoint below records the local Lean check.

**CA proposal:** MathAILab.RecoveredErrorBoundGoal

Fix arbitrary parameters

- N : Nat, K : Type,
- field/order structure on K,
- w : Matrix N K,
- q knownQ : Fin N → K,
- B : List (Fin N), data : Nat → Matrix N K, T : Nat, forces : List (Fin N × Fin N),

satisfying the hypotheses of RecoveredErrorBoundGoal:

1. B.Nodup,
2. symmetry of w,
3. validForcing w B forces,
4. 1 ≤ T,
5. admissibility 0 ≤ q x ≤ capacity w x for all x,
6. knownQ agrees with q on B,
7. the data table agrees with firstHit (kernel w q) on times n with 1 ≤ n ≤ 2*T-1 and boundary vertices B.

Let

$$\text{recovered} := \text{recoveredState } w\ B\ data\ T\ forces,$$

and write C := recovered.1 for the recovered vertex set.

**Step 1: B is contained in the recovered set C.**

By the supplied lemma `recovered_contains`, for every x ∈ B we have

$$x ∈ (\text{recoveredState } w\ B\ data\ T\ forces).1.$$

By the definition of recovered, this is exactly x ∈ C, so we obtain

$$∀x,\; x ∈ B → x ∈ C.$$

Thus B ⊆ C.

**Step 2: estimate is correct on the recovered set C.**

We n … [excerpt]

Submitted Lean excerpt (the source links contain the complete proof):

```lean
intro N K instField instLE instLT instIsLin instLaw instOR
intro w q knownQ B data T forces
intro hBnodup hSym hValid hT hqBounds hKnown hData

let recovered := recoveredState w B data T forces

have hsubset : ∀ x, x ∈ B → x ∈ recovered.1 := by
  intro x hxB
  have hxIn : x ∈ (recoveredState w B data T forces).1 :=
    (MathAILab.HiddenQProof.recovered_contains w B data T forces) x hxB
  simpa [recovered] using hxIn

have hRec := MathAILab.AgentRecoveredReconstruction
  (N := N) (K := K) (w := w) (q := q) (knownQ := knownQ)
  (B := B) (data := data) (T := T) (forces := forces)
  hBnodup hSym hValid hT hKnown hData
have hqhat_on_C : ∀ x, x ∈ recovered.1 →
    estimate w B knownQ data T forces x = q x := by
  intro x hxC
  have hxC' : x ∈ (recoveredState w B data T forces).1 := by
```

**Actual Lean result at this iteration:** `verified`. Lean verified the fixed formal target with only standard foundational axioms. Claims beyond that target and the prose/model interpretation require separate review.

**Execution interruption:** SA did not return a valid structured answer; see model_response event.

**SA:** no completed assessment; consult the recorded roles and execution status above.

**VA:** no completed decision was recorded.

### Iteration 17: q-algorithm-full

Strategy: **reset**. Roles recorded: Repair.

Lean syntax check failed before tactic execution; no proof was verified.

[Saved request](attempts/017.request.json) · [Saved result](attempts/017.result.json)

**Exact formal target:** `MathAILab.FullRecoveryGoal`.

[Native workflow report](attempts/20261207T041645-multi-b324290e46/report.md) · [Native summary](attempts/20261207T041645-multi-b324290e46/summary.json) · [proof.lean](attempts/20261207T041645-multi-b324290e46/proof.lean) · [repair-memory.json](attempts/20261207T041645-multi-b324290e46/repair-memory.json) · [revision-evidence.json](attempts/20261207T041645-multi-b324290e46/revision-evidence.json) · [repair-state.json](attempts/20261207T041645-multi-b324290e46/repair-state.json)

**Repair lineage:** previous campaign iteration 16; normalized proof changed: `True`. Text changes alone do not certify progress.

**Repair proposal:** MathAILab.FullRecoveryGoal holds: under the stated hypotheses and if forces.length < T, the estimator recovers q at every vertex.

Fix arbitrary N, K, a field structure on K, w, q, knownQ, B, data, T and forces satisfying the assumptions of FullRecoveryGoal, and assume additionally that forces.length < T.

Let recovered := recoveredState w B data T forces and denote C := recovered.1, the list of recovered vertices.

1. By the checked lemma MathAILab.AgentRecoveredReconstruction instantiated with these parameters, the estimator is pointwise correct on C:

   ∀ x, x ∈ C → estimate w B knownQ data T forces x = q x.

   This uses only B.Nodup, symmetry of w, validForcing w B forces, 1 ≤ T, the agreement knownQ = q on B, and the exact first-hit data.

2. By the supplied coverage lemma MathAILab.HiddenQProof.recovered_coverage, using validForcing w B forces and the extra hypothesis forces.length < T, the recovered set covers all vertices:

   ∀ x, x ∈ C.

Now let x be an arbitrary vertex. From coverage (2) we have x ∈ C, and applying reconstruction correctness (1) at this x yields

  estimate w B knownQ data T forces x … [excerpt]

Submitted Lean excerpt (the source links contain the complete proof):

```lean
intro N K _ w q knownQ B data T forces hBnodup hsym hvalid hT hknownQ hdata hforces

  have hrec :=
    MathAILab.AgentRecoveredReconstruction
      N K w q knownQ B data T forces hBnodup hsym hvalid hT hknownQ hdata

  have hcov :=
    MathAILab.HiddenQProof.recovered_coverage
      w B data T forces hvalid hforces
  intro x
  have hx : x ∈ (recoveredState w B data T forces).1 := hcov x
  exact hrec x hx
```

**Actual Lean result at this iteration:** `failed`. Lean syntax check failed before tactic execution; no proof was verified.

**First actionable diagnostic:** expected end of input

Failing step: have hrec :=

**SA:** no completed assessment; consult the recorded roles and execution status above.

**VA:** no completed decision was recorded.

**Next attempt on this target:** iteration 18 (repair).

Recorded feedback delivered to that attempt: expected end of input

### Iteration 18: q-algorithm-full

Strategy: **repair**. Roles recorded: Repair, SA, VA.

Lean verified the fixed formal target with only standard foundational axioms. Claims beyond that target and the prose/model interpretation require separate review.

[Saved request](attempts/018.request.json) · [Saved result](attempts/018.result.json)

**Exact formal target:** `MathAILab.FullRecoveryGoal`.

[Native workflow report](attempts/20261207T041728-multi-95963f57fb/report.md) · [Native summary](attempts/20261207T041728-multi-95963f57fb/summary.json) · [proof.lean](attempts/20261207T041728-multi-95963f57fb/proof.lean) · [verified-proof.lean](attempts/20261207T041728-multi-95963f57fb/verified-proof.lean) · [repair-memory.json](attempts/20261207T041728-multi-95963f57fb/repair-memory.json) · [revision-evidence.json](attempts/20261207T041728-multi-95963f57fb/revision-evidence.json) · [repair-state.json](attempts/20261207T041728-multi-95963f57fb/repair-state.json)

**Repair lineage:** previous campaign iteration 17; normalized proof changed: `True`. Text changes alone do not certify progress.

**Repair proposal:** MathAILab.FullRecoveryGoal holds: under the stated hypotheses and if forces.length < T, the estimator recovers q at every vertex.

Fix arbitrary N, K, field structure on K, w, q, knownQ, B, data, T and forces satisfying the hypotheses of FullRecoveryGoal, and assume forces.length < T.

Let recovered := recoveredState w B data T forces and let C := recovered.1 be the list of vertices whose diagonal moments have been reconstructed by the algorithm.

By the checked lemma MathAILab.AgentRecoveredReconstruction instantiated with these parameters, we have pointwise correctness of the estimator on C:

  ∀ x, x ∈ C → estimate w B knownQ data T forces x = q x.

This uses only the nodup assumption on B, symmetry of w, validity of the forcing list, the horizon bound 1 ≤ T, agreement knownQ = q on B, and the exact first-hit data on B.

Next, by the supplied coverage lemma MathAILab.HiddenQProof.recovered_coverage, using validForcing w B forces and the extra hypothesis forces.length < T, the recovered set covers all vertices:

  ∀ x, x ∈ C.

Now let x be an arbitrary vertex. From coverage we obtain x ∈ C, and substituting this … [excerpt]

Submitted Lean excerpt (the source links contain the complete proof):

```lean
intro N K _inst w q knownQ B data T forces hBnodup hsym hvalid hT hknownQ hdata hforces x
have hRR :=
  MathAILab.AgentRecoveredReconstruction
    N K w q knownQ B data T forces hBnodup hsym hvalid hT hknownQ hdata
have hx : x ∈ (recoveredState w B data T forces).1 :=
  MathAILab.HiddenQProof.recovered_coverage
    w B data T forces hvalid hforces x
exact hRR x hx
```

**Actual Lean result at this iteration:** `verified`. Lean verified the fixed formal target with only standard foundational axioms. Claims beyond that target and the prose/model interpretation require separate review.

**SA assessment:** The submitted Lean proof establishes the formal target `MathAILab.FullRecoveryGoal` correctly.

Structure of the argument:
1. The proof introduces all quantified variables and hypotheses of `FullRecoveryGoal` and then an arbitrary vertex `x`.
2. It invokes the previously verified dependency `MathAILab.AgentRecoveredReconstruction` to obtain
   
   `hRR : ∀ x, x ∈ (recoveredState w B data T forces).1 → estimate w B knownQ data T forces x = q x`.
   
   This uses only the assumptions listed in `RecoveredReconstructionGoal`, which are precisely a subset of the hypotheses of `FullRecoveryGoal` and do not require the budget assumption `forces.length < T`.
3. It then uses the supplied lemma `MathAILab.HiddenQProof.recovered_coverage` with `hvalid` and the hypothesis `hforces : forces.length < T` to derive
   
   `hx : x ∈ (recoveredState w B data T forces).1`.
4. Finally, it applies `hRR` to ` … [excerpt]


**VA prediction:** `verified`; agent advice is not certification.

The proof script:

- Introduces all quantified variables and hypotheses of `FullRecoveryGoal`, and an arbitrary vertex `x`.
- Instantiates `MathAILab.AgentRecoveredReconstruction` with these parameters to obtain
  `hRR : ∀ x, x ∈ (recoveredState w B data T forces).1 → estimate w B knownQ data T forces x = q x`.
  This uses only the assumptions in `RecoveredReconstructionGoal`, which are a subset of the `FullRecoveryGoal` hypotheses and do not require `forces.length < T`.
- Uses `MathAILab.HiddenQProof.recovered_coverage` together with `validForcing w B forces` and `forces.length < T` to derive
  `hx : x ∈ (recoveredState w B data T forces).1`.
- Concludes with `exact hRR x hx`, showing `estimate w B knownQ data T forces x = q x` for arbitrary `x`.

Lean’s verification report confirms the t … [excerpt]

Suggested next step: No repair is needed for this goal: the formal statement `MathAILab.FullRecoveryGoal` is already proved. If you are extending the project, the next steps would be to:
- Integrate this lemma into any higher-level recovery theorems (e.g., `HiddenQRecoveryGoal`) as a component for the exact-recovery part.
- Use the combination of `RecoveredErrorBoundGoal` and `FullRecoveryGoal` to assemble full recovery-and-error guarantees, or verify any remaining obligations in the benchmark suite.

### Iteration 20: q-algorithm-main

Strategy: **repair**. Roles recorded: Repair, SA, VA.

Lean verified the fixed formal target with only standard foundational axioms. Claims beyond that target and the prose/model interpretation require separate review.

[Saved request](attempts/020.request.json) · [Saved result](attempts/020.result.json)

**Exact formal target:** `MathAILab.HiddenQRecoveryGoal`.

[Native workflow report](attempts/20261207T042031-multi-d0a95cb872/report.md) · [Native summary](attempts/20261207T042031-multi-d0a95cb872/summary.json) · [proof.lean](attempts/20261207T042031-multi-d0a95cb872/proof.lean) · [verified-proof.lean](attempts/20261207T042031-multi-d0a95cb872/verified-proof.lean) · [repair-memory.json](attempts/20261207T042031-multi-d0a95cb872/repair-memory.json) · [revision-evidence.json](attempts/20261207T042031-multi-d0a95cb872/revision-evidence.json) · [repair-state.json](attempts/20261207T042031-multi-d0a95cb872/repair-state.json)

**Repair lineage:** previous campaign iteration 19; normalized proof changed: `True`. Text changes alone do not certify progress.

**Repair proposal:** MathAILab.HiddenQRecoveryGoal holds: from the stated graph, potential, and data assumptions we obtain exact recovery on the recovered set, a finite-horizon squared-error bound on unrecovered coordinates, and full recovery when the forcing length is below T.

Fix arbitrary data as in the statement of HiddenQRecoveryGoal:

- N : Nat, K : Type, with the required field and order structure,
- w : Matrix N K,
- B : List (Fin N),
- q, knownQ : Fin N → K,
- data : Nat → Matrix N K,
- T : Nat,
- forces : List (Fin N × Fin N),

satisfying all listed hypotheses: B.Nodup, B ≠ [], the diagonal and symmetry assumptions on w, nonnegativity of w and capacity, admissibility of q, agreement of knownQ with q on B, validForcing w B forces, 1 ≤ T, and exact first-hit data on B up to horizon 2*T-1.

Introduce

- recovered := recoveredState w B data T forces,
- qhat := estimate w B knownQ data T forces.

The goal is

1. ∀ x, x ∈ recovered.1 → qhat x = q x,
2. squaredError B qhat q ≤ remainingBound w recovered.1,
3. forces.length < T → ∀ x, qhat x = q x.

Unfolding the two let-bindings, this is equivalent to the conjunction

1. ∀ x, x ∈ (recoveredState w B data T forces).1 →
      estimate w B knownQ data T forces x = q x,
2. squaredError B (estimate w B knownQ d … [excerpt]

Submitted Lean excerpt (the source links contain the complete proof):

```lean
intro N K _field _LE _LT _lin _law _ord w B q knownQ data T forces
intro hBnodup hBne hdiag hsym hw_nonneg hcap_nonneg hq_admiss hknownQ hvalid hT hdata


change
  (∀ x, x ∈ (recoveredState w B data T forces).1 →
        estimate w B knownQ data T forces x = q x) ∧
  squaredError B (estimate w B knownQ data T forces) q ≤
    remainingBound w (recoveredState w B data T forces).1 ∧
  (forces.length < T → ∀ x, estimate w B knownQ data T forces x = q x)

refine And.intro ?h1 ?hrest
·


  have h_recon :=
    (MathAILab.AgentRecoveredReconstruction
      (N := N) (K := K) (w := w) (q := q) (knownQ := knownQ)
      (B := B) (data := data) (T := T) (forces := forces)
      hBnodup hsym hvalid hT hknownQ hdata)
```

**Actual Lean result at this iteration:** `verified`. Lean verified the fixed formal target with only standard foundational axioms. Claims beyond that target and the prose/model interpretation require separate review.

**SA assessment:** Lean has verified the formal proof of `MathAILab.HiddenQRecoveryGoal` (target `q-algorithm-main`). The tactic script matches the quantified arguments of the goal, inlines the two `let` bindings via `change`, and then assembles the three required conjuncts exactly by instantiating the previously verified dependencies `MathAILab.AgentRecoveredReconstruction`, `MathAILab.AgentRecoveredErrorBound`, and `MathAILab.AgentFullRecovery`. There is no mismatch between the formal statement and the way these agents are applied: all their hypotheses are drawn directly from the assumptions of `HiddenQRecoveryGoal`, with some extra hypotheses in the main goal simply going unused. The kernel check reports success with only standard axioms, so the supporting theorem is formally established as stated. Narrative claims about recovery and error bounds beyond the precise Lean statement remain a separate revie … [excerpt]


**VA prediction:** `verified`; agent advice is not certification.

- The script begins by introducing all quantified variables and hypotheses of `HiddenQRecoveryGoal`.
- It uses `change` to rewrite the goal so that the `let`-bound names `recovered` and `qhat` are replaced explicitly with `recoveredState w B data T forces` and `estimate w B knownQ data T forces`.
- The goal then has the exact shape of a conjunction of three statements:
  1. Pointwise equality of `estimate` and `q` on the recovered set.
  2. A squared-error inequality comparing `estimate` and `q` against `remainingBound` over the recovered set.
  3. Full equality `estimate = q` everywhere under the additional condition `forces.length < T`.
- The proof constructs this conjunction with nested `And.intro`:
  * For (1), it applies `MathAILab.AgentRecoveredReconstruction`, whose statement `Recov … [excerpt]

Suggested next step: No repair is needed for the formal proof itself. If you are documenting or extending this work, the next useful step is to: (1) clearly relate each of the three agent theorems (reconstruction, error bound, full recovery) to the informal algorithm description, and (2) verify that any additional narrative claims—especially about numerical behaviour, noisy data, or non-zero-forcing sets—are either separately justified or explicitly marked as outside the scope of this formal theorem.

## Remaining work

All registered targets have been verified.
