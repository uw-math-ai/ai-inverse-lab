# Hidden q reconstruction proof verification

## Result

**The complete original `MathAILab.HiddenQRecoveryGoal` now has a Lean-checked proof.**

The proof is [hidden_q_recovery](../../lean/HiddenQStructured.lean), assembled from proved intermediate results. A clean build using Lean 4.35.0 compiled all seven modules, audited 43 theorem declarations, and separately checked an unconditional witness of the exact original target. The witness uses only `propext`, `Classical.choice`, and `Quot.sound`; no admitted proof or new axiom is used. See the [machine-readable compiler and axiom report](report.json).

The registered theorem specification matches the version frozen for the earlier campaign. Its hypotheses and conclusion were not weakened to obtain a passing proof.

## What is proved

For the finite killed-kernel model, with admissible symmetric weights, a valid spanning zero-forcing sequence, known potential on the observed set, and exact positive-time first-hit observations through `2*T-1`, the specified reconstruction has all three original guarantees:

1. Its estimate equals the true potential on every recovered vertex.
2. Its squared error over hidden vertices is at most the sum of `(capacity(x)/2)^2` over unrecovered vertices.
3. If `forces.length < T`, the estimate equals the true potential at every vertex.

These are guarantees about the [Lean reconstruction specification](../../lean/HiddenQTarget.lean). The Python implementation follows this construction, but this work does not include a machine-checked equivalence between Python execution and the Lean definitions. The theorem concerns exact observations and zero-forcing observed sets; it does not establish a noisy-data guarantee or recovery for arbitrary observation sets.

## How the proof was restructured

| Layer | Checked argument | Source |
| --- | --- | --- |
| Finite sums | Congruence, zero sums, linearity, exchange of sums, delta selection, and splitting the unique outside contribution | [HiddenQFiniteSums.lean](../../lean/HiddenQFiniteSums.lean) |
| True walk moments | Orders zero and one, right multiplication recurrence, and symmetry | [HiddenQMoments.lean](../../lean/HiddenQMoments.lean) |
| Observations | First-hit renewal and correctness of the truncated boundary-moment table | [HiddenQRenewal.lean](../../lean/HiddenQRenewal.lean) |
| One forcing step | Known-row identity, cross-moment recovery, new diagonal, and invariant preservation through `H-2` | [HiddenQForcing.lean](../../lean/HiddenQForcing.lean) |
| Repeated forcing | List induction, containment, horizon arithmetic, coverage, estimate extraction, and error summation | [HiddenQPropagation.lean](../../lean/HiddenQPropagation.lean) |
| Final assembly | Supply actual proofs for every intermediate obligation and close the unchanged main goal | [HiddenQStructured.lean](../../lean/HiddenQStructured.lean) |

The central invariant says that the reconstructed table equals the true ordinary walk moments on the recovered set, for every order within the available horizon. Ordinary walk moments are kept distinct from first-hit probabilities. The renewal proof connects the two.

In one forcing step, the unique nonzero outside neighbour gives a single unknown term in the kernel row equation. The proof first isolates its cross moments, then uses symmetry to recover its diagonal. Cross moments consume one order; the diagonal consumes two. Four explicit cases cover old-old, new-old, old-new, and new-new entries of the enlarged table.

The propagation proof generalizes the current set, moment table, and horizon before inducting on the forcing list. The initial invariant is then discharged from the actual observations. Finally, the error proof uses exactness on recovered vertices and the checked midpoint bound elsewhere. No correctness assumption remains as an extra premise of the final theorem.

## Relationship to the agent campaign

The [capped CA/SA/verification-agent campaign](../q-campaign-20261130-overnight/report.md) stopped at 30 consumed iteration slots, with 47 reported model calls and 56 conservatively charged call slots. It supplied five new verified supporting results, plus the rechecked midpoint baseline. It did not submit a complete main-theorem proof.

This complete proof was developed afterward through assistant-directed modular proof work in response to the request to improve the proof structure. The retained live-model midpoint and monotonicity proofs were reused and freshly compiled. The new sum, moment, renewal, forcing and composition proofs are separately attributed to this development work. The original campaign outcomes have been preserved.

## Reproduce the verification

From the project directory:

```powershell
.\.venv\Scripts\python.exe -m workflow.check_hidden_q --main-theorem MathAILab.HiddenQProof.hidden_q_recovery --require-full --report workflow/runs/q-structured-proof-20261130/report.json
```

The [checker](../../check_hidden_q.py) regenerates the specification from the registered sources, copies the proof modules into a fresh temporary directory, compiles them in dependency order, audits their axioms, and checks a separate witness with type exactly `MathAILab.HiddenQRecoveryGoal`. It does not rely on workspace `.olean` files or saved success flags, and makes no model calls.

A [negative witness check](negative-witness-check.json) also verifies that the conditional assembly lemma cannot be accepted as the complete theorem. It records the match to the campaign's frozen specification.

## Next useful work

- Make the checked proof library available as explicitly attributed prerequisites in future agent experiments, so routine algebra does not consume the research budget again.
- Test the agent workflow on a genuinely new extension, recording separately what the agents discover and what is supplied to them.
- If the research target expands to approximate observations, formulate a separate stability theorem that accounts for error amplification by division through forcing-edge weights.
