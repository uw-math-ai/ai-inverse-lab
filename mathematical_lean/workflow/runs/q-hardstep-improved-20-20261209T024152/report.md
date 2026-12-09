# Hidden-q agent campaign report

Status: **stopped**. Stop reason: `stopped_by_user`.

Iterations reserved: **3 / 20**. Model calls reported: **2**; conservatively charged: **5 / 60**.

Campaign deadline (UTC): `2026-12-09T07:42:02.298067+00:00`. No new iteration starts after the deadline.

Interrupted or uncertain attempts consume their reserved iteration and up to three call slots. A reservation is saved before external work, and resume retains the original cap.

## Mathematical outcome

The full hidden-q theorem is not certified by this campaign.

Previously available proofs rechecked at campaign start: **0**. New targets verified in this campaign: **0**.

Last proof recheck: `2026-12-09T02:52:30.323052+00:00`. Saved JSON flags and agent claims are not accepted as verification receipts.

## Workflow

1. Recheck retained candidate proofs and their dependencies with Lean.
2. Select one unproved target whose dependencies are verified.
3. Reserve an iteration; run CA or repair, local Lean checking, then SA and VA where the proof interface permits review.
4. Save native run evidence and recheck candidate certificates before crediting progress.
5. After three unsuccessful attempts, reset strategy once. After two more, block that target and try an independent ready target.

## Dependency status

| Target | Status | Dependencies | Proof origin |
| --- | --- | --- | --- |
| q-hardstep-first-hit-renewal | ready | none | unproved |
| q-hardstep-boundary-renewal | waiting | q-hardstep-first-hit-renewal | unproved |
| q-hardstep-cross-recovery | ready | none | unproved |
| q-hardstep-forcing-step | waiting | q-hardstep-cross-recovery | unproved |
| q-hardstep-propagation | waiting | q-hardstep-forcing-step | unproved |
| q-hardstep-moments | waiting | q-hardstep-boundary-renewal, q-hardstep-propagation | unproved |

## Research question and supplied context

Prove the hard steps of the zero-forcing hidden-q recovery yourself: the first-hit renewal identity, correctness of the observed boundary-moment table, the single forcing step, its induction along a forcing list, and finally that the implemented reconstruction has correct moments from exact observations.

Ablation of the 2026-12-07 campaign. The known Python algorithm, its unchanged Lean definitions and a reduced assistant-developed library are supplied. Renewal, the single forcing step and the propagation induction are withheld and are agent targets.

Supplied foundational theorem declarations: **25**. These are provided context and are not counted as new agent proofs.

Recovery-target proof bodies and the completed reference solution are withheld from model prompts.


## Operational corrections

- 2026-12-09T02:53:21.514862+00:00: Stopped at the user's request after two renewal attempts produced no Lean proof (output cap, then prose only). Resumable with the original caps.

## All iterations

| Iteration | Target | Strategy | Run status | Lean at the time | Calls | New verified targets | Native evidence |
| ---: | --- | --- | --- | --- | ---: | --- | --- |
| 1 | q-hardstep-first-hit-renewal | initial | failed | not recorded | 1 | none | [run](attempts/20261209T024203-multi-d6bb3e3caf/report.md) |
| 2 | q-hardstep-first-hit-renewal | repair | failed | not recorded | 1 | none | [run](attempts/20261209T024714-multi-f6079545fa/report.md) |
| 3 | q-hardstep-first-hit-renewal | repair | interrupted | not recorded | unknown | none | none |

## Representative iterations

### Iteration 1: q-hardstep-first-hit-renewal

Strategy: **initial**. Roles recorded: CA.

CA exceeded its output cap; partial response was preserved.

[Saved request](attempts/001.request.json) · [Saved result](attempts/001.result.json)

**Exact formal target:** `MathAILab.FirstHitRenewalGoal`.

[Native workflow report](attempts/20261209T024203-multi-d6bb3e3caf/report.md) · [Native summary](attempts/20261209T024203-multi-d6bb3e3caf/summary.json) · [repair-memory.json](attempts/20261209T024203-multi-d6bb3e3caf/repair-memory.json)

**CA/Repair:** no completed proposal was saved in the native summary.

**Actual Lean result at this iteration:** `not reached`. 

**Execution interruption:** CA exceeded its output cap; partial response was preserved.

**SA:** no completed assessment; consult the recorded roles and execution status above.

**VA:** no completed decision was recorded.

**Next attempt on this target:** iteration 2 (repair).

No delivered diagnostic could be extracted from that attempt's saved request; the report does not infer delivery.

### Iteration 3: q-hardstep-first-hit-renewal

Strategy: **repair**. Roles recorded: none yet.

Stopped at the user's request while a model request was in flight; one call may have been billed.

[Saved request](attempts/003.request.json)

No native summary is available for this reservation; it is not counted as a completed proof.

## Remaining work

- `q-hardstep-first-hit-renewal`: ready; dependencies: none.
- `q-hardstep-boundary-renewal`: waiting; dependencies: q-hardstep-first-hit-renewal.
- `q-hardstep-cross-recovery`: ready; dependencies: none.
- `q-hardstep-forcing-step`: waiting; dependencies: q-hardstep-cross-recovery.
- `q-hardstep-propagation`: waiting; dependencies: q-hardstep-forcing-step.
- `q-hardstep-moments`: waiting; dependencies: q-hardstep-boundary-renewal, q-hardstep-propagation.
