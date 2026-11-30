# Lean verifier

Checks an **agent workflow** (and optionally a recorded run of it), a **Lean proof**, or **every Lean proof found in
text other agents wrote** (`scan` mode), and lets the Lean 4 kernel decide. Other agents can also start it themselves;
see [Working with other agents](#working-with-other-agents). The three layers follow Lean4Agent ([arXiv:2606.06523](https://arxiv.org/abs/2606.06523)). It makes no model
calls and incurs **no charges**.

| Layer | `workflow` mode | `proof` mode |
|---|---|---|
| 1 | Every node is reachable and can finish; promises concern only declared writes | Text gate; the statement elaborates |
| 2 | Every precondition holds on **every** path; contracts are satisfiable; goals are met, verified and retryable; independent steps are isolated | Statement not found false, vacuous or trivial; the proof compiles |
| 3 | The recorded run follows the graph and keeps each contract; the first broken step is named | The compiled proof is replayed through the kernel, must prove exactly the given statement, and may use only `propext`, `Classical.choice`, `Quot.sound` |

## Before the first run: supplying Lean

The runtime image has no Lean, and the toolchain does not fit in the 64 MiB scratch space. The agent never downloads
it. Without Lean it exits 3 with verdict `unavailable`. Supply **Lean 4.35.0** in one of two ways:

1. **Runtime image (recommended).** Ask the operator to add it so that `lean` is on `PATH`.
2. **Dataset.** Download `lean-4.35.0-linux.zip` from the official Lean releases, extract it, and run
   `python tools/make_bundle.py <extracted folder> <output folder>`. It must print the digest in `toolchain.json`.
   Put the output folder (about 2.1 GiB) in the lab's `datasets/` folder and select it at launch. The agent hashes the
   dataset and runs it only if it matches that digest exactly.

Route 2 is **not yet tested on the platform**. It needs dataset mounts to allow execution. If OneDrive drops the
executable bit, the agent starts Lean through the system's dynamic loader, which is also untested there.

Mathlib is not included, so only core Lean (`Init`, `omega`, `simp`, `grind`, ...) can be used, and submissions cannot
import anything. Results about real numbers need Mathlib and are out of reach for now.

## Working with other agents

**After a run, with no change to the other agent.** Save its outputs as a shared dataset, then run this agent with
`{"mode": "scan", "folder": "<dataset>"}`. Only Lean the agent saved can be found, and most agents do not save their
model replies.

**During a run.** Add [`agents/shared/lean_verify.py`](../shared/lean_verify.py) to the agent:

```python
import lean_verify                                  # needs agents/shared on sys.path

lean_verify.capture(reply, source="critic")         # after each model reply
result = lean_verify.verify_captured()              # between rounds, or before the agent exits
prompt += lean_verify.feedback(result)              # Lean's errors, so the model can try again
if lean_verify.proved(result): ...

result = lean_verify.verify_proof(statement, proof) # best: your code fixes the statement
```

- The calling agent needs a `"swarm"` section in its `agent.json`. Verification is one subagent on an approved server,
  with no network and no credential. If Lean comes from a dataset, select that dataset when launching the calling agent.
- Without `swarm`, or inside a subagent, `capture` still saves Lean text to `lean_proofs/` in the outputs for a later scan.
- Any failure to verify gives verdict `unavailable`, which never counts as proved. Replies over the 10 MiB capture limit
  are listed in `lean_proofs/NOT_CAPTURED.txt`.
- A provider's hidden reasoning never reaches the agent's code, so it cannot be captured.

**What scan mode reads.** Fenced Lean blocks, LaTeX listings, loose theorems and `.lean` files, in `.md`, `.txt`, `.log`,
`.tex`, `.json`, `.jsonl` and YAML. Blocks in one text may build on earlier accepted ones. Comments and `#check`-style
lines are removed, and `lemma` and `example` become `theorem`, before checking. The file checked is kept in `checked/`.

| Status of a piece | Meaning |
|---|---|
| `verified` | Kernel accepted every theorem, standard axioms only. The statement shown is printed from the kernel |
| `failed` | Lean did not accept it |
| `superseded` | Failed, but the same name and statement were proved later in the same file |
| `incomplete` | Uses `sorry` |
| `unsupported` | Imports a library or seems to need Mathlib |
| `refused` | Uses constructs the text gate does not accept |
| `unclear` | A fragment, loose or cut-off text that did not compile |
| `inconclusive`, `not_checked` | Out of time or memory; over a limit |
| `no_theorem` | Definitions only |

The authors also chose the statements, so the best scan verdict is `verified_needs_review`. Theorems that rest on the
author's own definitions, or have contradictory hypotheses, are flagged.

## Inputs

| Field | Mode | Meaning |
|---|---|---|
| `mode` | | `workflow`, `proof` or `scan` (required, inline or in `file`) |
| `workflow` | workflow | The workflow, described below (required) |
| `trajectory` | workflow | A recorded run (optional) |
| `statement` | proof | Trusted Lean proposition (required) |
| `proof` | proof | Untrusted tactic block, what follows `by` (required) |
| `preamble`, `lemmas` | proof | Trusted definitions; untrusted helper lemmas |
| `text`, `folder` | scan | Text to scan; `<dataset>` or `<dataset>/<folder>` to scan. At least one |
| `max_pieces` | scan | 1-500, default 60. Further pieces are reported as `not_checked` |
| `file` | all | `<dataset>/<path>` of a JSON or YAML file with these fields; inline fields take precedence |
| `lean_timeout_seconds` | all | Limit for each Lean call, 10-1800, default 120 (at most 300 in scan mode) |

Samples: [`inputs/proof.json`](inputs/proof.json), [`inputs/workflow.json`](inputs/workflow.json), [`inputs/scan.json`](inputs/scan.json). A short one:

```json
{"mode": "proof", "statement": "∀ a b : Nat, a + b = b + a", "proof": "intro a b\nomega"}
```

### Workflow format

- `parameters`: object from variable to predicates that hold at the start.
- `nodes`: each has an `id` and optionally
  - `context`: `step` (sees the conversation history, default) or `task` (isolated);
  - `reads`, `writes`: variable names. A written variable keeps no earlier facts;
  - `requires`, `ensures`: object from variable to predicates;
  - `needs_info`, `gives_info`: information carried only by the conversation history;
  - `achieves`, `verifies`: goal names; `instruction`: free text, not interpreted.
- `edges`: `[from, to]` pairs; branches and loops are allowed. `entry` defaults to the first node, `exits` to nodes
  with no outgoing edge.
- `goals`: `{"name", "verified", "retry"}`. A goal must be achieved on every path. `verified`: a *different* step must
  verify it before any exit. `retry`: each verifier has a path back to a step that achieves it.
- `independent`: lists of nodes that must not influence each other.

Predicates: `present`, `string`, `number`, `integer`, `boolean`, `list`, `object`, `non_empty`, `{"range": [lo, hi]}`,
`{"one_of": ["a", "b"]}`, `{"fields": {"key": predicate}}`, `{"all_items": predicate}`, `{"claim": "free text"}`. Use a
list for several at once. Lean propagates a `claim` but cannot decide it, so it is listed for a human.

A trajectory is `{"initial": {var: value}, "steps": [{"node": id, "writes": {var: value}}], "complete": true}`.
Limits: 200 nodes, 4,000 facts, 500 steps. Parallel branches and sub-workflows are not modelled.

## Outputs

- `result.json`: verdict, every check, axioms, canary results.
- `report.md`: the same for a reader.
- The exact Lean sources checked: `Check.lean`, or `LVSpec.lean` and `LVSubmission.lean`, or
  `checked/` (the first 80 pieces).

| Verdict | Exit | Meaning |
|---|---|---|
| `verified` | 0 | Every check passed |
| `verified_needs_review` | 0 | Passed, with claims or warnings to read |
| `partial` | 0 | Scan: nothing failed, but some Lean could not be settled |
| `no_proofs_found` | 0 | Scan: nothing to verify |
| `rejected` | 0 | A check failed. **The run still "succeeds": read the verdict.** A rejected proof does not refute its statement |
| `invalid_input` | 2 | Nothing verified |
| `unavailable` | 3 | No usable Lean; nothing verified |
| `inconclusive`, `self_check_failed` | 4 | Nothing verified |

## Quality checks in every run

- **Canaries.** Nine known-good and known-bad inputs (twelve for `scan`) go through the same code first. Each bad one must fail at
  one specific check. Any wrong answer stops the run before a verdict.
- **Two implementations.** In workflow mode, Python predicts each check and finds certificates; the kernel then proves
  the answer. A disagreement stops the run. Checks marked `python` in the report are not kernel-checked.
- **Contracts must be satisfiable.** An impossible promise would make later steps vacuously true.

## Differences from the paper

- **LLM execution is a hypothesis on runs, not an axiom.** The paper's `llmExecAxiom` (appendix C.2.4) covers every node
  and postcondition, so a node with an unsatisfiable postcondition proves `False`. `FormalAgent.sound` adds no axiom.
- **No `native_decide`.** Checks use `decide +kernel`.
- **Facts expire** when their variable may be overwritten, and preconditions must hold on every path.
- **No model calls.** The paper uses models to write contracts from instructions, to judge natural-language claims and
  to rewrite workflows. Here contracts are supplied and claims go to a human. This keeps untrusted Lean code away
  from credentials and the network.

## Limits of a verdict

- It does not show that contracts match the instructions, that a formal statement captures the intended mathematics,
  or that a model will meet its contract next time.
- Trusted: Lean's kernel, the audit, the Python that translates JSON to Lean, and this folder's code.
- Compiling Lean runs code. The text gate blocks the known routes and the container has no network or credentials, but
  this is not a sandbox against a determined attacker, who could interfere with files in the job's scratch space.

## Platform settings

- Connection, provider, tier: none. Network: none. Swarm: starts no subagents, but can be started as one. Datasets: none declared; optionally the toolchain.
- Memory: 2,048 MiB (about 900 MiB seen locally). Recommended server: an AMATH worker such as doppio.
- Dependencies: Python 3.12 standard library, PyYAML for YAML files only, Lean 4.35.0 as above.

## Local test

```sh
cd agents/lean-verifier
LEAN_BIN=/path/to/lean-4.35.0/bin/lean python -m unittest discover -s tests
mkdir -p /tmp/out && LEAN_BIN=/path/to/lean-4.35.0/bin/lean AGENT_INPUT_PATH=inputs/proof.json AGENT_OUTPUT_DIR=/tmp/out python run.py
```

Without `LEAN_BIN` the Lean tests are skipped and the agent reports `unavailable`.
