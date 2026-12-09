# Mathematical research run

Run: `20261207T012728-multi-e3c6d5767f`
Mode: **multi** · Backend: **openrouter**
Status: **completed** · Stop reason: iteration_limit

> Lean certification applies only to the fixed formal target. Agent prose and simulator evidence require separate review.

## Benchmark

Combine renewal, a valid forcing prefix, and the finite horizon. Establish the invariant for recoveredState from exact observed data, including the diagonal formula at every recovered vertex. No correct-reconstruction premise is allowed.

## Agent evaluation by iteration

Scores use separate proof and skeptic rubrics. Provisional findings are not established progress. Lean does not validate a skeptic's diagnosis.

| Iteration | Role | Score | Evidence | Change | Tokens | Seconds |
| --- | --- | ---: | --- | --- | ---: | ---: |
| 1 | Repair | 1 | provisional | baseline | 56513 | 375.422 |

## Iteration 1

### Claim

MathAILab.RecoveredMomentInvariantGoal, i.e. for any finite kernel built from symmetric weights w and potential q, the recoveredState constructed from exact first‑hit data on a zero‑forcing base B satisfies: (i) every base vertex is in the recovered vertex list, (ii) the recovered moment table satisfies the occupancy MomentInvariant up to the remaining horizon 2*T-1 - 2*(forces.take (T-1)).length, and (iii) at every recovered vertex the time‑1 diagonal entry equals capacity w x - q x.

### Assumptions

- Exactly the hypotheses in MathAILab.RecoveredMomentInvariantGoal: a finite size N, a field K with [Lean.Grind.Field K], a symmetric weight matrix w, a potential q, a nodup base list B, a data table equal to firstHit (kernel w q) on B×B for times 1,…,2*T-1, a valid forcing sequence forces starting from B, and T ≥ 1.

### Proposed proof

Fix arbitrary N, K, [Lean.Grind.Field K], w, q, B, data, T, and forces satisfying the hypotheses of RecoveredMomentInvariantGoal.

1. **Boundary moments on B.** Consider the killed kernel P := kernel w q and horizon H := 2*T-1. The data hypothesis states that for all n with 1 ≤ n ≤ H and all x,y ∈ B we have
$$\text{data } n\,x\,y = \text{firstHit }(\text{kernel }w q)\,n\,x\,y.$$
Instantiating the supplied renewal lemma boundary_renewal with P, B, data and H gives
$$\text{MomentInvariant }(\text{kernel }w q)\,B\,(\text{boundaryMoment }B\,(\text{truncateData }B\,H\,\text{data}))\,H.$$
Thus the boundaryMoment table built from the truncated data agrees with the occupancy moments of P on B×B up to time H.

2. **Forcing prefix and horizon budget.** From validForcing w B forces and the lemma forcing_prefix we obtain that forces.take (T-1) is a ForcingPrefix w B (forces.take (T-1)). From the horizon_budget lemma applied to the list forces and T we obtain two inequalities:
- a bound ensuring
  $$2\,(\text{forces.take }(T-1)).\text{length} \le 2T-1,$$
- and a positive remaining horizon
  $$1 \le 2T-1 - 2\,(\text{forces.take }(T-1)).\text{length}.$$

3. **Propagation invariant for the reconstructed state.** Define the initial moment table
$$M_0 := \text{boundaryMoment }B\,(\text{truncateData }B\,(2T-1)\,\text{data}).$$
Apply the propagation_invariant_of_step lemma, instantiated with the supplied single_forcing_step, to w, q, C := B, M := M_0, H := 2T-1 and the forcing prefix forces.take (T-1). Using the nodup hypothesis on B, the symmetry of w, the ForcingPrefix obtained above, the horizon inequality, and the MomentInvariant from step 1, we obtain
$$\begin{aligned}
&\text{let }\text{result} := \text{propagate }w\,B\,M_0\,(\text{forces.take }(T-1))\text{ in}\\
&\quad \text{result}.1.\text{Nodup} \;\wedge\\
&\quad (\forall x, x \in B \to x \in \text{result}.1) \;\wedge\\
&\quad \text{MomentInvariant }(\text{kernel }w q)\,\text{result}.1\,\text{result}.2\,(2T-1 - 2\,(\text{forces.take }(T-1)).\text{length}).
\end{aligned}$$
By definition of recoveredState, this propagate state is exactly
$$\text{recoveredState }w\,B\,\text{data}\,T\,\text{forces}.$$
Thus, after rewriting recoveredState to this propagate call, we obtain the first two required conclusions:
- every base vertex x ∈ B lies in result.1;
- result.2 satisfies MomentInvariant (kernel w q) result.1 result.2 up to the remaining horizon
  $$H' := 2T-1 - 2\,(\text{forces.take }(T-1)).\text{length}.$$

4. **Diagonal formula at each recovered vertex.** Let result denote this propagated state. From step 3 we have
$$\text{MomentInvariant }(\text{kernel }w q)\,\text{result}.1\,\text{result}.2\,H'.$$
The horizon budget gives 1 ≤ H', so we may apply MomentInvariant at n = 1. For any x with x ∈ result.1, setting y = x we obtain
$$\text{result}.2\,1\,x\,x = \text{occupancyMoment }(\text{kernel }w q)\,1\,x\,x.$$
The supplied lemma occupancy_one gives
$$\text{occupancyMoment }(\text{kernel }w q)\,1\,x\,x = (\text{kernel }w q)\,x\,x.$$
By the definition of kernel, its diagonal satisfies
$$(\text{kernel }w q)\,x\,x = \text{capacity }w\,x - q\,x.$$
Combining these equalities yields, for every x ∈ result.1,
$$\text{result}.2\,1\,x\,x = \text{capacity }w\,x - q\,x.$$

Putting steps 3 and 4 together, and rewriting the propagate state back as recoveredState w B data T forces, we obtain exactly the three conjuncts required in MathAILab.RecoveredMomentInvariantGoal.

### Lean proof body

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
    1 ≤ 2*T - 1 - 2 * (forces.take (T-1)).length := hbudget.2

have hpropTriple :
    let result :=
      propagate w B
        (boundaryMoment B (truncateData B (2*T-1) data))
        (forces.take (T-1))
    in result.1.Nodup ∧
       (∀ x, x ∈ B → x ∈ result.1) ∧
       MomentInvariant (kernel w q) result.1 result.2
         (2*T - 1 - 2 * (forces.take (T-1)).length) := by
  have hPropInv :=
    MathAILab.HiddenQProof.propagation_invariant_of_step
      MathAILab.HiddenQProof.single_forcing_step
  exact
    hPropInv N K instK w q B
      (boundaryMoment B (truncateData B (2*T-1) data))
      (2*T-1) (forces.take (T-1))
      hBnodup hsym hprefix hHle hboundary

have hmain' :
    (∀ x, x ∈ B →
      x ∈ (propagate w B
            (boundaryMoment B (truncateData B (2*T-1) data))
            (forces.take (T-1))).1) ∧
    MomentInvariant (kernel w q)
      (propagate w B
        (boundaryMoment B (truncateData B (2*T-1) data))
        (forces.take (T-1))).1
      (propagate w B
        (boundaryMoment B (truncateData B (2*T-1) data))
        (forces.take (T-1))).2
      (2*T - 1 - 2 * (forces.take (T-1)).length) ∧
    (∀ x,
      x ∈ (propagate w B
            (boundaryMoment B (truncateData B (2*T-1) data))
            (forces.take (T-1))).1 →
      (propagate w B
        (boundaryMoment B (truncateData B (2*T-1) data))
        (forces.take (T-1))).2 1 x x =
        capacity w x - q x) := by

  let result :=
    propagate w B
      (boundaryMoment B (truncateData B (2*T-1) data))
      (forces.take (T-1))
  have hpropTriple' :
      result.1.Nodup ∧
      (∀ x, x ∈ B → x ∈ result.1) ∧
      MomentInvariant (kernel w q) result.1 result.2
        (2*T - 1 - 2 * (forces.take (T-1)).length) := by
    simpa [result] using hpropTriple
  have hcontains :
      ∀ x, x ∈ B → x ∈ result.1 :=
    (And.right hpropTriple').1
  have hMI :
      MomentInvariant (kernel w q) result.1 result.2
        (2*T - 1 - 2 * (forces.take (T-1)).length) :=
    (And.right hpropTriple').2

  have hdiag :
      ∀ x, x ∈ result.1 →
        result.2 1 x x = capacity w x - q x := by
    intro x hx

    have hMomentEq :
        result.2 1 x x =
          occupancyMoment (kernel w q) 1 x x := by
      have hH : 1 ≤ 2*T - 1 - 2 * (forces.take (T-1)).length := hHpos
      exact hMI 1 hH x hx x hx

    have hOcc :
        occupancyMoment (kernel w q) 1 x x =
          kernel w q x x :=
      MathAILab.HiddenQProof.occupancy_one (kernel w q) x x

    have hKernelDiag :
        kernel w q x x = capacity w x - q x := by
      simp [kernel]
    calc
      result.2 1 x x
          = occupancyMoment (kernel w q) 1 x x := hMomentEq
      _   = kernel w q x x := hOcc
      _   = capacity w x - q x := hKernelDiag

  refine And.intro ?h1 (And.intro ?h2 ?h3)
  ·
    intro x hx
    have hx' : x ∈ result.1 := hcontains x hx
    simpa [result] using hx'
  ·
    simpa [result] using hMI
  ·
    intro x hx
    have hx' : x ∈ result.1 := by
      simpa [result] using hx
    have hEq : result.2 1 x x = capacity w x - q x :=
      hdiag x hx'
    simpa [result] using hEq

simpa [recoveredState] using hmain'
```

### Proof gaps and critique

[
  {
    "gap_id": "verification_1_1",
    "description": "A newly bound local name cannot introduce a new tactic. Use the documented tactic language.",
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
    "A newly bound local name cannot introduce a new tactic. Use the documented tactic language."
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
    "rendered_proof": "intro N K instK w q B data T forces hBnodup hsym hvalid hT hdata\n\nhave hboundary :\n    MomentInvariant (kernel w q) B\n      (boundaryMoment B (truncateData B (2*T-1) data)) (2*T-1) := by\n  refine MathAILab.HiddenQProof.boundary_renewal (kernel w q) B data (2*T-1) ?_\n  intro n hn1 hnH x hx y hy\n  exact hdata n hn1 hnH x hx y hy\n\nhave hprefix : ForcingPrefix w B (forces.take (T-1)) := by\n  simpa using (MathAILab.HiddenQProof.forcing_prefix w B forces (T-1) hvalid)\n\nhave hbudget :=\n  MathAILab.HiddenQProof.horizon_budget (Fin N \u00d7 Fin N) forces T hT\nhave hHle :\n    2 * (forces.take (T-1)).length \u2264 2*T - 1 := by\n  have hineq :\n      2 * (forces.take (T-1)).length + 1 \u2264 2*T - 1 := hbudget.1\n  omega\nhave hHpos :\n    1 \u2264 2*T - 1 - 2 * (forces.take (T-1)).length := hbudget.2\n\nhave hpropTriple :\n    let result :=\n      propagate w B\n        (boundaryMoment B (truncateData B (2*T-1) data))\n        (forces.take (T-1))\n    in result.1.Nodup \u2227\n       (\u2200 x, x \u2208 B \u2192 x \u2208 result.1) \u2227\n       MomentInvariant (kernel w q) result.1 result.2\n         (2*T - 1 - 2 * (forces.take (T-1)).length) := by\n  have hPropInv :=\n    MathAILab.HiddenQProof.propagation_invariant_of_step\n      MathAILab.HiddenQProof.single_forcing_step\n  exact\n    hPropInv N K instK w q B\n      (boundaryMoment B (truncateData B (2*T-1) data))\n      (2*T-1) (forces.take (T-1))\n      hBnodup hsym hprefix hHle hboundary\n\nhave hmain' :\n    (\u2200 x, x \u2208 B \u2192\n      x \u2208 (propagate w B\n            (boundaryMoment B (truncateData B (2*T-1) data))\n            (forces.take (T-1))).1) \u2227\n    MomentInvariant (kernel w q)\n      (propagate w B\n        (boundaryMoment B (truncateData B (2*T-1) data))\n        (forces.take (T-1))).1\n      (propagate w B\n        (boundaryMoment B (truncateData B (2*T-1) data))\n        (forces.take (T-1))).2\n      (2*T - 1 - 2 * (forces.take (T-1)).length) \u2227\n    (\u2200 x,\n      x \u2208 (propagate w B\n            (boundaryMoment B (truncateData B (2*T-1) data))\n            (forces.take (T-1))).1 \u2192\n      (propagate w B\n        (boundaryMoment B (truncateData B (2*T-1) data))\n        (forces.take (T-1))).2 1 x x =\n        capacity w x - q x) := by\n\n  let result :=\n    propagate w B\n      (boundaryMoment B (truncateData B (2*T-1) data))\n      (forces.take (T-1))\n  have hpropTriple' :\n      result.1.Nodup \u2227\n      (\u2200 x, x \u2208 B \u2192 x \u2208 result.1) \u2227\n      MomentInvariant (kernel w q) result.1 result.2\n        (2*T - 1 - 2 * (forces.take (T-1)).length) := by\n    simpa [result] using hpropTriple\n  have hcontains :\n      \u2200 x, x \u2208 B \u2192 x \u2208 result.1 :=\n    (And.right hpropTriple').1\n  have hMI :\n      MomentInvariant (kernel w q) result.1 result.2\n        (2*T - 1 - 2 * (forces.take (T-1)).length) :=\n    (And.right hpropTriple').2\n\n  have hdiag :\n      \u2200 x, x \u2208 result.1 \u2192\n        result.2 1 x x = capacity w x - q x := by\n    intro x hx\n\n    have hMomentEq :\n        result.2 1 x x =\n          occupancyMoment (kernel w q) 1 x x := by\n      have hH : 1 \u2264 2*T - 1 - 2 * (forces.take (T-1)).length := hHpos\n      exact hMI 1 hH x hx x hx\n\n    have hOcc :\n        occupancyMoment (kernel w q) 1 x x =\n          kernel w q x x :=\n      MathAILab.HiddenQProof.occupancy_one (kernel w q) x x\n\n    have hKernelDiag :\n        kernel w q x x = capacity w x - q x := by\n      simp [kernel]\n    calc\n      result.2 1 x x\n          = occupancyMoment (kernel w q) 1 x x := hMomentEq\n      _   = kernel w q x x := hOcc\n      _   = capacity w x - q x := hKernelDiag\n\n  refine And.intro ?h1 (And.intro ?h2 ?h3)\n  \u00b7\n    intro x hx\n    have hx' : x \u2208 result.1 := hcontains x hx\n    simpa [result] using hx'\n  \u00b7\n    simpa [result] using hMI\n  \u00b7\n    intro x hx\n    have hx' : x \u2208 result.1 := by\n      simpa [result] using hx\n    have hEq : result.2 1 x x = capacity w x - q x :=\n      hdiag x hx'\n    simpa [result] using hEq\n\nsimpa [recoveredState] using hmain'"
  },
  "repair_feedback": {
    "category": "submission",
    "proof_line": null,
    "failing_step": null,
    "enclosing_obligation": null,
    "goal": null,
    "local_context": "A newly bound local name cannot introduce a new tactic. Use the documented tactic language.",
    "message": "A newly bound local name cannot introduce a new tactic. Use the documented tactic language.",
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
  "input_tokens": 34771,
  "output_tokens": 21742,
  "total_tokens": 56513,
  "metadata_missing_calls": 0
}
```

Prompts, raw model responses, simulator results, and errors are in `events.jsonl`. Iteration snapshots are in `iterations.jsonl`. Self-contained agent training records are in `agent_evaluations.jsonl`. Independent reviews are stored separately.
