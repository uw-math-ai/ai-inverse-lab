# Final q recovery campaign analysis

The agents produced a proof of the exact full recovery target, independently rechecked with all supplied and agent-proved prerequisites.

Consumed 20/20 iteration slots; 35 reported model calls and 44 conservatively charged call slots.

Freshly verified campaign targets: 6. Supplied foundational theorems: 41; these are not agent discoveries.

Original in-cycle checker outcomes: failed: 9, no completed check: 4, rejected: 2, verified: 5.

This evaluates proof construction for the supplied algorithm and exact-data zero-forcing assumptions. It does not establish Python-to-Lean execution equivalence or noisy-data stability.

## The three requested measures

| Measure | Observed evidence | Result |
| --- | --- | --- |
| Successful repairs after compiler feedback | Iterations 8 to 9, 10 to 11, 17 to 18, and 19 to 20 changed a failing proof into a Lean-verified proof. The saved next-attempt memory contains the preceding compiler error. | Demonstrated |
| Accumulation of verified lemmas | Error summation (9), moment correctness (11), reconstruction on recovered vertices (12), the algorithm error bound (13), and full recovery (18) became checked dependencies for final assembly (20). | Demonstrated |
| Final assembly passes Lean | Iteration 20 closed exactly `MathAILab.HiddenQRecoveryGoal`. A fresh standalone compilation of the exported proof also passed the axiom audit. | Demonstrated |

### Representative final repair

Iteration 19 introduced too few typeclass binders: the variable named `w` was actually bound to the ordered-ring instance. Lean reported that it expected a graph matrix. SA proposed a complete proof adding the missing field-instance binder; the checker verified that suggestion separately. Iteration 20 received the compiler error, SA critique and checked repair, then submitted an identical normalized tactic body. Lean verified the CA revision as well.

### Important accounting details

Iteration 9's proof was verified before its review cycle was interrupted and was retained/rechecked. Iteration 13's proof passed Lean although its SA response was invalid. Those are proof successes with incomplete review cycles, not fully completed CA/SA/VA cycles. Iterations 14?17 needed syntax repairs before the full-recovery proof passed at 18.

The campaign consumed exactly 20 reserved slots, including interruptions. It recorded 35 model calls and charged 44 call slots conservatively, below the 60-call ceiling. Forty-one foundational theorems and the algorithm were supplied; the six recovery/assembly reference proofs were withheld. Host-side validator fixes and restarts were necessary. This establishes success for this assisted campaign, not a general success rate or autonomous algorithm discovery.

- [Machine-readable evidence for the three measures](three-signals.json)
- [Complete agent-generated proof in its checked context](checked-proofs/q-algorithm-main.lean)
- [Fresh standalone compiler and axiom check](final-standalone-check.json)

## Target results

| Target | Final status |
| --- | --- |
| q-algorithm-moments | verified |
| q-algorithm-reconstruction | verified |
| q-algorithm-error-sum | verified |
| q-algorithm-error | verified |
| q-algorithm-full | verified |
| q-algorithm-main | verified |

## Final attempt

Iteration 20: `q-algorithm-main`. Lean verified the fixed formal target with only standard foundational axioms. Claims beyond that target and the prose/model interpretation require separate review.

## Interpretation

A verified supporting lemma is not a proof of the whole algorithm. The main result is credited only when the fixed main target has a fresh Lean receipt. SA/VA agreement alone is not certification.

This run used supplied foundational mathematics. The reference recovery/assembly proofs were withheld; the report distinguishes provided context from new agent results.

[Detailed workflow, representative outputs, compiler diagnostics and proof exports](report.md)
