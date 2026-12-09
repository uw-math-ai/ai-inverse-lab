# Mathematical research run

Run: `20261207T013344-multi-e281daa6b5`
Mode: **multi** · Backend: **openrouter**
Status: **completed** · Stop reason: iteration_limit

> Lean certification applies only to the fixed formal target. Agent prose and simulator evidence require separate review.

## Benchmark

Combine renewal, a valid forcing prefix, and the finite horizon. Establish the invariant for recoveredState from exact observed data, including the diagonal formula at every recovered vertex. No correct-reconstruction premise is allowed.

## Agent evaluation by iteration

Scores use separate proof and skeptic rubrics. Provisional findings are not established progress. Lean does not validate a skeptic's diagnosis.

| Iteration | Role | Score | Evidence | Change | Tokens | Seconds |
| --- | --- | ---: | --- | --- | ---: | ---: |
| 1 | Repair | 1 | provisional | baseline | 63599 | 393.970 |

## Iteration 1

### Claim

MathAILab.RecoveredMomentInvariantGoal, i.e. for any finite kernel built from symmetric weights w and potential q, the recoveredState constructed from exact first‑hit data on a valid zero‑forcing prefix B has: (i) every base vertex in the recovered vertex list, (ii) recovered moments satisfying the occupancy MomentInvariant up to the remaining horizon 2*T-1 - 2*(forces.take (T-1)).length, and (iii) at every recovered vertex the time‑1 diagonal entry equal to capacity w x - q x.

### Assumptions

- Exactly the hypotheses in MathAILab.RecoveredMomentInvariantGoal: a finite size N, a field K with [Lean.Grind.Field K], a symmetric weight matrix w, a potential q, a nodup base list B, a data table equal to firstHit (kernel w q) on B×B for times 1,…,2*T-1, a valid forcing list forces starting from B, and T ≥ 1.

### Proposed proof

Fix arbitrary N, K, [Lean.Grind.Field K], w, q, B, data, T and forces satisfying the hypotheses of RecoveredMomentInvariantGoal.

Write P := kernel w q and H := 2*T-1. Define

- M₀ := boundaryMoment B (truncateData B H data),
- forcesTake := forces.take (T-1).

1. **Boundary moments on B.**

By the data hypothesis, for every n with 1 ≤ n ≤ H and x,y ∈ B we have
$$\text{data } n\,x\,y = \text{firstHit }P\,n\,x\,y.$$
Instantiating the supplied lemma `boundary_renewal` with P, B, data and H yields
$$\text{MomentInvariant }P\,B\,M_0\,H,$$
that is, M₀ agrees with the occupancy moments of P on B×B up to time H.

2. **Forcing prefix and horizon budget.**

From `validForcing w B forces` and the lemma `forcing_prefix` we obtain that
$$\text{forcesTake} = \text{forces.take}(T-1)$$
is a ForcingPrefix w B forcesTake.

Applying `horizon_budget` to the list `forces` and T gives
\[
2\,\bigl(\text{forces.take}(T-1)\bigr).\text{length} + 1 \le 2T-1,\qquad
1 \le 2T-1 - 2\,\bigl(\text{forces.take}(T-1)\bigr).\text{length}.
\]
Using linear arithmetic (via the `omega` procedure) this implies the inequality
$$2\,\text{forcesTake.length} \le H,$$
which is exactly the budget condition required by the propagation lemma below.

3. **Propagation invariant for the reconstructed state.**

Apply the lemma `propagation_invariant_of_step` instantiated with
`single_forcing_step` to the data w, q, C := B, M := M₀, horizon H and forcing
prefix forcesTake. Using the nodup assumption on B, the symmetry of w, the
ForcingPrefix property and the inequality from step 2 together with the
MomentInvariant from step 1, we obtain
\[
\text{let }R' := \text{propagate }w\,B\,M_0\,\text{forcesTake}\text{ in}
\]
\[
R'.1.\text{Nodup} \;\wedge\; (\forall x, x \in B \to x \in R'.1) \;\wedge\;
\text{MomentInvariant }P\,R'.1\,R'.2\,(H - 2\,\text{forcesTake.length}).
\]
By unfolding the definition of `recoveredState`, we see that
$$\text{recoveredState }w\,B\,\text{data}\,T\,\text{forces} =
  \text{propagate }w\,B\,M_0\,\text{forcesTake}.$$
Hence the third conjunct above yields
\[
\text{MomentInvariant }P\,(\text{recoveredState }w B \text{data} T \text{forces}).1
  (\text{recoveredState }w B \text{data} T \text{forces}).2
  (2T-1 - 2\,(\text{forces.take}(T-1)).\text{length}),
\]
which is exactly the desired MomentInvariant for the recovered state. The
second conjunct of the propagation lemma is not needed because we will obtain
base containment from a separate lemma.

4. **Base containment for recoveredState.**

The supplied lemma `recovered_contains` states that for all x ∈ B we have
$$x ∈ (\text{recoveredState }w B \text{data} T \text{forces}).1.$$
Thus the first conjunct required by RecoveredMomentInvariantGoal holds.

5. **Diagonal formula at each recovered vertex.**

Let R denote the recovered state:
$$R := \text{recoveredState }w B \text{data} T \text{forces}.$$
From step 3 we have that
$$\text{MomentInvariant }P\,R.1\,R.2\,H',$$
where
$$H' := 2T-1 - 2\,(\text{forces.take}(T-1)).\text{length}.$$
The second inequality from `horizon_budget` gives 1 ≤ H', so we may apply the
MomentInvariant at n = 1. For any x with x ∈ R.1, setting y = x yields
$$R.2\,1\,x\,x = \text{occupancyMoment }P\,1\,x\,x.$$
The supplied lemma `occupancy_one` identifies the one‑step occupancy moment
with the kernel:
$$\text{occupancyMoment }P\,1\,x\,x = P\,x\,x.$$
By the definition of the killed kernel, its diagonal is
$$P\,x\,x = \text{capacity }w\,x - q\,x.$$
Combining these equalities, we conclude that for every recovered vertex x ∈ R.1
$$R.2\,1\,x\,x = \text{capacity }w\,x - q\,x.$$

6. **Conclusion.**

Collecting steps 4, 3 and 5, and rewriting R back as
`recoveredState w B data T forces`, we obtain exactly the three conjuncts in
MathAILab.RecoveredMomentInvariantGoal:

- every base vertex lies in the recovered vertex list,
- recovered moments satisfy the occupancy MomentInvariant up to the remaining
  horizon \(2T-1 - 2\,(\text{forces.take}(T-1)).\text{length}\), and
- for every recovered vertex x the time‑1 diagonal equals
  \(\text{capacity }w\,x - q\,x\).

Thus the recovered state from exact observed data has the claimed moment
invariant and diagonal formula.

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
  refine MathAILab.HiddenQProof.boundary_renewal (kernel w q) B data (2*T-1) ?_
  intro n hn1 hnH x hx y hy
  exact hdata n hn1 hnH x hx y hy

have hprefix : ForcingPrefix w B forcesTake := by
  dsimp [forcesTake]
  simpa using
    (MathAILab.HiddenQProof.forcing_prefix w B forces (T-1) hvalid)

have hbudget :=
  MathAILab.HiddenQProof.horizon_budget (Fin N × Fin N) forces T hT
have hHle : 2 * forcesTake.length ≤ 2*T - 1 := by

  have hb1 : 2 * forcesTake.length + 1 ≤ 2*T - 1 := by
    simpa [forcesTake] using hbudget.1
  omega
have hHpos :
    1 ≤ 2*T - 1 - 2 * (forces.take (T-1)).length := by
  simpa [forcesTake] using hbudget.2

have hprop :=
  MathAILab.HiddenQProof.propagation_invariant_of_step
    MathAILab.HiddenQProof.single_forcing_step
    N K instK w q B M0 (2*T-1) forcesTake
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
    "gap_id": "verification_1_1",
    "description": "Unsupported Lean identifiers: And.right, Nodup, forces.take, forcesTake.length, hRest, length. Lean has not run. Use identifiers in verification_contract.proof_language; Mathlib is not installed. Use Lean core tactics and valid Lean 4 syntax, or submit no certificate.",
    "severity": "unassessed",
    "source": "verification",
    "scope": "general_proof",
    "assessment_status": "checker_finding",
    "source_iteration": 1
  }
]

### Claimed repairs

[]

### Verification

```json
{
  "engine": "lean4",
  "status": "rejected",
  "target": "formal_proof",
  "scope": "Only the repository-owned Lean statement; prose and experimental modelling require review.",
  "independently_verified": false,
  "certificate_valid": null,
  "checks": [],
  "gaps": [
    "Unsupported Lean identifiers: And.right, Nodup, forces.take, forcesTake.length, hRest, length. Lean has not run. Use identifiers in verification_contract.proof_language; Mathlib is not installed. Use Lean core tactics and valid Lean 4 syntax, or submit no certificate."
  ],
  "summary": "No formal proof has been verified.",
  "benchmark_sha256": "653983e4e0b1629cfe7cee51c34caf6a6d66f1640406bb43d2a9f4be0713a2dc",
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
    "rendered_proof": "intro N K instK w q B data T forces hBnodup hsym hvalid hT hdata\n\nchange\n  (\u2200 x, x \u2208 B \u2192 x \u2208 (recoveredState w B data T forces).1) \u2227\n    MomentInvariant (kernel w q)\n      (recoveredState w B data T forces).1\n      (recoveredState w B data T forces).2\n      (2*T-1 - 2*(forces.take (T-1)).length) \u2227\n    (\u2200 x, x \u2208 (recoveredState w B data T forces).1 \u2192\n      (recoveredState w B data T forces).2 1 x x = capacity w x - q x)\n\nlet M0 : Nat \u2192 Matrix N K :=\n  boundaryMoment B (truncateData B (2*T-1) data)\nlet forcesTake : List (Fin N \u00d7 Fin N) := forces.take (T-1)\n\nhave hboundary :\n    MomentInvariant (kernel w q) B M0 (2*T-1) := by\n  dsimp [M0]\n  refine MathAILab.HiddenQProof.boundary_renewal (kernel w q) B data (2*T-1) ?_\n  intro n hn1 hnH x hx y hy\n  exact hdata n hn1 hnH x hx y hy\n\nhave hprefix : ForcingPrefix w B forcesTake := by\n  dsimp [forcesTake]\n  simpa using\n    (MathAILab.HiddenQProof.forcing_prefix w B forces (T-1) hvalid)\n\nhave hbudget :=\n  MathAILab.HiddenQProof.horizon_budget (Fin N \u00d7 Fin N) forces T hT\nhave hHle : 2 * forcesTake.length \u2264 2*T - 1 := by\n\n  have hb1 : 2 * forcesTake.length + 1 \u2264 2*T - 1 := by\n    simpa [forcesTake] using hbudget.1\n  omega\nhave hHpos :\n    1 \u2264 2*T - 1 - 2 * (forces.take (T-1)).length := by\n  simpa [forcesTake] using hbudget.2\n\nhave hprop :=\n  MathAILab.HiddenQProof.propagation_invariant_of_step\n    MathAILab.HiddenQProof.single_forcing_step\n    N K instK w q B M0 (2*T-1) forcesTake\n    hBnodup hsym hprefix hHle hboundary\n\nhave hMI_prop :\n    MomentInvariant (kernel w q)\n      (propagate w B M0 forcesTake).1\n      (propagate w B M0 forcesTake).2\n      (2*T-1 - 2 * forcesTake.length) := by\n  have htrip :\n      (propagate w B M0 forcesTake).1.Nodup \u2227\n      (\u2200 x, x \u2208 B \u2192 x \u2208 (propagate w B M0 forcesTake).1) \u2227\n      MomentInvariant (kernel w q)\n        (propagate w B M0 forcesTake).1\n        (propagate w B M0 forcesTake).2\n        (2*T-1 - 2 * forcesTake.length) := by\n    simpa using hprop\n  exact (And.right htrip).2\n\nhave hMI_rec_aux :\n    MomentInvariant (kernel w q)\n      (recoveredState w B data T forces).1\n      (recoveredState w B data T forces).2\n      (2*T-1 - 2 * forcesTake.length) := by\n  simpa [recoveredState, M0, forcesTake] using hMI_prop\nhave hMI_rec :\n    MomentInvariant (kernel w q)\n      (recoveredState w B data T forces).1\n      (recoveredState w B data T forces).2\n      (2*T-1 - 2 * (forces.take (T-1)).length) := by\n  simpa [forcesTake] using hMI_rec_aux\n\nhave hBase : \u2200 x, x \u2208 B \u2192\n    x \u2208 (recoveredState w B data T forces).1 := by\n  exact MathAILab.HiddenQProof.recovered_contains w B data T forces\n\nhave hDiag : \u2200 x,\n    x \u2208 (recoveredState w B data T forces).1 \u2192\n    (recoveredState w B data T forces).2 1 x x =\n      capacity w x - q x := by\n  intro x hx\n\n  have hMoment :\n      (recoveredState w B data T forces).2 1 x x =\n        occupancyMoment (kernel w q) 1 x x := by\n    exact hMI_rec 1 hHpos x hx x hx\n\n  have hOcc :\n      occupancyMoment (kernel w q) 1 x x =\n        kernel w q x x :=\n    MathAILab.HiddenQProof.occupancy_one (kernel w q) x x\n\n  have hKernelDiag :\n      kernel w q x x = capacity w x - q x := by\n    simp [kernel]\n  calc\n    (recoveredState w B data T forces).2 1 x x\n        = occupancyMoment (kernel w q) 1 x x := hMoment\n    _   = kernel w q x x := hOcc\n    _   = capacity w x - q x := hKernelDiag\n\nrefine And.intro hBase ?hRest\nrefine And.intro hMI_rec hDiag"
  },
  "repair_feedback": {
    "category": "submission",
    "proof_line": null,
    "failing_step": null,
    "enclosing_obligation": null,
    "goal": null,
    "local_context": "Unsupported Lean identifiers: And.right, Nodup, forces.take, forcesTake.length, hRest, length. Lean has not run. Use identifiers in verification_contract.proof_language; Mathlib is not installed. Use Lean core tactics and valid Lean 4 syntax, or submit no certificate.",
    "message": "Unsupported Lean identifiers: And.right, Nodup, forces.take, forcesTake.length, hRest, length. Lean has not run. Use identifiers in verification_contract.proof_language; Mathlib is not installed. Use Lean core tactics and valid Lean 4 syntax, or submit no certificate.",
    "suggested_lemmas": [],
    "next_action": "Repair this exact step or supply the missing hypothesis; rerun the fixed target.",
    "evidence": "Submission validation; Lean has not run"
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
  "repair_links": [],
  "claim_text_matches": false,
  "assumptions_text_match": false
}
```

### Review routing

Submitted proofs need an interface repair; SA/VA calls are deferred.

## Usage

```json
{
  "input_tokens": 40565,
  "output_tokens": 23034,
  "total_tokens": 63599,
  "metadata_missing_calls": 0
}
```

Prompts, raw model responses, simulator results, and errors are in `events.jsonl`. Iteration snapshots are in `iterations.jsonl`. Self-contained agent training records are in `agent_evaluations.jsonl`. Independent reviews are stored separately.
