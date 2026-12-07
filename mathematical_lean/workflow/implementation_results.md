# Guided workflow implementation and validation

29 November 2026, Pacific time.

## Current status

The first implementation of the priority order is available through the CLI and running dashboard. It adds a separate formalizer, bounded local Lean search, selective critique, stagnation routing, and checked reuse of declared supporting lemmas. The original classic pipeline remains selectable.

**The final controller has now verified a fresh live two-measurement theorem in one iteration and two model calls.** It also verified a cancellation proof and a counterexample in offline replays of saved model outputs. The earlier 19 completed live development iterations produced no verified final certificate; their records and scores were preserved. The implementation phase therefore finished at 20 completed proof iterations. One fresh success and two development replays do not establish a general success rate.

## Implemented changes

| Priority | Delivered behavior | Main implementation |
| --- | --- | --- |
| Formalization | A separate FA role returns a structured list of allowed tactic steps. The server renders the certificate, retains the author's original prose, and checks the fixed target. FA receives its previous plan and actual diagnostics on later attempts. | [schemas.py](schemas.py), [formalization.py](formalization.py), [guided.py](guided.py) |
| Local proof search | At most three generated prefixes are checked, either alone, with `grind`, or with `assumption` after a completed nested proof block. The renderer supplies the missing assignment for a typed `have` with structured children. Only a proof that passes the unchanged target and axiom audit is retained; the complete plan and all checks remain recorded. Added automation is explicitly labelled. | [guided.py](guided.py), [formalization.py](formalization.py) |
| Failure routing | Interface failures go to formalization. Eligible mathematical arguments receive selective skeptical review when budget remains. Two repeated final blockers trigger one alternative strategy; repeated failure in that branch stops the run. Every model role consumes the existing shared call budget. | [formalization.py](formalization.py), [guided.py](guided.py) |
| Critique calibration | Guided objections require an exact disputed claim and a proposed validation test. A separate four-case command measures verdict precision, recall, false objections, and abstention coverage, with labels withheld from the model. | [critique.py](critique.py) |
| Attribution and records | Author, formalizer, skeptic, adviser, and final checker outcomes are kept separate. A formalizer's success does not automatically upgrade the author's original certificate score. Checked attempts survive a later role-call failure. | [agent_evaluation.py](agent_evaluation.py), [runtime.py](runtime.py) |
| Checked lemma reuse | Optional persistent storage accepts only fresh in-process verification receipts. Retrieval is restricted to declared supporting targets, excludes the current target, checks packet fingerprints, and reruns Lean. Retrieved proofs can be inlined into a new proof and the composed target is checked again. | [lemma_memory.py](lemma_memory.py), [ledger.py](ledger.py) |
| Composition example | A separate affine-composition target can use a saved affine-injectivity lemma. The original five-task development suite remains intact. | [research_suite.py](research_suite.py) |
| Research contract | Version two restores unit masses and time step, known q on B, observation times 1 through 2T−1, hidden-potential reconstruction, and the finite-horizon error objective. Version one remains available. | [q_problem_v2.json](q_problem_v2.json), [q_problem.json](q_problem.json) |
| Dashboard | Guided/classic selection, formalizer model override, optional lemma reuse, routing reasons, and a separate formalizer card and score column. OpenAI is selected when a key is configured. | [app.js](web/app.js), [dashboard.py](dashboard.py) |

The verifier still owns the theorem and hypotheses. Model-generated code goes through the existing restricted proof language, compiler limits, and axiom audit. Neither a critique nor a serialized success flag can certify a proof.

## Validation results

### Automated and browser checks

- The most recent full regression run executed 110 tests: **107 passed** and three existing symbolic-link tests errored while creating fixtures because Windows denied the required privilege (`WinError 1314`). The production protections were not removed or weakened.
- After the final renderer and local-search changes, **all 13 focused guided-workflow tests passed**, using the real pinned Lean compiler.
- Those tests cover separate role credit, unchanged author prose, hard call budgets, selective critique, one alternative branch, provider-failure preservation, structured-plan validation, verified prefix selection, memory tampering, and actual composition using a rechecked lemma.
- Three unrelated Lean interface examples compile successfully.
- The browser check confirmed the new launch controls, the formalizer result card, the separate formalizer score column, and the guided execution banner. The local dashboard remains available at [127.0.0.1:8766](http://127.0.0.1:8766/).

See [test_guided.py](tests/test_guided.py) for the new regression cases. The full test runner's three environment failures are not represented as passing assertions.

### Live development diagnostics

These experiments informed the implementation in sequence. They are different development configurations, not a clean statistical ranking of architectures or models.

| Configuration | Completed proof iterations | Workflow model requests | Observed outcome |
| --- | ---: | ---: | --- |
| Separate formalizer with free-text certificates, GPT-4o mini | 6 | 12 | All final certificates rejected before Lean |
| Structured plans before prefix checking, GPT-4o mini | 6 | 12 | Four attempts reached Lean but failed; two rejected |
| Counterexample task with prefix checking, GPT-4o mini | 2 | 5 | Two compiler failures; another run stopped on an output-length exception before completing an iteration |
| GPT-4.1 mini formalizer override | 4 | 8 | All final certificates rejected; unavailable lemma names remained a blocker |
| GPT-5 mini access diagnostic | 0 | 1 | Provider denied access pending organization verification; no proof attempt completed |
| Separated FA prompt and prior-feedback handoff, mixed models | 1 | 2 | The plan introduced the right hypotheses but still used unavailable lemmas |
| Final controller on the two-measurement theorem, mixed models | 1 | 2 | **Verified** with bounded local search; author score 1, formalizer score 3, tool assistance explicitly recorded |
| **Total** | **20** | **42** | **13 rejected final attempts, six compiler failures, one verified live final proof** |

There were also **four live critic-calibration requests**, bringing the implementation-validation request count to 46. All four verdicts matched the development labels: two valid arguments accepted and two invalid arguments rejected. The original false-objection case was included. This is a useful calibration check, not evidence of general critic reliability or independent validation of every explanation. [Calibration report](runs/calibration-de60ecbc8ac4/report.md)

The recorded usage totals were 103,047 input and 12,871 output tokens for GPT-4o mini, plus 17,774 input and 1,905 output tokens for GPT-4.1 mini. At published uncached rates, those recorded tokens amount to approximately **$0.0333**. Two failed requests lack ordinary usage records, so this is not a complete invoice total; cached input may also reduce charges. [GPT-4o mini pricing](https://developers.openai.com/api/docs/models/gpt-4o-mini), [GPT-4.1 mini pricing](https://developers.openai.com/api/docs/models/gpt-4.1-mini)

The model pages label these older models deprecated, although the account accepted their requests. The GPT-5 mini request was refused with an organization-verification requirement. No account settings were changed.

### Offline replay after the final search change

The saved model outputs were replayed verbatim through the final controller with no new API requests:

| Saved task | Original live outcome | Final-controller replay |
| --- | --- | --- |
| Cancellation repair | Rejected for unavailable lemma names | **Verified**, using the model's introduction step followed by bounded `grind` automation |
| Sum counterexample | Compiler failures | **Verified** on its second replayed attempt, after rendering the nested witness proof and completing with `assumption` |

The successful proof was:

```lean
intro K inst a b c x y ha hc h
grind
```

This is **tool-assisted proof construction**, not an unmodified model certificate or a new mathematical discovery. The cancellation case retained a useful introduction prefix. In the counterexample case, the first incorrect witness remained rejected; the later valid witnesses `1,1,0,2` became a checkable nested proof, and `assumption` used that proved existence statement to close the goal. No reference proof was supplied to the replayed model outputs. Both axiom audits passed, and the original live runs were not rescored. [Full replay evidence](runs/guided-validation-20261129/replay.json)

### Fresh live acceptance check

The final controller was then run once on `bench-two-measurements`, with GPT-4o mini as author, GPT-4.1 mini as formalizer, lemma reuse disabled, and a two-call cap. Lean checked the target with the nonzero determinant hypothesis and standard axioms. The accepted proof used the model's introduction step followed by bounded `grind` automation. The original author certificate remained scored 1; the assisted formalization was scored 3. No reference proof or retrieved lemma was supplied. [Fresh verified run](runs/20261130T015033-single-e10d98a8bb/report.md)

## How to use it

From the project root in PowerShell:

```powershell
# Local compiler checks; no API generation.
.\.venv\Scripts\python.exe -m workflow.response_call formalization-check

# Live guided run, at most four model calls, including the formalizer.
.\.venv\Scripts\python.exe -m workflow.response_call run --backend openai --pipeline guided --mode single --model gpt-4o-mini --formalizer-model gpt-4.1-mini --benchmark bench-product-repair --rounds 2 --max-output-tokens 4096 --stop-on-verified

# Four live mathematical verdicts with evaluator-owned labels.
.\.venv\Scripts\python.exe -m workflow.response_call calibrate-critic --model gpt-4o-mini

# Read the non-executable research contract.
.\.venv\Scripts\python.exe -m workflow.response_call research-contract --version 2
```

Use `--pipeline classic` for the previous fixed loop. Use `--reuse-lemmas` explicitly for transfer experiments; it is off by default for isolated comparisons. The checked-memory test demonstrates genuine lemma composition, but it does not imply a live model has learned a reusable library. Further instructions are in [README.md](README.md).

## Remaining work and next decision

1. **Formalization reliability remains the next acceptance gate.** The final controller succeeds on two recorded development cases and one fresh live task. Broader held-out live evaluation with repeated trials is still needed. The improvements were informed by the replay examples, so they cannot establish a general success rate.
2. **Evaluate an accessible reasoning-capable model under a fixed budget.** A larger role model is a separate experimental variable. The denied GPT-5 mini request must not be counted as a reasoning failure.
3. **Expand the typed proof interface and proof-state feedback deliberately.** The current renderer and three local checks are a bounded first version; they are not a full Lean REPL or unrestricted search engine.
4. **Broaden critic calibration beyond four transparent fixtures.** Use held-out mathematical families and independent labels; retain causal comparisons with checker-only feedback.
5. **Extend decomposition beyond declared dependencies.** The current implementation safely reuses registered supporting targets. Open-ended subgoal generation, statement review, Mathlib retrieval, and training are not implemented.
6. **Start the graph curriculum under contract version two.** Killed-walk semantics, renewal identities, identifiability, reconstruction, and finite-horizon error remain open mathematical obligations. The workflow upgrade does not claim a solution to hidden-q recovery.

The final model-generated output, assisted proof, test result, and research claim now have separate records. That separation makes the next experiments easier to interpret and prevents an improvement in formatting or tool use from being reported as a new mathematical result.

## Detailed evidence

- [Implementation validation metrics](runs/guided-validation-20261129/metrics.json)
- [First guided comparison](runs/comparison-4285bb4946f4/comparison.md)
- [Structured-plan comparison](runs/comparison-3a4dc790bfa0/comparison.md)
- [Counterexample comparison](runs/comparison-72da944b82dc/comparison.md)
- [Formalizer model-override comparison](runs/comparison-825809fc8f29/comparison.md)
- [Reasoning-model access diagnostic](runs/20261130T012759-single-968704c727/report.md)
- [Last live formalization diagnostic](runs/20261130T012926-single-8afdf88cea/report.md)
- [Fresh verified two-measurement run](runs/20261130T015033-single-e10d98a8bb/report.md)
