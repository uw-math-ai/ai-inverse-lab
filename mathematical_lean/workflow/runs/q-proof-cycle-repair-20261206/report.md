# Proof cycle repair and validation

## Result

The dependency proof cycle now preserves previous proofs and reviewer feedback across revisions, strategy resets, and review-stage failures. The host supplies the fixed Lean declaration and checks submitted proof bodies. SA receives the actual Lean result and a proof diff. Complete repairs suggested by SA are checked separately before their outcome is passed to VA and the next CA.

This improves the reliability of the cycle's input, memory and feedback. It does not guarantee that every model-generated proof is valid or that every criticism is correct.

## Changes

- Added target- and specification-bound checkpoints after the author submission, Lean check, SA review and VA review. Historical completed summaries are still supported.
- Strategy resets now retain the previous proof. A prior attempt that reached Lean remains available when a newer attempt fails input validation.
- CA receives the previous proposal, compiler errors, SA critique, VA advice, recent failure history, and checked dependency signatures.
- SA receives a host-computed proof diff and the preceding feedback. Quoted objections are marked as located or unlocated; a matching quote is not treated as proof of correctness.
- SA may supply a complete `repair_certificate`. Lean checks it against the same frozen goal and axiom policy. Its result remains separate from the author's submitted proof. Snippets without a certificate remain untested advice.
- Corrected ordinary Lean syntax handling for typed local lemmas, quantified binders, product types, multiline type annotations and closed logical projections. Command and metaprogramming restrictions remain in place.
- Added reproducible integration tests and a bounded live repair-check command. The original theorem statements and prior campaign limits were unchanged.

Implementation: [repair memory](../../q_proof_memory.py), [campaign adapter](../../q_campaign_adapter.py), [proof input language](../../proof_language.py), [integration tests](../../tests/test_q_proof_cycle.py).

## Evidence

### Unmodified historical agent proof

The proof submitted at iteration 30 of the original campaign was rejected by the input validator. After the syntax fixes, the **same proof verifies in Lean**, with an empty axiom list. No replacement proof was supplied.

- [Independent recheck](historical-recheck.json)
- [Retained model proof in its checked context](retained-model-proof.lean)

The original campaign record was preserved; this is a separate recheck.

### Persisted repair integration tests

Scripted model transports with the real Lean compiler successfully exercised:

1. A mathematically failing CA proof receives SA and VA feedback; a later repair loads that feedback after a restart and strategy reset, and passes Lean.
2. An SA interruption preserves the CA proof and compiler result.
3. A VA interruption preserves the completed SA critique.
4. A newer invalid submission does not erase an earlier attempt that reached Lean.
5. Other targets and changed specifications are excluded from the repair history.
6. A correct SA repair verifies separately and is passed to VA and the next CA without retroactively certifying the original failed proof.
7. An incorrect SA repair is reported as failed to VA.
8. Ordinary typed proof structures pass, while unsafe commands and local names used as unauthorized tactics are rejected.

These tests establish software behavior, not autonomous model success rates.

### Live model check

The [live check](../20261207T003056-proof-cycle-check-8486d7f56a/report.md) used GPT-5.1 through OpenRouter, with an old failed finite-sum exchange proof and its independently rechecked linearity prerequisite. No reference solution was supplied. It completed **two iterations and six model calls**.

| Iteration | Input accepted by checker | CA proof result | SA and VA | Next-attempt memory |
| --- | --- | --- | --- | --- |
| 1 | Yes | Failed at a zero-sum induction step | Both completed | Saved |
| 2 | Yes | Same mathematical obligation remained open | Both completed | Saved |

The second CA received the first proof, exact compiler error, SA critique and VA advice, and changed the proof. The remaining goal involved `0 + List.foldr ... = 0`; the model's edits did not discharge it. SA identified that failure but recommended an ineffective simplification.

This live result motivated the separately checked SA repair-certificate path. That final extension was validated locally with real Lean and scripted reviewer outputs; it has not yet been evaluated in a new live campaign. The two-attempt live budget was not extended.

## Current interpretation

The proof-memory and review-routing behavior is implemented and tested. The live check demonstrates that ordinary proof attempts reach Lean and that feedback reaches the next author. It does **not** demonstrate successful autonomous repair of this finite-sum lemma or rediscovery of the full hidden-q proof.

The separately developed complete hidden-q proof remains available and unchanged. The next live evaluation should measure whether CA uses the compiler-checked SA repair evidence to close an obligation, with supplied proofs and model contributions recorded separately.

## Reproduce

From the project directory:

```powershell
.\.venv\Scripts\python.exe -m unittest workflow.tests.test_q_proof_cycle workflow.tests.test_proof_induction -q
```

For a new, explicitly bounded live check using the existing configured account:

```powershell
.\.venv\Scripts\python.exe -m workflow.q_cycle_smoke --source-campaign workflow/runs/q-campaign-20261130-overnight --attempts 2
```
