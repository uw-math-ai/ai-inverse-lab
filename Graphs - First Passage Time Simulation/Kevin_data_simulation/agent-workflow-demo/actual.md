# Goal
Our final research question is as follows written in the GraphRandonWalk absorption pdf:
Let B ⊂X be a “nice” set of vertices that can be observed (we will determine what “nice” means
later). We are interested in the following question:
Given (X,E,w,q|B ) and the data r|Z2T\{0}×B×B for some T < ∞, how can we design an
algorithm to compute q|X\B ? Moreover, if q is the ground-truth potential that generates the data,
and the algorithm reconstructs  ̃q, can we bound the difference ∥ ̃q −q∥by an explicit decay rate in
T?

# Current
We have a great workflow, but issues appear on graph implementation and lean proofs, resulting in the failed runs.

# Now
Resolve the failed runs, so that claims could be made about the claim.

## Required research workflow

Use the CA, SA, and verification-agent workflow to develop and repair claims about the full hidden-q problem. Feed executed checks, objections, and retained verified milestones into later CA revisions. Inspect and use the observations in [forwardSimulation](forwardSimulation), distinguishing known boundary data from hidden ground truth. Deterministic reconstruction code and tests are tools for this workflow, not replacements for agent research. Keep the 30-iteration cap and show all roles, tool results, scores, and remaining gaps in the dashboard.

The active scoped integration is `q-hidden-zero-forcing-v1` in the original CA/SA/verification-agent workflow. It fixes zero-forcing B as the sufficient condition, exact observations, the reconstruction, and the finite-horizon squared-error bound. The earlier `q-hidden-potential-research` benchmark and its runs remain available as historical open research. See [workflow/README.md](workflow/README.md).

## Constructive result implemented

See [the recovery theorem and proof](workflow/q_recovery_theorem.md). One sufficient meaning of “nice” is that B is a zero-forcing set. The algorithm propagates boundary occupancy moments and recovers one hidden diagonal per forcing step. With m hidden vertices, exact recovery is guaranteed for T >= m+1. For shorter horizons, the midpoint estimate on unrecovered vertices has an explicit squared Euclidean error bound equal to one quarter of the sum of their squared admissible capacities.

[The inverse implementation](workflow/q_zero_forcing.py) accepts known weights, B, q restricted to B, and first-passage observations only. [The validation run](workflow/runs/q-recovery-f746bfe8b286/report.md) passed 30 reconstruction/error-bound cases. [Lean component proofs](workflow/lean/ZeroForcingRecovery.lean) verify seven recovery/renewal/horizon statements. The complete probability-space argument and real Euclidean bound are not yet fully formalized in Lean; the report does not label the full graph theorem Lean-certified. This is a sufficient-condition result, with no novelty claim.

## Executable scoped target and bounded repairs

[HiddenQTarget.lean](workflow/lean/HiddenQTarget.lean) now defines the full finite killed-kernel recurrence, positive-time first-hit observations, boundary renewal, zero-forcing reconstruction, and squared-error conclusion. Its complete target elaborates in Lean and can receive a certificate through the existing checker. **The target is unproved.** This is a finite-kernel formulation, not a separate measure-theoretic construction of a probability space.

The [scope controller](workflow/q_scoped.py) records excluded critic demands without letting general non-peeling B or noisy-data extensions block this sufficient-condition theorem. In-scope objections remain unconfirmed until checked. Three iterations without new checker evidence trigger one fresh strategy; two further unsuccessful attempts stop the run with a checkpoint. Newly verified components and the first entry into the main Lean compiler count as evidence; paraphrases and repeat certificates do not. The absolute cap remains 30 iterations.

OpenRouter is configured with `openai/gpt-5.1` for CA, SA and verification advice. After explicit approval of the project-data transmission, the [one-iteration live test](workflow/runs/20261130T083754-multi-f8b4bb95ad/independent-audit.md) completed all three model roles and one simulator request. The critic stayed within scope. A host proof-wrapper defect was fixed and the same arithmetic component proof then passed a separate local Lean recheck. The full target remained unproved at the end of that one-iteration smoke test.


## Twenty-iteration-cap campaign

The [OpenRouter campaign report](workflow/runs/20261130T085105-multi-bf51389f96/independent-audit.md) records six consumed iteration slots: five complete CA/SA/verification-agent cycles and one truncated repair. The stagnation controller stopped early after its bounded strategy reset. Sixteen model calls and one numerical probe executed; no new component or full theorem was verified. The run exposed syntax, indentation and ordered-field proof-construction weaknesses. A separate local indentation recheck also failed at the nonnegative-product subgoal. The next step is to improve formalization and useful compiler feedback before spending another long campaign.

## Proof interface repaired

The [fixes and validation report](workflow/runs/20261130T094211-multi-8d24c34bed/independent-audit.md) records accepted ordinary Lean syntax, audited formatting normalization, structured proof steps, exact subgoal feedback, and a checked core multiplication-lemma signature. Scoped runs now check proofs before critique/advice and defer those model calls when the submission needs an interface repair. Original proposals and historical run outcomes are preserved.

All five earlier submitted midpoint proofs now reach their mathematical obligation in Lean. An explicit multiplication-lemma application repairs the earlier iteration-5 proof locally. More importantly, the live model's first attempt with the new interface also passed the midpoint theorem and its axiom audit; see [the checked component](workflow/runs/20261130T094211-multi-8d24c34bed/midpoint-component.lean). The two-iteration integration check completed one full cycle; its second SA request failed through OpenRouter, with the verified component retained. The complete hidden-q theorem remains unproved.

## Dependency campaign

The [current campaign report](workflow/runs/q-campaign-20261130-overnight/report.md) is the authoritative live status for the requested capped run. The new [proof-obligation catalog](workflow/q_obligations.py) exposes 26 exact targets and their dependencies, including occupancy/renewal, the horizon-limited single forcing step, propagation, reconstruction, error summation and final assembly. Supporting proofs are rechecked before they become usable named Lean theorems. The final theorem statement is unchanged.

The campaign has a persistent cap of 30 iterations and 90 model-call slots. It imports the already verified midpoint result as a baseline, tries only dependency-ready targets, switches strategy after bounded failures and reports verified progress separately from unfinished mathematics. Every attempt has native CA/SA/verification and compiler records. Operational corrections, including the initial deadline delay and namespace fix, remain recorded without resetting the iteration budget.

## Complete structured Lean proof

The current proof status supersedes the historical incomplete-proof statuses above: **the original `MathAILab.HiddenQRecoveryGoal` is now proved in Lean**. See [the complete verification report](workflow/runs/q-structured-proof-20261130/report.md) and [the final assembly](workflow/lean/HiddenQStructured.lean). A clean Lean 4.35.0 build checked seven modules, 43 theorem declarations, and an exact main-theorem witness using only standard foundational axioms.

The new proof establishes first-hit renewal, correct boundary moments, the single forcing step with its two-order horizon loss, repeated propagation, potential reconstruction, the squared-error bound and full recovery. The theorem statement is unchanged. This was assistant-directed proof restructuring after the 30-slot campaign; the campaign's five new supporting results and incomplete main proof remain recorded as historical outcomes.

This certifies the finite-kernel Lean specification under exact observations and a valid zero-forcing sequence. Python-to-Lean implementation equivalence and noisy-data stability are separate tasks. Reproduce the clean check with `python -m workflow.check_hidden_q --require-full` using the project's environment.
