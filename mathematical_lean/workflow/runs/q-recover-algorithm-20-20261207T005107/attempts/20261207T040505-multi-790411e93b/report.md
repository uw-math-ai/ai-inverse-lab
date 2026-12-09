# Mathematical research run

Run: `20261207T040505-multi-790411e93b`
Mode: **multi** · Backend: **openrouter**
Status: **completed** · Stop reason: iteration_limit

> Lean certification applies only to the fixed formal target. Agent prose and simulator evidence require separate review.

## Benchmark

Combine renewal, a valid forcing prefix, and the finite horizon. Establish the invariant for recoveredState from exact observed data, including the diagonal formula at every recovered vertex. No correct-reconstruction premise is allowed.

## Agent evaluation by iteration

Scores use separate proof and skeptic rubrics. Provisional findings are not established progress. Lean does not validate a skeptic's diagnosis.

| Iteration | Role | Score | Evidence | Change | Tokens | Seconds |
| --- | --- | ---: | --- | --- | ---: | ---: |
| 1 | Repair | 1 | provisional | baseline | 48707 | 103.348 |
| 1 | SA | 1 | provisional | baseline | 41763 | 48.978 |
| 1 | VA | unscored | provisional | baseline | 36270 | 14.352 |

## Iteration 1

### Claim

MathAILab.RecoveredMomentInvariantGoal: for any N, K, symmetric weights w, potential q, nodup base set B, valid forcing list forces, and exact first-hit data on B×B up to time 2*T-1, the recoveredState has (i) B contained in its recovered vertex list, (ii) a MomentInvariant with respect to kernel w q up to the remaining horizon 2*T-1 - 2*(forces.take (T-1)).length, and (iii) the time‑1 diagonal at every recovered vertex equal to capacity w x - q x.

### Assumptions

- Exactly the hypotheses in MathAILab.RecoveredMomentInvariantGoal: N, K, [Lean.Grind.Field K], w, q, B with B.Nodup, data, T, forces with validForcing w B forces, symmetry of w, 1 ≤ T, and data matching firstHit (kernel w q) on B×B for times 1,…,2*T-1.

### Proposed proof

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
$$2\,\text{forcesTake.length} \le 2T-1,$$
providing the budget condition required by the propagation invariant, and also
$$1 \le H' := 2T-1 - 2\,(\text{forces.take}(T-1)).\text{length}.$$

3. **Propagation invariant.**

From `single_forcing_step` and `propagation_invariant_of_step` we obtain the general propagation invariant. Instantiating it with our parameters N, K, w, q, C := B, M := M₀, horizon H, and forcing prefix forcesTake, and using the hypotheses (B.Nodup, symmetry of w, ForcingPrefix, budget inequality, and the MomentInvariant from step 1), we get

- result.1.Nodup, where result := propagate w B M₀ forcesTake,
- ∀ x ∈ B, x ∈ result.1, and
- $$\text{MomentInvariant }P\,\text{result.1}\,\text{result.2}\,(H - 2\,\text{forcesTake.length}).$$

By the definition of `recoveredState`,
$$\text{recoveredState }w B \text{ data } T \text{ forces} =
  \text{propagate }w B M₀ \text{ forcesTake},$$
so this yields
$$\text{MomentInvariant }P\,(\text{recoveredState }w B \text{data} T \text{forces}).1
  (\text{recoveredState }w B \text{data} T \text{forces}).2
  (2T-1 - 2\,(\text{forcesTake.length})).$$
Rewriting forcesTake as forces.take (T-1) gives precisely the desired MomentInvariant horizon.

4. **Base containment.**

Independently, the lemma `recovered_contains` says that for all x ∈ B,
$$x ∈ (\text{recoveredState }w B \text{data} T \text{forces}).1.$$
This is exactly the first conjunct of RecoveredMomentInvariantGoal.

5. **Diagonal formula at recovered vertices.**

Let R := recoveredState w B data T forces and H' as above. From step 3 we have
$$\text{MomentInvariant }P\,R.1\,R.2\,H'.$$
Since 1 ≤ H', we may apply the MomentInvariant at n = 1. For any x with x ∈ R.1, setting y := x gives
$$R.2\,1\,x\,x = \text{occupancyMoment }P\,1\,x\,x.$$
The lemma `occupancy_one` identifies the one‑step occupancy moment with the kernel:
$$\text{occupancyMoment }P\,1\,x\,x = P\,x\,x.$$
By the definition of `kernel`, its diagonal is
$$P\,x\,x = \text{capacity }w\,x - q\,x.$$
Combining these equalities, for every recovered vertex x ∈ R.1 we obtain
$$R.2\,1\,x\,x = \text{capacity }w\,x - q\,x,$$
which is the third conjunct of RecoveredMomentInvariantGoal.

6. **Conclusion.**

Putting together:

- base containment from `recovered_contains`,
- the propagated MomentInvariant from the boundary renewal and propagation invariant lemmas, and
- the diagonal identity from MomentInvariant at time 1 and the kernel definition,

we obtain exactly the three required conjuncts for
$$\text{result} := \text{recoveredState }w B \text{data} T \text{forces}.$$

### Lean proof body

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
    N K instK (kernel w q) B data (2*T-1)
  intro n hn1 hnH x hx y hy
  exact hdata n hn1 hnH x hx y hy

have hprefix : ForcingPrefix w B forcesTake := by
  dsimp [forcesTake]
  have h' :=
    MathAILab.HiddenQProof.forcing_prefix
      N K instK w B forces (T-1) hvalid
  simpa using h'

have hbudget :=
  MathAILab.HiddenQProof.horizon_budget (Fin N × Fin N) forces T hT
have hHle : 2 * forcesTake.length ≤ 2*T - 1 := by

  have hb1 : 2 * forcesTake.length + 1 ≤ 2*T - 1 := by
    simpa [forcesTake] using hbudget.1
  have h0 : 2 * forcesTake.length ≤ 2 * forcesTake.length + 1 := by
    omega
  exact Nat.le_trans h0 hb1
have hHpos :
    1 ≤ 2*T - 1 - 2 * (forces.take (T-1)).length := by
  simpa [forcesTake] using hbudget.2

have hprop_goal :=
  MathAILab.HiddenQProof.propagation_invariant_of_step
    MathAILab.HiddenQProof.single_forcing_step
have hprop :=
  hprop_goal N K instK w q B M0 (2*T-1) forcesTake
    hBnodup hsym hprefix hHle hboundary

have hMI_prop :
    MomentInvariant (kernel w q)
      (propagate w B M0 forcesTake).1
      (propagate w B M0 forcesTake).2
      (2*T-1 - 2 * forcesTake.length) := by
  have htrip :
      (propagate w B M0 forcesTake).1.Nodup ∧
      (∀ x, x ∈ B → x ∈ (propagate w B M0 forcesTake).1) ∧
      MomentInvariant (kernel w q)
        (propagate w B M0 forcesTake).1
        (propagate w B M0 forcesTake).2
        (2*T-1 - 2 * forcesTake.length) := by
    simpa using hprop
  exact (And.right htrip).2

have hMI_rec_aux :
    MomentInvariant (kernel w q)
      (recoveredState w B data T forces).1
      (recoveredState w B data T forces).2
      (2*T-1 - 2 * forcesTake.length) := by
  simpa [recoveredState, M0, forcesTake] using hMI_prop
have hMI_rec :
    MomentInvariant (kernel w q)
      (recoveredState w B data T forces).1
      (recoveredState w B data T forces).2
      (2*T-1 - 2 * (forces.take (T-1)).length) := by
  simpa [forcesTake] using hMI_rec_aux

have hBase : ∀ x, x ∈ B →
    x ∈ (recoveredState w B data T forces).1 := by
  exact MathAILab.HiddenQProof.recovered_contains w B data T forces

have hDiag : ∀ x,
    x ∈ (recoveredState w B data T forces).1 →
    (recoveredState w B data T forces).2 1 x x =
      capacity w x - q x := by
  intro x hx

  have hMoment :
      (recoveredState w B data T forces).2 1 x x =
        occupancyMoment (kernel w q) 1 x x := by
    exact hMI_rec 1 hHpos x hx x hx

  have hOcc :
      occupancyMoment (kernel w q) 1 x x =
        kernel w q x x :=
    MathAILab.HiddenQProof.occupancy_one (kernel w q) x x

  have hKernelDiag :
      kernel w q x x = capacity w x - q x := by
    simp [kernel]
  calc
    (recoveredState w B data T forces).2 1 x x
        = occupancyMoment (kernel w q) 1 x x := hMoment
    _   = kernel w q x x := hOcc
    _   = capacity w x - q x := hKernelDiag

refine And.intro hBase ?hRest
refine And.intro hMI_rec hDiag
```

### Proof gaps and critique

[
  {
    "gap_id": "boundary_renewal-application-order",
    "description": "The proof tries to apply the lemma `MathAILab.HiddenQProof.boundary_renewal` to obtain `MomentInvariant (kernel w q) B M0 (2*T-1)`, but the explicit arguments are passed in an order that does not match the theorem\u2019s Pi-binders. The compiler reports:\n\n\"Application type mismatch: The argument\n  kernel w q\nhas type\n  Matrix N K\nbut is expected to have type\n  Nat\nin the application\n  boundary_renewal (kernel w q)\".\n\nThis shows that `boundary_renewal` expects its first explicit argument to be a `Nat` (the size `N`), but the proof is currently supplying the matrix `kernel w q` as that first argument, leading to a type mismatch. Earlier revisions also tried to insert `N K instK` explicitly and ran into a similar mismatch with `instK`, confirming that the binder order has not been matched correctly.",
    "severity": "fatal",
    "scope": "general_proof",
    "suggested_repair": "Adjust the application of `boundary_renewal` to respect its binder order. Since\n\n`boundary_renewal : BoundaryRenewalGoal`\n\nand\n\n`BoundaryRenewalGoal` is defined as\n`\u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K)\n    (B : List (Fin N)) (data : Nat \u2192 Matrix N K) (H : Nat),\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 H \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192 data n x y = firstHit P n x y) \u2192\n    MomentInvariant P B (boundaryMoment B (truncateData B H data)) H`,\n\nthe correct instantiation (up to implicit arguments) should be either:\n\n- let Lean infer `N, K, [Field K]` and call\n  `apply MathAILab.HiddenQProof.boundary_renewal (kernel w q) B data (2*T-1)`\n  so that the remaining goal is exactly the `\u2200 n, ...` hypothesis you discharge with `intro` and `exact hdata ...`; or\n- explicitly pass `N K instK` in the correct order at the front, e.g.\n  `apply MathAILab.HiddenQProof.boundary_renewal N K instK (kernel w q) B data (2*T-1)`\n  if (and only if) the compiled type of `boundary_renewal` actually begins with those three binders.\n\nGiven the current diagnostics, the safest pattern is to *not* pass `kernel w q` as the first argument: start with `N` (and possibly `K`, `instK`), then pass `(kernel w q)` when the binder type is `Matrix N K`. Use `?_` to leave the final `\u2200 n ...` premise as a subgoal and fill it from `hdata` as you already do:\n\n```lean\nhave hboundary : MomentInvariant (kernel w q) B M0 (2*T-1) := by\n  dsimp [M0]\n  apply MathAILab.HiddenQProof.boundary_renewal N K instK (kernel w q) B data (2*T-1)\n  intro n hn1 hnH x hx y hy\n  exact hdata n hn1 hnH x hx y hy\n```\n\nThen re-run Lean to confirm that the sequence of explicit arguments matches the actual binder order; if it doesn\u2019t, adjust by removing or reordering explicit `N, K, instK` until the remaining subgoal has the `\u2200 n, ...` form expected from `BoundaryRenewalGoal`.",
    "obligation_id": "reconstruction",
    "claim_excerpt": "refine MathAILab.HiddenQProof.boundary_renewal (kernel w q) B data (2*T-1) ?_",
    "scope_justification": "The mismatch is purely at the level of how a global lemma is instantiated in the proof; it does not question the correctness of the lemma or the overall mathematical plan. Fixing the argument order will allow the proof to proceed as intended.",
    "source": "skeptic",
    "assessment_status": "reported",
    "source_iteration": 1
  },
  {
    "gap_id": "forcing_prefix-application-order",
    "description": "The proof also misapplies the lemma `MathAILab.HiddenQProof.forcing_prefix` when deriving that the truncated forcing list is a `ForcingPrefix`. The compiler reports:\n\n\"Application type mismatch: The argument\n  w\nhas type\n  Matrix N K\nbut is expected to have type\n  Nat\nin the application\n  forcing_prefix w\".\n\nThis indicates that the first explicit argument to `forcing_prefix` should be the size `N : Nat`, not the matrix `w`. The current proof passes `w` as the first explicit argument, again violating the binder order of a Pi-typed lemma.",
    "severity": "fatal",
    "scope": "general_proof",
    "suggested_repair": "Use the declared specification of `ForcingPrefixGoal` to orient the application of `forcing_prefix`. From the prompt,\n\n`ForcingPrefixGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K)\n    (C : List (Fin N)) (forces : List (Fin N \u00d7 Fin N)) (k : Nat),\n    validForcing w C forces \u2192 ForcingPrefix w C (forces.take k)`.\n\nSo `MathAILab.HiddenQProof.forcing_prefix : ForcingPrefixGoal` expects arguments in the order\n\n`N K [Field K] w C forces k hvalid`.\n\nIn your proof, replace the faulty call\n\n```lean\nsimpa using\n  (MathAILab.HiddenQProof.forcing_prefix w B forces (T-1) hvalid)\n```\n\nby one that supplies `N K instK` first and then the remaining arguments in the documented order, for example:\n\n```lean\nhave hprefix : ForcingPrefix w B forcesTake := by\n  dsimp [forcesTake]\n  have h' :=\n    MathAILab.HiddenQProof.forcing_prefix\n      N K instK w B forces (T-1) hvalid\n  simpa using h'\n```\n\nAgain, if Lean still complains about an application type mismatch, remove or reorder explicit arguments until the remaining subgoal has type `ForcingPrefix w B (forces.take (T-1))`, which is exactly what you need.\n\nOnce `hprefix` is established with the correct type, the subsequent use of `propagation_invariant_of_step` should elaborate cleanly, assuming its arguments are supplied in the same documented order as `PropagationInvariantGoal`.",
    "obligation_id": "reconstruction",
    "claim_excerpt": "simpa using\n      (MathAILab.HiddenQProof.forcing_prefix w B forces (T-1) hvalid)",
    "scope_justification": "This is another lemma-instantiation issue: the statement of `ForcingPrefixGoal` is appropriate, but the proof passes arguments in the wrong order. Correcting the order should resolve the type error without changing the high-level argument.",
    "source": "skeptic",
    "assessment_status": "reported",
    "source_iteration": 1
  },
  {
    "gap_id": "verification_1_1",
    "description": "Lean did not close the fixed goal. Inspect compiler diagnostics and repair the proof.",
    "severity": "unassessed",
    "source": "verification",
    "scope": "general_proof",
    "assessment_status": "checker_finding",
    "source_iteration": 1
  }
]

### Claimed repairs

[
  {
    "gap_id": "boundary_renewal-application",
    "change": "Correctly apply the lemma `boundary_renewal`, which has type `BoundaryRenewalGoal`, by supplying arguments in the order `(N K instK P B data H ...)` rather than starting with `P`. Similarly adjust usage of `forcing_prefix` and `propagation_invariant_of_step` to first instantiate the global Pi-typed lemma and then apply it to concrete parameters."
  },
  {
    "gap_id": "forcing_prefix-application",
    "change": "Fix the type mismatch in the use of `forcing_prefix` by passing `N K instK w B forces (T-1) hvalid` and then rewriting `forces.take (T-1)` to the local abbreviation `forcesTake` using `dsimp` and `simpa`."
  }
]

### Verification

```json
{
  "engine": "lean4",
  "status": "failed",
  "target": "formal_proof",
  "scope": "Only the repository-owned Lean statement; prose and experimental modelling require review.",
  "independently_verified": false,
  "certificate_valid": false,
  "checks": [],
  "gaps": [
    "Lean did not close the fixed goal. Inspect compiler diagnostics and repair the proof."
  ],
  "summary": "Formal proof attempt failed to check; this does not refute the mathematical statement.",
  "benchmark_sha256": "cdbb58e855c3d6175bb79e6ebd61ca19cff2e0acf545c1599e9a5a380299165a",
  "target_id": "q-algorithm-moments",
  "formal_target": "MathAILab.RecoveredMomentInvariantGoal",
  "narrative_alignment": {
    "claim_text_matches": false,
    "assumptions_text_match": false,
    "semantic_equivalence": "not_assessed",
    "blocks_formal_check": false
  },
  "target_binding": "repository_owned",
  "proof_input": {
    "input_format": "text",
    "changes": [
      "comments_removed",
      "intro_suffix_dedented"
    ],
    "rendered_proof": "intro N K instK w q B data T forces hBnodup hsym hvalid hT hdata\n\nchange\n  (\u2200 x, x \u2208 B \u2192 x \u2208 (recoveredState w B data T forces).1) \u2227\n    MomentInvariant (kernel w q)\n      (recoveredState w B data T forces).1\n      (recoveredState w B data T forces).2\n      (2*T-1 - 2*(forces.take (T-1)).length) \u2227\n    (\u2200 x, x \u2208 (recoveredState w B data T forces).1 \u2192\n      (recoveredState w B data T forces).2 1 x x = capacity w x - q x)\n\nlet M0 : Nat \u2192 Matrix N K :=\n  boundaryMoment B (truncateData B (2*T-1) data)\nlet forcesTake : List (Fin N \u00d7 Fin N) := forces.take (T-1)\n\nhave hboundary :\n    MomentInvariant (kernel w q) B M0 (2*T-1) := by\n  dsimp [M0]\n\n  apply MathAILab.HiddenQProof.boundary_renewal\n    N K instK (kernel w q) B data (2*T-1)\n  intro n hn1 hnH x hx y hy\n  exact hdata n hn1 hnH x hx y hy\n\nhave hprefix : ForcingPrefix w B forcesTake := by\n  dsimp [forcesTake]\n  have h' :=\n    MathAILab.HiddenQProof.forcing_prefix\n      N K instK w B forces (T-1) hvalid\n  simpa using h'\n\nhave hbudget :=\n  MathAILab.HiddenQProof.horizon_budget (Fin N \u00d7 Fin N) forces T hT\nhave hHle : 2 * forcesTake.length \u2264 2*T - 1 := by\n\n  have hb1 : 2 * forcesTake.length + 1 \u2264 2*T - 1 := by\n    simpa [forcesTake] using hbudget.1\n  have h0 : 2 * forcesTake.length \u2264 2 * forcesTake.length + 1 := by\n    omega\n  exact Nat.le_trans h0 hb1\nhave hHpos :\n    1 \u2264 2*T - 1 - 2 * (forces.take (T-1)).length := by\n  simpa [forcesTake] using hbudget.2\n\nhave hprop_goal :=\n  MathAILab.HiddenQProof.propagation_invariant_of_step\n    MathAILab.HiddenQProof.single_forcing_step\nhave hprop :=\n  hprop_goal N K instK w q B M0 (2*T-1) forcesTake\n    hBnodup hsym hprefix hHle hboundary\n\nhave hMI_prop :\n    MomentInvariant (kernel w q)\n      (propagate w B M0 forcesTake).1\n      (propagate w B M0 forcesTake).2\n      (2*T-1 - 2 * forcesTake.length) := by\n  have htrip :\n      (propagate w B M0 forcesTake).1.Nodup \u2227\n      (\u2200 x, x \u2208 B \u2192 x \u2208 (propagate w B M0 forcesTake).1) \u2227\n      MomentInvariant (kernel w q)\n        (propagate w B M0 forcesTake).1\n        (propagate w B M0 forcesTake).2\n        (2*T-1 - 2 * forcesTake.length) := by\n    simpa using hprop\n  exact (And.right htrip).2\n\nhave hMI_rec_aux :\n    MomentInvariant (kernel w q)\n      (recoveredState w B data T forces).1\n      (recoveredState w B data T forces).2\n      (2*T-1 - 2 * forcesTake.length) := by\n  simpa [recoveredState, M0, forcesTake] using hMI_prop\nhave hMI_rec :\n    MomentInvariant (kernel w q)\n      (recoveredState w B data T forces).1\n      (recoveredState w B data T forces).2\n      (2*T-1 - 2 * (forces.take (T-1)).length) := by\n  simpa [forcesTake] using hMI_rec_aux\n\nhave hBase : \u2200 x, x \u2208 B \u2192\n    x \u2208 (recoveredState w B data T forces).1 := by\n  exact MathAILab.HiddenQProof.recovered_contains w B data T forces\n\nhave hDiag : \u2200 x,\n    x \u2208 (recoveredState w B data T forces).1 \u2192\n    (recoveredState w B data T forces).2 1 x x =\n      capacity w x - q x := by\n  intro x hx\n\n  have hMoment :\n      (recoveredState w B data T forces).2 1 x x =\n        occupancyMoment (kernel w q) 1 x x := by\n    exact hMI_rec 1 hHpos x hx x hx\n\n  have hOcc :\n      occupancyMoment (kernel w q) 1 x x =\n        kernel w q x x :=\n    MathAILab.HiddenQProof.occupancy_one (kernel w q) x x\n\n  have hKernelDiag :\n      kernel w q x x = capacity w x - q x := by\n    simp [kernel]\n  calc\n    (recoveredState w B data T forces).2 1 x x\n        = occupancyMoment (kernel w q) 1 x x := hMoment\n    _   = kernel w q x x := hOcc\n    _   = capacity w x - q x := hKernelDiag\n\nrefine And.intro hBase ?hRest\nrefine And.intro hMI_rec hDiag"
  },
  "source": "import Lean\n\n/- Executable specification, not a reference proof.\nWeighted positive-time first-hit masses are defined by the finite killed-kernel\nrecurrence. The goal quantifies over ordered fields, including the real-valued\ninterpretation; it does not assume reconstruction or uniqueness in a premise. -/\nnamespace MathAILab.HiddenQ\n\nabbrev Matrix (N : Nat) (K : Type) := Fin N \u2192 Fin N \u2192 K\n\ndef sum {A K : Type} [Lean.Grind.Field K] (xs : List A) (f : A \u2192 K) : K :=\n  xs.foldr (fun x acc => f x + acc) 0\n\ndef capacity {N : Nat} {K : Type} [Lean.Grind.Field K] (w : Matrix N K) (x : Fin N) : K :=\n  1 - sum (List.finRange N) (w x)\n\ndef kernel {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (q : Fin N \u2192 K) : Matrix N K :=\n  fun x y => if x = y then capacity w x - q x else w x y\n\ndef firstHit {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (P : Matrix N K) : Nat \u2192 Matrix N K\n  | 0 => fun _ _ => 0\n  | n+1 => fun x y => if n = 0 then P x y else\n      sum (List.finRange N) (fun z => if z = y then 0 else P x z * firstHit P n z y)\n\ndef boundaryMoment {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (B : List (Fin N)) (data : Nat \u2192 Matrix N K) (n : Nat) : Matrix N K :=\n  fun x y => if x \u2208 B \u2227 y \u2208 B then\n    match n with\n    | 0 => if x = y then 1 else 0\n    | k+1 => sum (List.finRange (k+1)) (fun j =>\n        data (j.val+1) x y * boundaryMoment B data (k-j.val) y y)\n    else 0\ntermination_by n\ndecreasing_by omega\n\ndef truncateData {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (B : List (Fin N)) (H : Nat) (data : Nat \u2192 Matrix N K) : Nat \u2192 Matrix N K :=\n  fun n x y => if n \u2264 H \u2227 x \u2208 B \u2227 y \u2208 B then data n x y else 0\n\ndef knownRow {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (M : Nat \u2192 Matrix N K) (u t : Fin N) : K :=\n  if u = t then M 1 u u else w u t\n\ndef crossEntry {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) (M : Nat \u2192 Matrix N K)\n    (u v : Fin N) (n : Nat) (z : Fin N) : K :=\n  (M (n+1) u z - sum C (fun t => knownRow w M u t * M n t z)) / w u v\n\ndef extendMoments {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) (M : Nat \u2192 Matrix N K)\n    (u v : Fin N) : Nat \u2192 Matrix N K := fun n x y =>\n  if x = v then\n    if y = v then\n      (crossEntry w C M u v (n+1) u -\n        sum C (fun t => knownRow w M u t * crossEntry w C M u v n t)) / w u v\n    else crossEntry w C M u v n y\n  else if y = v then crossEntry w C M u v n x else M n x y\n\ndef propagate {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) (M : Nat \u2192 Matrix N K) :\n    List (Fin N \u00d7 Fin N) \u2192 List (Fin N) \u00d7 (Nat \u2192 Matrix N K)\n  | [] => (C, M)\n  | (u,v)::rest => propagate w (v::C) (extendMoments w C M u v) rest\n\ndef validForcing {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) : List (Fin N \u00d7 Fin N) \u2192 Prop\n  | [] => \u2200 x, x \u2208 C\n  | (u,v)::rest => u \u2208 C \u2227 v \u2209 C \u2227 w u v \u2260 0 \u2227\n      (\u2200 z, z \u2209 C \u2192 z \u2260 v \u2192 w u z = 0) \u2227 validForcing w (v::C) rest\n\ndef recoveredState {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (B : List (Fin N)) (data : Nat \u2192 Matrix N K)\n    (T : Nat) (forces : List (Fin N \u00d7 Fin N)) :=\n  propagate w B (boundaryMoment B (truncateData B (2*T-1) data)) (forces.take (T-1))\n\ndef estimate {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (B : List (Fin N)) (knownQ : Fin N \u2192 K)\n    (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)) : Fin N \u2192 K :=\n  let recovered := recoveredState w B data T forces\n  fun x => if x \u2208 B then knownQ x else if x \u2208 recovered.1 then\n    capacity w x - recovered.2 1 x x else capacity w x / 2\n\ndef squaredError {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (B : List (Fin N)) (qhat q : Fin N \u2192 K) : K :=\n  sum (List.finRange N) (fun x => if x \u2208 B then 0 else (qhat x-q x)^2)\n\ndef remainingBound {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) : K :=\n  sum (List.finRange N) (fun x => if x \u2208 C then 0 else (capacity w x/2)^2)\n\nend MathAILab.HiddenQ\n\nnamespace MathAILab\nopen HiddenQ\n\n/-- Complete zero-forcing reconstruction target. There is deliberately no proof here. -/\ndef HiddenQRecoveryGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] [LE K] [LT K]\n    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]\n    (w : Matrix N K) (B : List (Fin N)) (q knownQ : Fin N \u2192 K)\n    (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    B.Nodup \u2192 B \u2260 [] \u2192\n    (\u2200 x, w x x = 0) \u2192 (\u2200 x y, w x y = w y x) \u2192\n    (\u2200 x y, 0 \u2264 w x y) \u2192 (\u2200 x, 0 \u2264 capacity w x) \u2192\n    (\u2200 x, 0 \u2264 q x \u2227 q x \u2264 capacity w x) \u2192\n    (\u2200 x, x \u2208 B \u2192 knownQ x = q x) \u2192\n    validForcing w B forces \u2192 1 \u2264 T \u2192\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 2*T-1 \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192\n      data n x y = firstHit (kernel w q) n x y) \u2192\n    let recovered := recoveredState w B data T forces\n    let qhat := estimate w B knownQ data T forces\n    (\u2200 x, x \u2208 recovered.1 \u2192 qhat x = q x) \u2227\n    squaredError B qhat q \u2264 remainingBound w recovered.1 \u2227\n    (forces.length < T \u2192 \u2200 x, qhat x = q x)\n\n\nend MathAILab\n\nnamespace MathAILab\ndef MidpointErrorGoal : Prop :=\n  \u2200 (K : Type) [Lean.Grind.Field K] [LE K] [LT K]\n    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]\n    (a b t : K), a \u2264 t \u2192 t \u2264 b \u2192 (t-(a+b)/2)^2 \u2264 ((b-a)/2)^2\nend MathAILab\n\n/- This file is concatenated after HiddenQTarget.lean by q_obligations.py.\nIt supplies definitions and proof obligations, not assumed facts or proofs.\noccupancyMoment P n is the ordinary n-step kernel P^n. It is deliberately\ndifferent from firstHit P n, which counts first positive hits/returns only. -/\nnamespace MathAILab.HiddenQ\n\ndef occupancyMoment {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (P : Matrix N K) : Nat \u2192 Matrix N K\n  | 0 => fun x y => if x = y then 1 else 0\n  | n+1 => fun x y => sum (List.finRange N) (fun z => P x z * occupancyMoment P n z y)\n\ndef MomentInvariant {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (P : Matrix N K) (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (H : Nat) : Prop :=\n  \u2200 n, n \u2264 H \u2192 \u2200 x, x \u2208 C \u2192 \u2200 y, y \u2208 C \u2192 M n x y = occupancyMoment P n x y\n\n/-- A locally valid forcing list, with no terminal spanning requirement. -/\ndef ForcingPrefix {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (C : List (Fin N)) : List (Fin N \u00d7 Fin N) \u2192 Prop\n  | [] => True\n  | (u,v)::rest => u \u2208 C \u2227 v \u2209 C \u2227 w u v \u2260 0 \u2227\n      (\u2200 z, z \u2209 C \u2192 z \u2260 v \u2192 w u z = 0) \u2227 ForcingPrefix w (v::C) rest\n\nend MathAILab.HiddenQ\n\nnamespace MathAILab\nopen HiddenQ\n\n-- BEGIN q-kernel-diagonal\ndef KernelDiagonalGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N \u2192 K) (x : Fin N),\n    firstHit (kernel w q) 1 x x = capacity w x - q x\n-- END q-kernel-diagonal\n\n-- BEGIN q-data-truncation\ndef DataTruncationGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (B : List (Fin N))\n    (H : Nat) (data : Nat \u2192 Matrix N K) (n : Nat) (x y : Fin N),\n    n \u2264 H \u2192 x \u2208 B \u2192 y \u2208 B \u2192 truncateData B H data n x y = data n x y\n-- END q-data-truncation\n\n-- BEGIN q-finite-sum-congr\ndef FiniteSumCongrGoal : Prop :=\n  \u2200 (A K : Type) [Lean.Grind.Field K] (xs : List A) (f g : A \u2192 K),\n    (\u2200 x, x \u2208 xs \u2192 f x = g x) \u2192 sum xs f = sum xs g\n-- END q-finite-sum-congr\n\n-- BEGIN q-finite-sum-linear\ndef FiniteSumLinearGoal : Prop :=\n  \u2200 (A K : Type) [Lean.Grind.Field K] (xs : List A) (f g : A \u2192 K) (a : K),\n    sum xs (fun x => f x + g x) = sum xs f + sum xs g \u2227\n    sum xs (fun x => a * f x) = a * sum xs f \u2227\n    sum xs (fun x => f x * a) = sum xs f * a\n-- END q-finite-sum-linear\n\n-- BEGIN q-finite-sum-swap\ndef FiniteSumSwapGoal : Prop :=\n  \u2200 (A D K : Type) [Lean.Grind.Field K] (xs : List A) (ys : List D) (f : A \u2192 D \u2192 K),\n    sum xs (fun x => sum ys (f x)) = sum ys (fun y => sum xs (fun x => f x y))\n-- END q-finite-sum-swap\n\n-- BEGIN q-finite-sum-monotone\ndef FiniteSumMonotoneGoal : Prop :=\n  \u2200 (A K : Type) [Lean.Grind.Field K] [LE K] [LT K]\n    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]\n    (xs : List A) (f g : A \u2192 K),\n    (\u2200 x, x \u2208 xs \u2192 f x \u2264 g x) \u2192 sum xs f \u2264 sum xs g\n-- END q-finite-sum-monotone\n\n-- BEGIN q-finite-sum-delta\ndef FiniteSumDeltaGoal : Prop :=\n  \u2200 (A K : Type) [DecidableEq A] [Lean.Grind.Field K]\n    (xs : List A) (x : A) (f : A \u2192 K), xs.Nodup \u2192 x \u2208 xs \u2192\n    sum xs (fun y => if y = x then f y else 0) = f x\n-- END q-finite-sum-delta\n\n-- BEGIN q-finite-sum-support\ndef FiniteSumSupportGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K]\n    (C : List (Fin N)) (v : Fin N) (f : Fin N \u2192 K),\n    C.Nodup \u2192 v \u2209 C \u2192 (\u2200 z, z \u2209 C \u2192 z \u2260 v \u2192 f z = 0) \u2192\n    sum (List.finRange N) f = sum C f + f v\n-- END q-finite-sum-support\n\n-- BEGIN q-occupancy-zero-one\ndef OccupancyZeroOneGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K) (x y : Fin N),\n    occupancyMoment P 0 x y = (if x = y then 1 else 0) \u2227 occupancyMoment P 1 x y = P x y\n-- END q-occupancy-zero-one\n\n-- BEGIN q-occupancy-right-recurrence\ndef OccupancyRightRecurrenceGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K) (n : Nat) (x y : Fin N),\n    occupancyMoment P (n+1) x y =\n      sum (List.finRange N) (fun z => occupancyMoment P n x z * P z y)\n-- END q-occupancy-right-recurrence\n\n-- BEGIN q-occupancy-symmetry\ndef OccupancySymmetryGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K),\n    (\u2200 x y, P x y = P y x) \u2192 \u2200 n x y, occupancyMoment P n x y = occupancyMoment P n y x\n-- END q-occupancy-symmetry\n\n-- BEGIN q-first-hit-renewal\ndef FirstHitRenewalGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K) (n : Nat) (x y : Fin N),\n    occupancyMoment P (n+1) x y = sum (List.finRange (n+1)) (fun j =>\n      firstHit P (j.val+1) x y * occupancyMoment P (n-j.val) y y)\n-- END q-first-hit-renewal\n\n-- BEGIN q-boundary-renewal\ndef BoundaryRenewalGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (P : Matrix N K)\n    (B : List (Fin N)) (data : Nat \u2192 Matrix N K) (H : Nat),\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 H \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192 data n x y = firstHit P n x y) \u2192\n    MomentInvariant P B (boundaryMoment B (truncateData B H data)) H\n-- END q-boundary-renewal\n\n-- BEGIN q-propagate-contains\ndef PropagateContainsGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K)\n    (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (forces : List (Fin N \u00d7 Fin N)),\n    \u2200 x, x \u2208 C \u2192 x \u2208 (propagate w C M forces).1\n-- END q-propagate-contains\n\n-- BEGIN q-forcing-prefix\ndef ForcingPrefixGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K)\n    (C : List (Fin N)) (forces : List (Fin N \u00d7 Fin N)) (k : Nat),\n    validForcing w C forces \u2192 ForcingPrefix w C (forces.take k)\n-- END q-forcing-prefix\n\n-- BEGIN q-horizon-budget\ndef HorizonBudgetGoal : Prop :=\n  \u2200 (A : Type) (forces : List A) (T : Nat), 1 \u2264 T \u2192\n    2 * (forces.take (T-1)).length + 1 \u2264 2*T-1 \u2227\n    1 \u2264 2*T-1 - 2 * (forces.take (T-1)).length\n-- END q-horizon-budget\n\n-- BEGIN q-cross-recovery\ndef CrossRecoveryGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N \u2192 K)\n    (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (H : Nat) (u v : Fin N),\n    C.Nodup \u2192 u \u2208 C \u2192 v \u2209 C \u2192 w u v \u2260 0 \u2192\n    (\u2200 z, z \u2209 C \u2192 z \u2260 v \u2192 w u z = 0) \u2192\n    MomentInvariant (kernel w q) C M H \u2192\n    \u2200 n, n+1 \u2264 H \u2192 \u2200 z, z \u2208 C \u2192\n      crossEntry w C M u v n z = occupancyMoment (kernel w q) n v z\n-- END q-cross-recovery\n\n-- BEGIN q-single-forcing-step\ndef SingleForcingStepGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N \u2192 K)\n    (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (H : Nat) (u v : Fin N),\n    C.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192\n    u \u2208 C \u2192 v \u2209 C \u2192 w u v \u2260 0 \u2192\n    (\u2200 z, z \u2209 C \u2192 z \u2260 v \u2192 w u z = 0) \u2192 2 \u2264 H \u2192\n    MomentInvariant (kernel w q) C M H \u2192\n    (v::C).Nodup \u2227 MomentInvariant (kernel w q) (v::C) (extendMoments w C M u v) (H-2)\n-- END q-single-forcing-step\n\n-- BEGIN q-propagation-invariant\ndef PropagationInvariantGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N \u2192 K)\n    (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (H : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    C.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192 ForcingPrefix w C forces \u2192\n    2 * forces.length \u2264 H \u2192 MomentInvariant (kernel w q) C M H \u2192\n    let result := propagate w C M forces\n    result.1.Nodup \u2227 (\u2200 x, x \u2208 C \u2192 x \u2208 result.1) \u2227\n      MomentInvariant (kernel w q) result.1 result.2 (H - 2 * forces.length)\n-- END q-propagation-invariant\n\n-- BEGIN q-recovered-moment-invariant\ndef RecoveredMomentInvariantGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q : Fin N \u2192 K)\n    (B : List (Fin N)) (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    B.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192 validForcing w B forces \u2192 1 \u2264 T \u2192\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 2*T-1 \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192 data n x y = firstHit (kernel w q) n x y) \u2192\n    let result := recoveredState w B data T forces\n    (\u2200 x, x \u2208 B \u2192 x \u2208 result.1) \u2227\n      MomentInvariant (kernel w q) result.1 result.2 (2*T-1 - 2*(forces.take (T-1)).length) \u2227\n      (\u2200 x, x \u2208 result.1 \u2192 result.2 1 x x = capacity w x - q x)\n-- END q-recovered-moment-invariant\n\n-- BEGIN q-recovered-reconstruction\ndef RecoveredReconstructionGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q knownQ : Fin N \u2192 K)\n    (B : List (Fin N)) (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    B.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192 validForcing w B forces \u2192 1 \u2264 T \u2192\n    (\u2200 x, x \u2208 B \u2192 knownQ x = q x) \u2192\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 2*T-1 \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192 data n x y = firstHit (kernel w q) n x y) \u2192\n    \u2200 x, x \u2208 (recoveredState w B data T forces).1 \u2192 estimate w B knownQ data T forces x = q x\n-- END q-recovered-reconstruction\n\n-- BEGIN q-summed-midpoint-bound\ndef SummedMidpointBoundGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] [LE K] [LT K]\n    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]\n    (w : Matrix N K) (B C : List (Fin N)) (qhat q : Fin N \u2192 K),\n    (\u2200 x, x \u2208 B \u2192 x \u2208 C) \u2192 (\u2200 x, 0 \u2264 q x \u2227 q x \u2264 capacity w x) \u2192\n    (\u2200 x, x \u2208 C \u2192 qhat x = q x) \u2192 (\u2200 x, x \u2209 C \u2192 qhat x = capacity w x / 2) \u2192\n    squaredError B qhat q \u2264 remainingBound w C\n-- END q-summed-midpoint-bound\n\n-- BEGIN q-recovered-error-bound\ndef RecoveredErrorBoundGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] [LE K] [LT K]\n    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]\n    (w : Matrix N K) (q knownQ : Fin N \u2192 K) (B : List (Fin N))\n    (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    B.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192 validForcing w B forces \u2192 1 \u2264 T \u2192\n    (\u2200 x, 0 \u2264 q x \u2227 q x \u2264 capacity w x) \u2192 (\u2200 x, x \u2208 B \u2192 knownQ x = q x) \u2192\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 2*T-1 \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192 data n x y = firstHit (kernel w q) n x y) \u2192\n    squaredError B (estimate w B knownQ data T forces) q \u2264 remainingBound w (recoveredState w B data T forces).1\n-- END q-recovered-error-bound\n\n-- BEGIN q-forcing-coverage\ndef ForcingCoverageGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K)\n    (C : List (Fin N)) (M : Nat \u2192 Matrix N K) (forces : List (Fin N \u00d7 Fin N)),\n    validForcing w C forces \u2192 \u2200 x, x \u2208 (propagate w C M forces).1\n-- END q-forcing-coverage\n\n-- BEGIN q-full-recovery\ndef FullRecoveryGoal : Prop :=\n  \u2200 (N : Nat) (K : Type) [Lean.Grind.Field K] (w : Matrix N K) (q knownQ : Fin N \u2192 K)\n    (B : List (Fin N)) (data : Nat \u2192 Matrix N K) (T : Nat) (forces : List (Fin N \u00d7 Fin N)),\n    B.Nodup \u2192 (\u2200 x y, w x y = w y x) \u2192 validForcing w B forces \u2192 1 \u2264 T \u2192\n    (\u2200 x, x \u2208 B \u2192 knownQ x = q x) \u2192\n    (\u2200 n, 1 \u2264 n \u2192 n \u2264 2*T-1 \u2192 \u2200 x, x \u2208 B \u2192 \u2200 y, y \u2208 B \u2192 data n x y = firstHit (kernel w q) n x y) \u2192\n    forces.length < T \u2192 \u2200 x, estimate w B knownQ data T forces x = q x\n-- END q-full-recovery\n\nend MathAILab\n\n\n                                                                  \n                                                                            \n                                                                         \n                                                                            \nnamespace MathAILab.HiddenQProof\n\nopen MathAILab.HiddenQ\n\nvariable {A D K : Type} [Lean.Grind.Field K]\n\n@[simp] theorem sum_nil (f : A \u2192 K) : sum [] f = 0 := rfl\n\n@[simp] theorem sum_cons (a : A) (xs : List A) (f : A \u2192 K) :\n    sum (a::xs) f = f a + sum xs f := rfl\n\ntheorem sum_congr (xs : List A) (f g : A \u2192 K)\n    (h : \u2200 x, x \u2208 xs \u2192 f x = g x) : sum xs f = sum xs g := by\n  induction xs with\n  | nil => rfl\n  | cons a xs ih =>\n    rw [sum_cons, sum_cons, h a (List.mem_cons_self)]\n    rw [ih (fun x hx => h x (List.mem_cons_of_mem a hx))]\n\n@[simp] theorem sum_zero (xs : List A) : sum xs (fun _ => (0 : K)) = 0 := by\n  induction xs with\n  | nil => rfl\n  | cons a xs ih => rw [sum_cons, ih]; grind\n\ntheorem sum_add (xs : List A) (f g : A \u2192 K) :\n    sum xs (fun x => f x + g x) = sum xs f + sum xs g := by\n  induction xs with\n  | nil => simp only [sum_nil]; grind\n  | cons a xs ih => simp only [sum_cons]; rw [ih]; grind\n\ntheorem sum_mul_left (xs : List A) (a : K) (f : A \u2192 K) :\n    sum xs (fun x => a * f x) = a * sum xs f := by\n  induction xs with\n  | nil => simp only [sum_nil]; grind\n  | cons x xs ih => simp only [sum_cons]; rw [ih]; grind\n\ntheorem sum_mul_right (xs : List A) (a : K) (f : A \u2192 K) :\n    sum xs (fun x => f x * a) = sum xs f * a := by\n  induction xs with\n  | nil => simp only [sum_nil]; grind\n  | cons x xs ih => simp only [sum_cons]; rw [ih]; grind\n\ntheorem sum_swap (xs : List A) (ys : List D) (f : A \u2192 D \u2192 K) :\n    sum xs (fun x => sum ys (f x)) = sum ys (fun y => sum xs (fun x => f x y)) := by\n  induction xs with\n  | nil => simp only [sum_nil, sum_zero]\n  | cons a xs ih =>\n    simp only [sum_cons]\n    rw [sum_add, ih]\n\ntheorem sum_delta_or_zero [DecidableEq A] (xs : List A) (hn : xs.Nodup)\n    (x : A) (f : A \u2192 K) :\n    sum xs (fun y => if y = x then f y else 0) = if x \u2208 xs then f x else 0 := by\n  induction xs with\n  | nil => simp only [sum_nil, List.not_mem_nil, ite_false]\n  | cons a xs ih =>\n    have ha : a \u2209 xs := (List.nodup_cons.mp hn).1\n    have ht : xs.Nodup := (List.nodup_cons.mp hn).2\n    rw [sum_cons, ih ht]\n    by_cases hax : a = x\n    \u00b7 subst a\n      simp [ha] <;> grind\n    \u00b7 by_cases hx : x \u2208 xs\n      \u00b7 have hc : x \u2208 a::xs := List.mem_cons_of_mem a hx\n        simp [hax, hx, hc] <;> grind\n      \u00b7 have hc : x \u2209 a::xs := by\n          intro hmem\n          rcases List.mem_cons.mp hmem with heq | htail\n          \u00b7 exact hax heq.symm\n          \u00b7 exact hx htail\n        simp [hax, hx, hc] <;> grind\n\ntheorem sum_delta [DecidableEq A] (xs : List A) (hn : xs.Nodup)\n    (x : A) (hx : x \u2208 xs) (f : A \u2192 K) :\n    sum xs (fun y => if y = x then f y else 0) = f x := by\n  rw [sum_delta_or_zero xs hn x f, ite_eq_left hx]\n\ntheorem finRange_nodup (N : Nat) : (List.finRange N).Nodup := by\n  apply List.nodup_iff_eq_of_getElem_eq.mpr\n  intro i j hi hj hij\n  have hv := congrArg Fin.val hij\n  simpa using hv\n\ntheorem sum_support_split {N : Nat} (C : List (Fin N)) (v : Fin N)\n    (f : Fin N \u2192 K) (hn : C.Nodup) (hv : v \u2209 C)\n    (hs : \u2200 z, z \u2209 C \u2192 z \u2260 v \u2192 f z = 0) :\n    sum (List.finRange N) f = sum C f + f v := by\n  have pointwise : \u2200 z, z \u2208 List.finRange N \u2192\n      f z = sum C (fun x => if z = x then f z else 0) + (if z = v then f z else 0) := by\n    intro z hz\n    have hindicator : sum C (fun x => if z = x then f z else 0) =\n        if z \u2208 C then f z else 0 := by\n      have hswap : sum C (fun x => if z = x then f z else 0) =\n          sum C (fun x => if x = z then f x else 0) := by\n        apply sum_congr\n        intro x hx\n        by_cases hzx : z = x\n        \u00b7 subst x; rfl\n        \u00b7 have hxz : x \u2260 z := fun heq => hzx heq.symm\n          simp [hzx, hxz]\n      rw [hswap, sum_delta_or_zero C hn z f]\n    rw [hindicator]\n    by_cases hzC : z \u2208 C\n    \u00b7 have hzv : z \u2260 v := by intro heq; subst z; exact hv hzC\n      simp [hzC, hzv] <;> grind\n    \u00b7 by_cases hzv : z = v\n      \u00b7 simp [hzv] <;> grind\n      \u00b7 rw [ite_eq_right hzC, ite_eq_right hzv, hs z hzC hzv]\n        grind\n  rw [sum_congr (List.finRange N) f _ pointwise, sum_add, sum_swap]\n  have first : sum C (fun x => sum (List.finRange N) (fun z => if z = x then f z else 0)) = sum C f := by\n    apply sum_congr\n    intro x hx\n    exact sum_delta (List.finRange N) (finRange_nodup N) x (List.mem_finRange x) f\n  rw [first, sum_delta (List.finRange N) (finRange_nodup N) v (List.mem_finRange v) f]\n\nend MathAILab.HiddenQProof\n\n\n                                                                                \nnamespace MathAILab.HiddenQProof\n\nopen MathAILab.HiddenQ\n\nvariable {N : Nat} {K : Type} [Lean.Grind.Field K]\n\ntheorem occupancy_one (P : Matrix N K) (x y : Fin N) :\n    occupancyMoment P 1 x y = P x y := by\n  change sum (List.finRange N) (fun z => P x z * (if z = y then 1 else 0)) = P x y\n  calc\n    _ = sum (List.finRange N) (fun z => if z = y then P x z else 0) := by\n      apply sum_congr\n      intro z hz\n      by_cases hzy : z = y\n      \u00b7 rw [ite_eq_left hzy, ite_eq_left hzy]; grind\n      \u00b7 rw [ite_eq_right hzy, ite_eq_right hzy]; grind\n    _ = P x y := sum_delta (List.finRange N) (finRange_nodup N) y (List.mem_finRange y) (P x)\n\ntheorem occupancy_zero_one : MathAILab.OccupancyZeroOneGoal := by\n  intro N K fieldInstance P x y\n  constructor\n  \u00b7 rfl\n  \u00b7 exact occupancy_one P x y\n\ntheorem occupancy_right (P : Matrix N K) (n : Nat) :\n    \u2200 x y, occupancyMoment P (n+1) x y =\n      sum (List.finRange N) (fun z => occupancyMoment P n x z * P z y) := by\n  induction n with\n  | zero =>\n    intro x y\n    rw [occupancy_one]\n    have hcongr : sum (List.finRange N) (fun z => occupancyMoment P 0 x z * P z y) =\n        sum (List.finRange N) (fun z => if z = x then P z y else 0) := by\n      apply sum_congr\n      intro z hz\n      change (if x = z then 1 else 0) * P z y = if z = x then P z y else 0\n      by_cases hxz : x = z\n      \u00b7 subst z\n        simp only [ite_true]\n        grind\n      \u00b7 have hzx : z \u2260 x := fun h => hxz h.symm\n        rw [ite_eq_right hxz, ite_eq_right hzx]\n        grind\n    rw [hcongr, sum_delta (List.finRange N) (finRange_nodup N) x (List.mem_finRange x) (fun z => P z y)]\n  | succ n ih =>\n    intro x y\n    change sum (List.finRange N) (fun z => P x z * occupancyMoment P (n+1) z y) = _\n    calc\n      _ = sum (List.finRange N) (fun z => sum (List.finRange N)\n          (fun t => (P x z * occupancyMoment P n z t) * P t y)) := by\n        apply sum_congr\n        intro z hz\n        rw [ih z y, \u2190 sum_mul_left]\n        apply sum_congr\n        intro t ht\n        grind\n      _ = sum (List.finRange N) (fun t => sum (List.finRange N)\n          (fun z => (P x z * occupancyMoment P n z t) * P t y)) := sum_swap _ _ _\n      _ = sum (List.finRange N) (fun t => occupancyMoment P (n+1) x t * P t y) := by\n        apply sum_congr\n        intro t ht\n        rw [sum_mul_right]\n        rfl\n\ntheorem occupancy_right_recurrence : MathAILab.OccupancyRightRecurrenceGoal := by\n  intro N K fieldInstance P n x y\n  exact occupancy_right P n x y\n\ntheorem occupancy_symmetry : MathAILab.OccupancySymmetryGoal := by\n  intro N K fieldInstance P hsym n\n  induction n with\n  | zero =>\n    intro x y\n    change (if x = y then 1 else 0) = (if y = x then 1 else 0)\n    by_cases hxy : x = y\n    \u00b7 subst y; rfl\n    \u00b7 have hyx : y \u2260 x := fun h => hxy h.symm\n      rw [ite_eq_right hxy, ite_eq_right hyx]\n  | succ n ih =>\n    intro x y\n    rw [occupancy_right P n y x]\n    change sum (List.finRange N) (fun z => P x z * occupancyMoment P n z y) = _\n    apply sum_congr\n    intro z hz\n    rw [ih z y, hsym x z]\n    grind\n\nend MathAILab.HiddenQProof\n\n\n                                                                              \n                                                                                 \nnamespace MathAILab.HiddenQProof\nopen MathAILab HiddenQ\n\ntheorem isolate_nonzero {K : Type} [Lean.Grind.Field K]\n    (a b c d : K) (ha : a \u2260 0) (heq : c = b + a * d) :\n    (c - b) / a = d := by\n  grind\n\ntheorem knownRow_eq {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (q : Fin N \u2192 K) (C : List (Fin N))\n    (M : Nat \u2192 Matrix N K) (H : Nat) (u t : Fin N)\n    (hfirst : OccupancyZeroOneGoal) (hH : 1 \u2264 H)\n    (hu : u \u2208 C) (hM : MomentInvariant (kernel w q) C M H) :\n    knownRow w M u t = kernel w q u t := by\n  have hdiag := hM 1 hH u hu u hu\n  have hone := (hfirst N K (kernel w q) u u).2\n  unfold knownRow kernel\n  by_cases h : u = t\n  \u00b7 subst t\n    simpa [kernel] using hdiag.trans hone\n  \u00b7 simp [h]\n\ntheorem crossRecovery_of_prerequisites\n    (hsupport : FiniteSumSupportGoal) (hfirst : OccupancyZeroOneGoal)\n    (hcongr : FiniteSumCongrGoal) : CrossRecoveryGoal := by\n  intro N K _ w q C M H u v hC hu hv ha hout hM n hn z hz\n  have hH : 1 \u2264 H := by omega\n  have hnu : u \u2260 v := by\n    intro h\n    subst v\n    exact hv hu\n  have hrow (t : Fin N) := knownRow_eq w q C M H u t hfirst hH hu hM\n  have hsum : sum C (fun t => knownRow w M u t * M n t z) =\n      sum C (fun t => kernel w q u t * occupancyMoment (kernel w q) n t z) := by\n    apply hcongr\n    intro t ht\n    rw [hrow t, hM n (by omega) t ht z hz]\n  have hvanish : \u2200 t, t \u2209 C \u2192 t \u2260 v \u2192\n      kernel w q u t * occupancyMoment (kernel w q) n t z = 0 := by\n    intro t ht htv\n    have hut : u \u2260 t := by\n      intro h\n      subst t\n      exact ht hu\n    have hw := hout t ht htv\n    simp [kernel, hut, hw]\n    grind\n  have hsplit := hsupport N K C v\n    (fun t => kernel w q u t * occupancyMoment (kernel w q) n t z) hC hv hvanish\n  have hrec : M (n+1) u z =\n      sum C (fun t => knownRow w M u t * M n t z) +\n        w u v * occupancyMoment (kernel w q) n v z := by\n    rw [hM (n+1) hn u hu z hz]\n    change sum (List.finRange N) (fun t => kernel w q u t * occupancyMoment (kernel w q) n t z) = _\n    rw [hsplit, \u2190 hsum]\n    simp [kernel, hnu]\n  unfold crossEntry\n  exact isolate_nonzero _ _ _ _ ha hrec\n\ntheorem forcing_row_equation {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (hsupport : FiniteSumSupportGoal) (w : Matrix N K) (q : Fin N \u2192 K)\n    (C : List (Fin N)) (u v : Fin N) (hC : C.Nodup) (hu : u \u2208 C)\n    (hv : v \u2209 C) (hout : \u2200 t, t \u2209 C \u2192 t \u2260 v \u2192 w u t = 0)\n    (n : Nat) (z : Fin N) :\n    occupancyMoment (kernel w q) (n+1) u z =\n      sum C (fun t => kernel w q u t * occupancyMoment (kernel w q) n t z) +\n        w u v * occupancyMoment (kernel w q) n v z := by\n  have huv : u \u2260 v := by intro h; subst v; exact hv hu\n  have hvanish : \u2200 t, t \u2209 C \u2192 t \u2260 v \u2192\n      kernel w q u t * occupancyMoment (kernel w q) n t z = 0 := by\n    intro t ht htv\n    have hut : u \u2260 t := by intro h; subst t; exact ht hu\n    have hw := hout t ht htv\n    simp [kernel, hut, hw]\n    grind\n  change sum (List.finRange N) (fun t => kernel w q u t * occupancyMoment (kernel w q) n t z) = _\n  rw [hsupport N K C v _ hC hv hvanish]\n  simp [kernel, huv]\n\ntheorem singleForcingStep_of_prerequisites\n    (hcross : CrossRecoveryGoal) (hsym : OccupancySymmetryGoal)\n    (hsupport : FiniteSumSupportGoal) (hfirst : OccupancyZeroOneGoal)\n    (hcongr : FiniteSumCongrGoal) : SingleForcingStepGoal := by\n  intro N K _ w q C M H u v hC hw hu hv ha hout hH hM\n  have hkernel : \u2200 x y, kernel w q x y = kernel w q y x := by\n    intro x y\n    by_cases hxy : x = y\n    \u00b7 subst y; rfl\n    \u00b7 simp [kernel, hxy, Ne.symm hxy, hw x y]\n  have hsymm := hsym N K (kernel w q) hkernel\n  have hcross' := hcross N K w q C M H u v hC hu hv ha hout hM\n  have hrow (t : Fin N) := knownRow_eq w q C M H u t hfirst (by omega) hu hM\n  have hdiag (n : Nat) (hn : n+2 \u2264 H) :\n      (crossEntry w C M u v (n+1) u -\n        sum C (fun t => knownRow w M u t * crossEntry w C M u v n t)) / w u v =\n          occupancyMoment (kernel w q) n v v := by\n    have hleft : crossEntry w C M u v (n+1) u = occupancyMoment (kernel w q) (n+1) u v := by\n      rw [hcross' (n+1) (by omega) u hu, hsymm (n+1) v u]\n    have hsum : sum C (fun t => knownRow w M u t * crossEntry w C M u v n t) =\n        sum C (fun t => kernel w q u t * occupancyMoment (kernel w q) n t v) := by\n      apply hcongr\n      intro t ht\n      rw [hrow t, hcross' n (by omega) t ht, hsymm n v t]\n    rw [hleft, hsum]\n    exact isolate_nonzero _ _ _ _ ha (forcing_row_equation hsupport w q C u v hC hu hv hout n v)\n  constructor\n  \u00b7 exact List.nodup_cons.mpr \u27e8hv, hC\u27e9\n  \u00b7 intro n hn x hx y hy\n    have hn2 : n+2 \u2264 H := by omega\n    by_cases hxv : x = v\n    \u00b7 subst x\n      by_cases hyv : y = v\n      \u00b7 subst y\n        simpa [extendMoments] using hdiag n hn2\n      \u00b7 have hyC : y \u2208 C := (List.mem_cons.mp hy).resolve_left hyv\n        simpa [extendMoments, hyv] using hcross' n (by omega) y hyC\n    \u00b7 have hxC : x \u2208 C := (List.mem_cons.mp hx).resolve_left hxv\n      by_cases hyv : y = v\n      \u00b7 subst y\n        have h := (hcross' n (by omega) x hxC).trans (hsymm n v x)\n        simpa [extendMoments, hxv] using h\n      \u00b7 have hyC : y \u2208 C := (List.mem_cons.mp hy).resolve_left hyv\n        simpa [extendMoments, hxv, hyv] using hM n (by omega) x hxC y hyC\n\ntheorem finite_sum_support : FiniteSumSupportGoal := by\n  intro N K _ C v f hC hv hs\n  exact sum_support_split C v f hC hv hs\n\ntheorem finite_sum_congr : FiniteSumCongrGoal := by\n  intro A K _ xs f g h\n  exact sum_congr xs f g h\n\ntheorem cross_recovery : CrossRecoveryGoal :=\n  crossRecovery_of_prerequisites finite_sum_support occupancy_zero_one finite_sum_congr\n\ntheorem single_forcing_step : SingleForcingStepGoal :=\n  singleForcingStep_of_prerequisites cross_recovery occupancy_symmetry\n    finite_sum_support occupancy_zero_one finite_sum_congr\n\n\nend MathAILab.HiddenQProof\n\n\n                                                                         \n                                                                              \n                                         \nnamespace MathAILab.HiddenQProof\n\nopen MathAILab.HiddenQ\n\nset_option maxHeartbeats 800000\nset_option maxRecDepth 2048\n\nvariable {A D K : Type} [Lean.Grind.Field K]\n\ntheorem renewal_sum_map (xs : List A) (g : A \u2192 D) (f : D \u2192 K) :\n    sum (xs.map g) f = sum xs (fun x => f (g x)) := by\n  induction xs with\n  | nil => rfl\n  | cons x xs ih => simp only [List.map_cons, sum_cons, ih]\n\ntheorem renewal_sum_fin_succ (n : Nat) (f : Fin (n+1) \u2192 K) :\n    sum (List.finRange (n+1)) f =\n      f 0 + sum (List.finRange n) (fun j => f j.succ) := by\n  rw [List.finRange_succ, sum_cons, renewal_sum_map]\n\ntheorem renewal_sum_split {N : Nat} (y : Fin N) (f : Fin N \u2192 K) :\n    sum (List.finRange N) f =\n      f y + sum (List.finRange N) (fun z => if z = y then 0 else f z) := by\n  have split : sum (List.finRange N) f =\n      sum (List.finRange N) (fun z => (if z = y then f z else 0) +\n        (if z = y then 0 else f z)) := by\n    apply sum_congr\n    intro z hz\n    by_cases heq : z = y <;> simp [heq] <;> grind\n  rw [split, sum_add,\n    sum_delta (List.finRange N) (finRange_nodup N) y (List.mem_finRange y) f]\n\ntheorem renewal_occupancy_one {N : Nat} (P : Matrix N K) (x y : Fin N) :\n    occupancyMoment P 1 x y = P x y := by\n  change sum (List.finRange N) (fun z => P x z * (if z = y then 1 else 0)) = P x y\n  have h : sum (List.finRange N) (fun z => P x z * (if z = y then 1 else 0)) =\n      sum (List.finRange N) (fun z => if z = y then P x z else 0) := by\n    apply sum_congr\n    intro z hz\n    by_cases hzy : z = y <;> simp [hzy] <;> grind\n  rw [h, sum_delta (List.finRange N) (finRange_nodup N) y (List.mem_finRange y)]\n\ntheorem first_hit_renewal : MathAILab.FirstHitRenewalGoal := by\n  intro N K _ P n\n  induction n with\n  | zero =>\n    intro x y\n    rw [renewal_occupancy_one, renewal_sum_fin_succ]\n    simp [firstHit, occupancyMoment, sum, List.finRange_zero]\n    grind\n  | succ n ih =>\n    intro x y\n    have hsplit := renewal_sum_split y (fun z => P x z * occupancyMoment P (n+1) z y)\n    have hrec : occupancyMoment P (n+1+1) x y =\n        P x y * occupancyMoment P (n+1) y y +\n          sum (List.finRange N) (fun z => if z = y then 0 else\n            P x z * occupancyMoment P (n+1) z y) := hsplit\n    have hexpand :\n        sum (List.finRange N) (fun z => if z = y then 0 else\n          P x z * occupancyMoment P (n+1) z y) =\n        sum (List.finRange N) (fun z => sum (List.finRange (n+1)) (fun j =>\n          (if z = y then 0 else P x z * firstHit P (j.val+1) z y) *\n            occupancyMoment P (n-j.val) y y)) := by\n      apply sum_congr\n      intro z hz\n      by_cases hzy : z = y\n      \u00b7 simp only [hzy, ite_true]\n        have hz0 : sum (List.finRange (n+1)) (fun j =>\n            (0 : K) * occupancyMoment P (n-j.val) y y) = 0 := by\n          calc\n            _ = sum (List.finRange (n+1)) (fun _ => (0 : K)) := by\n              apply sum_congr\n              intro j hj\n              grind\n            _ = 0 := sum_zero _\n        exact hz0.symm\n      \u00b7 simp only [hzy, ite_false]\n        rw [ih z y, \u2190 sum_mul_left]\n        apply sum_congr\n        intro j hj\n        grind\n    have hcombine :\n        sum (List.finRange (n+1)) (fun j => sum (List.finRange N) (fun z =>\n          (if z = y then 0 else P x z * firstHit P (j.val+1) z y) *\n            occupancyMoment P (n-j.val) y y)) =\n        sum (List.finRange (n+1)) (fun j =>\n          firstHit P (j.val+1+1) x y * occupancyMoment P (n-j.val) y y) := by\n      apply sum_congr\n      intro j hj\n      rw [sum_mul_right]\n      have hjpos : j.val+1 \u2260 0 := by omega\n      simp only [firstHit, hjpos, ite_false]\n    have htail :\n        sum (List.finRange (n+1+1)) (fun j =>\n          firstHit P (j.val+1) x y * occupancyMoment P (n+1-j.val) y y) =\n        P x y * occupancyMoment P (n+1) y y +\n          sum (List.finRange (n+1)) (fun j =>\n            firstHit P (j.val+1+1) x y * occupancyMoment P (n-j.val) y y) := by\n      rw [renewal_sum_fin_succ]\n      simp only [Fin.val_zero, Nat.sub_zero, firstHit, ite_true,\n        Fin.val_succ, Nat.add_sub_add_right]\n    rw [hrec, hexpand, sum_swap, hcombine]\n    exact htail.symm\n\ntheorem boundary_renewal : MathAILab.BoundaryRenewalGoal := by\n  intro N K _ P B data H hdata n\n  induction n using Nat.strongRecOn with\n  | ind n ih =>\n    intro hn x hx y hy\n    cases n with\n    | zero => simp [boundaryMoment, occupancyMoment, hx, hy]\n    | succ k =>\n      rw [boundaryMoment]\n      simp only [hx, hy, and_self, ite_true]\n      rw [first_hit_renewal N K P k x y]\n      apply sum_congr\n      intro j hj\n      have hjH : j.val+1 \u2264 H := by have := j.isLt; omega\n      have ht : truncateData B H data (j.val+1) x y = data (j.val+1) x y := by\n        simp [truncateData, hjH, hx, hy]\n      rw [ht, hdata (j.val+1) (by omega) hjH x hx y hy]\n      rw [ih (k-j.val) (by omega) (by omega) y hy y hy]\n\n\nend MathAILab.HiddenQProof\n\n\n                                                                           \n                                                                                \n                                                                        \n                                                                               \nnamespace MathAILab.HiddenQProof\nopen MathAILab.HiddenQ\n\ntheorem propagate_contains : PropagateContainsGoal := by\n  intro N K field w C M forces\n  induction forces generalizing C M with\n  | nil =>\n    intro x hx\n    exact hx\n  | cons edge rest ih =>\n    rcases edge with \u27e8u, v\u27e9\n    intro x hx\n    exact ih (v :: C) (extendMoments w C M u v) x (List.mem_cons_of_mem v hx)\n\ntheorem forcing_prefix : ForcingPrefixGoal := by\n  intro N K field w C forces k\n  induction k generalizing C forces with\n  | zero =>\n    intro hvalid\n    simp only [List.take_zero, ForcingPrefix]\n  | succ k ih =>\n    cases forces with\n    | nil =>\n      intro hvalid\n      simp only [List.take_nil, ForcingPrefix]\n    | cons edge rest =>\n      rcases edge with \u27e8u, v\u27e9\n      intro hvalid\n      rcases hvalid with \u27e8hu, hv, ha, hzero, hrest\u27e9\n      simp only [List.take_succ_cons, ForcingPrefix]\n      exact \u27e8hu, hv, ha, hzero, ih (v :: C) rest hrest\u27e9\n\ntheorem horizon_budget : HorizonBudgetGoal := by\n  intro A forces T hT\n  have hlength : (forces.take (T - 1)).length \u2264 T - 1 := by\n    rw [List.length_take]\n    exact Nat.min_le_left _ _\n  omega\n\ntheorem forcing_coverage : ForcingCoverageGoal := by\n  intro N K field w C M forces\n  induction forces generalizing C M with\n  | nil =>\n    intro hvalid x\n    exact hvalid x\n  | cons edge rest ih =>\n    rcases edge with \u27e8u, v\u27e9\n    intro hvalid\n    exact ih (v :: C) (extendMoments w C M u v) hvalid.2.2.2.2\n\n                                                                              \n                                                                              \ntheorem propagation_invariant_of_step\n    (single_step : SingleForcingStepGoal) : PropagationInvariantGoal := by\n  intro N K field w q C M H forces\n  induction forces generalizing C M H with\n  | nil =>\n    intro hnodup hsym hprefix hbudget hM\n    refine \u27e8hnodup, ?_, ?_\u27e9\n    \u00b7 intro x hx\n      exact hx\n    \u00b7 exact hM\n  | cons edge rest ih =>\n    rcases edge with \u27e8u, v\u27e9\n    intro hnodup hsym hprefix hbudget hM\n    rcases hprefix with \u27e8hu, hv, ha, hzero, hrest\u27e9\n    have hH : 2 \u2264 H := by\n      simp only [List.length_cons] at hbudget\n      omega\n    have hstep := single_step N K w q C M H u v\n      hnodup hsym hu hv ha hzero hH hM\n    have hremaining : 2 * rest.length \u2264 H - 2 := by\n      simp only [List.length_cons] at hbudget\n      omega\n    have hind := ih (v :: C) (extendMoments w C M u v) (H - 2)\n      hstep.1 hsym hrest hremaining hstep.2\n    have hindex : (H - 2) - 2 * rest.length = H - 2 * (rest.length + 1) := by\n      omega\n    refine \u27e8hind.1, ?_, ?_\u27e9\n    \u00b7 intro x hx\n      exact hind.2.1 x (List.mem_cons_of_mem v hx)\n    \u00b7 simpa only [propagate, List.length_cons, hindex] using hind.2.2\n\ntheorem recovered_contains\n    {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (B : List (Fin N)) (data : Nat \u2192 Matrix N K)\n    (T : Nat) (forces : List (Fin N \u00d7 Fin N)) :\n    \u2200 x, x \u2208 B \u2192 x \u2208 (recoveredState w B data T forces).1 := by\n  exact propagate_contains N K w B (boundaryMoment B (truncateData B (2*T-1) data))\n    (forces.take (T-1))\n\ntheorem recovered_coverage\n    {N : Nat} {K : Type} [Lean.Grind.Field K]\n    (w : Matrix N K) (B : List (Fin N)) (data : Nat \u2192 Matrix N K)\n    (T : Nat) (forces : List (Fin N \u00d7 Fin N))\n    (hvalid : validForcing w B forces) (hfull : forces.length < T) :\n    \u2200 x, x \u2208 (recoveredState w B data T forces).1 := by\n  unfold recoveredState\n  rw [List.take_of_length_le (by omega)]\n  exact forcing_coverage N K w B (boundaryMoment B (truncateData B (2*T-1) data)) forces hvalid\n\n                                                                            \n                                                                                 \n\ntheorem midpoint_error : MidpointErrorGoal := by\n  intro K fieldInstance leInstance ltInstance linearOrder lawfulLT orderedRing a b t hat htb\n  have h1 : 0 \u2264 t - a := by\n    have : a \u2264 t := hat\n    grind\n  have h2 : 0 \u2264 b - t := by\n    have : t \u2264 b := htb\n    grind\n  have hnonneg : 0 \u2264 (t - a) * (b - t) := by\n    apply Lean.Grind.OrderedRing.mul_nonneg\n    \u00b7 exact h1\n    \u00b7 exact h2\n  have hidentity : ((b - a) / 2)^2 - (t - (a + b) / 2)^2 = (t - a) * (b - t) := by\n    grind\n  have hdiff : 0 \u2264 ((b - a) / 2)^2 - (t - (a + b) / 2)^2 := by\n    simpa [hidentity] using hnonneg\n  have : (t - (a + b) / 2)^2 \u2264 ((b - a) / 2)^2 := by\n    have : 0 \u2264 ((b - a) / 2)^2 - (t - (a + b) / 2)^2 := hdiff\n    grind\n  exact this\n\n                                                                    \ntheorem finite_sum_monotone : FiniteSumMonotoneGoal := by\n  intro A K instField instLE instLT instLin instLaw instOrd xs\n  induction xs with\n  | nil =>\n    intro f g hfg\n    unfold sum\n    simp [List.foldr_nil]\n  | cons x xs ih =>\n    intro f g hfg\n    have hxmem : x \u2208 (x :: xs) := by\n      exact List.mem_cons_self\n    have h_head : f x \u2264 g x := hfg x hxmem\n    have h_tail : \u2200 y, y \u2208 xs \u2192 f y \u2264 g y := by\n      intro y hy\n      have hymem : y \u2208 (x :: xs) := by\n        exact List.mem_cons_of_mem x hy\n      exact hfg y hymem\n    have ih_apply : sum xs f \u2264 sum xs g := ih f g h_tail\n    have hsumf : sum (x :: xs) f = f x + sum xs f := by\n      unfold sum\n      simp [List.foldr_cons]\n    have hsumg : sum (x :: xs) g = g x + sum xs g := by\n      unfold sum\n      simp [List.foldr_cons]\n    rw [hsumf, hsumg]\n    grind\n\n                                                                             \n                                                                           \n\nend MathAILab.HiddenQProof\nopen MathAILab.HiddenQProof\n\nopen MathAILab\nopen MathAILab.HiddenQ\nset_option maxHeartbeats 200000\nset_option maxRecDepth 512\ntheorem MathAILab.candidate : MathAILab.RecoveredMomentInvariantGoal := by\n  intro N K instK w q B data T forces hBnodup hsym hvalid hT hdata\n  \n  change\n    (\u2200 x, x \u2208 B \u2192 x \u2208 (recoveredState w B data T forces).1) \u2227\n      MomentInvariant (kernel w q)\n        (recoveredState w B data T forces).1\n        (recoveredState w B data T forces).2\n        (2*T-1 - 2*(forces.take (T-1)).length) \u2227\n      (\u2200 x, x \u2208 (recoveredState w B data T forces).1 \u2192\n        (recoveredState w B data T forces).2 1 x x = capacity w x - q x)\n  \n  let M0 : Nat \u2192 Matrix N K :=\n    boundaryMoment B (truncateData B (2*T-1) data)\n  let forcesTake : List (Fin N \u00d7 Fin N) := forces.take (T-1)\n  \n  have hboundary :\n      MomentInvariant (kernel w q) B M0 (2*T-1) := by\n    dsimp [M0]\n  \n    apply MathAILab.HiddenQProof.boundary_renewal\n      N K instK (kernel w q) B data (2*T-1)\n    intro n hn1 hnH x hx y hy\n    exact hdata n hn1 hnH x hx y hy\n  \n  have hprefix : ForcingPrefix w B forcesTake := by\n    dsimp [forcesTake]\n    have h' :=\n      MathAILab.HiddenQProof.forcing_prefix\n        N K instK w B forces (T-1) hvalid\n    simpa using h'\n  \n  have hbudget :=\n    MathAILab.HiddenQProof.horizon_budget (Fin N \u00d7 Fin N) forces T hT\n  have hHle : 2 * forcesTake.length \u2264 2*T - 1 := by\n  \n    have hb1 : 2 * forcesTake.length + 1 \u2264 2*T - 1 := by\n      simpa [forcesTake] using hbudget.1\n    have h0 : 2 * forcesTake.length \u2264 2 * forcesTake.length + 1 := by\n      omega\n    exact Nat.le_trans h0 hb1\n  have hHpos :\n      1 \u2264 2*T - 1 - 2 * (forces.take (T-1)).length := by\n    simpa [forcesTake] using hbudget.2\n  \n  have hprop_goal :=\n    MathAILab.HiddenQProof.propagation_invariant_of_step\n      MathAILab.HiddenQProof.single_forcing_step\n  have hprop :=\n    hprop_goal N K instK w q B M0 (2*T-1) forcesTake\n      hBnodup hsym hprefix hHle hboundary\n  \n  have hMI_prop :\n      MomentInvariant (kernel w q)\n        (propagate w B M0 forcesTake).1\n        (propagate w B M0 forcesTake).2\n        (2*T-1 - 2 * forcesTake.length) := by\n    have htrip :\n        (propagate w B M0 forcesTake).1.Nodup \u2227\n        (\u2200 x, x \u2208 B \u2192 x \u2208 (propagate w B M0 forcesTake).1) \u2227\n        MomentInvariant (kernel w q)\n          (propagate w B M0 forcesTake).1\n          (propagate w B M0 forcesTake).2\n          (2*T-1 - 2 * forcesTake.length) := by\n      simpa using hprop\n    exact (And.right htrip).2\n  \n  have hMI_rec_aux :\n      MomentInvariant (kernel w q)\n        (recoveredState w B data T forces).1\n        (recoveredState w B data T forces).2\n        (2*T-1 - 2 * forcesTake.length) := by\n    simpa [recoveredState, M0, forcesTake] using hMI_prop\n  have hMI_rec :\n      MomentInvariant (kernel w q)\n        (recoveredState w B data T forces).1\n        (recoveredState w B data T forces).2\n        (2*T-1 - 2 * (forces.take (T-1)).length) := by\n    simpa [forcesTake] using hMI_rec_aux\n  \n  have hBase : \u2200 x, x \u2208 B \u2192\n      x \u2208 (recoveredState w B data T forces).1 := by\n    exact MathAILab.HiddenQProof.recovered_contains w B data T forces\n  \n  have hDiag : \u2200 x,\n      x \u2208 (recoveredState w B data T forces).1 \u2192\n      (recoveredState w B data T forces).2 1 x x =\n        capacity w x - q x := by\n    intro x hx\n  \n    have hMoment :\n        (recoveredState w B data T forces).2 1 x x =\n          occupancyMoment (kernel w q) 1 x x := by\n      exact hMI_rec 1 hHpos x hx x hx\n  \n    have hOcc :\n        occupancyMoment (kernel w q) 1 x x =\n          kernel w q x x :=\n      MathAILab.HiddenQProof.occupancy_one (kernel w q) x x\n  \n    have hKernelDiag :\n        kernel w q x x = capacity w x - q x := by\n      simp [kernel]\n    calc\n      (recoveredState w B data T forces).2 1 x x\n          = occupancyMoment (kernel w q) 1 x x := hMoment\n      _   = kernel w q x x := hOcc\n      _   = capacity w x - q x := hKernelDiag\n  \n  refine And.intro hBase ?hRest\n  refine And.intro hMI_rec hDiag\n\n#print axioms MathAILab.candidate\n",
  "source_sha256": "a89bedefbd766c8c86b24a1001367b3c91880da96b76fa0631163ce21d1e689c",
  "toolchain": {
    "engine": "lean4",
    "required_version": "4.35.0",
    "available": true,
    "executable": "C:\\Users\\kevin\\.elan\\toolchains\\leanprover--lean4---v4.35.0\\bin\\lean.exe",
    "version": "Lean (version 4.35.0, x86_64-w64-windows-gnu, commit eb6cafb7290e8bd5f2937522d8d804f58f02bafc, Release)",
    "reason": null
  },
  "syntax_check": {
    "status": "accepted",
    "parser": "Lean.Parser.runParserCategory",
    "note": "Parsed without executing tactics. Elaboration and the axiom audit remain required."
  },
  "compiler": {
    "return_code": 1,
    "timed_out": false,
    "output_truncated": false,
    "output": "{\"caption\":\"\",\"data\":\"Application type mismatch: The argument\\n  instK\\nhas type\\n  Lean.Grind.Field K\\nbut is expected to have type\\n  Matrix N K\\nin the application\\n  boundary_renewal N K instK\",\"endPos\":{\"column\":15,\"line\":1040},\"fileName\":\"Candidate.lean\",\"isSilent\":false,\"keepFullRange\":false,\"kind\":\"[anonymous]\",\"pos\":{\"column\":10,\"line\":1040},\"severity\":\"error\"}\n{\"caption\":\"\",\"data\":\"'MathAILab.candidate' depends on axioms: [propext, sorryAx, Classical.choice, Quot.sound]\",\"endPos\":{\"column\":6,\"line\":1131},\"fileName\":\"Candidate.lean\",\"isSilent\":false,\"keepFullRange\":false,\"kind\":\"[anonymous]\",\"pos\":{\"column\":0,\"line\":1131},\"severity\":\"information\"}\n",
    "elapsed_seconds": 5.506
  },
  "repair_feedback": {
    "category": "proof_obligation",
    "proof_line": 21,
    "failing_step": "N K instK (kernel w q) B data (2*T-1)",
    "enclosing_obligation": null,
    "goal": null,
    "local_context": "Application type mismatch: The argument\n  instK\nhas type\n  Lean.Grind.Field K\nbut is expected to have type\n  Matrix N K\nin the application\n  boundary_renewal N K instK",
    "message": "Application type mismatch: The argument\n  instK\nhas type\n  Lean.Grind.Field K\nbut is expected to have type\n  Matrix N K\nin the application\n  boundary_renewal N K instK",
    "suggested_lemmas": [],
    "next_action": "Repair this exact step or supply the missing hypothesis; rerun the fixed target.",
    "evidence": "Compiler diagnostic"
  }
}
```

**Score: 1 (provisional).** Proof attempt recorded; its correctness is not independently established.

### Repair evaluation

Proof attempt recorded; its correctness is not independently established.

```json
{
  "target_preserved": null,
  "assumptions_preserved": null,
  "prose_proof_submitted": true,
  "lean_proof_submitted": true,
  "proof_changed": null,
  "repair_links": [
    {
      "gap_id": "boundary_renewal-application",
      "change": "Correctly apply the lemma `boundary_renewal`, which has type `BoundaryRenewalGoal`, by supplying arguments in the order `(N K instK P B data H ...)` rather than starting with `P`. Similarly adjust usage of `forcing_prefix` and `propagation_invariant_of_step` to first instantiate the global Pi-typed lemma and then apply it to concrete parameters.",
      "known_prior_gap": false,
      "prior_gap": null,
      "independently_confirmed": false
    },
    {
      "gap_id": "forcing_prefix-application",
      "change": "Fix the type mismatch in the use of `forcing_prefix` by passing `N K instK w B forces (T-1) hvalid` and then rewriting `forces.take (T-1)` to the local abbreviation `forcesTake` using `dsimp` and `simpa`.",
      "known_prior_gap": false,
      "prior_gap": null,
      "independently_confirmed": false
    }
  ],
  "claim_text_matches": false,
  "assumptions_text_match": false
}
```

### SA evaluation

Critique recorded. Lean's result does not establish whether these diagnoses are correct.

```json
{
  "target_check_correct": null,
  "assumptions_check_correct": null,
  "reported_gap_count": 2,
  "actionable_gap_count": 2,
  "confirmed_gap_ids": [],
  "dismissed_gap_ids": [],
  "unreviewed_gap_ids": [
    "boundary_renewal-application-order",
    "forcing_prefix-application-order"
  ],
  "reviewed_precision": null,
  "claim_text_matches": false,
  "assumptions_text_match": false,
  "narrative_equivalence": "not_assessed",
  "testable_findings": 0
}
```

### VA evaluation

The adviser saw the checker result. This is unreviewed advice, not a blind verification prediction or proof score.

```json
{
  "predicted_status": "not_verified",
  "checker_status": "failed",
  "prediction_correct": null,
  "abstained": false,
  "diagnosis_validated": false,
  "saw_checker_result": true
}
```

### Review routing

SA and VA receive the executed Lean results.

## Usage

```json
{
  "input_tokens": 114378,
  "output_tokens": 12362,
  "total_tokens": 126740,
  "metadata_missing_calls": 0
}
```

Prompts, raw model responses, simulator results, and errors are in `events.jsonl`. Iteration snapshots are in `iterations.jsonl`. Self-contained agent training records are in `agent_evaluations.jsonl`. Independent reviews are stored separately.
