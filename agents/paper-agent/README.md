# Research paper from a harness run

Generate an English manuscript from one completed ML Research Harness run. The agent extracts its evidence, generates an outline and manuscript, and validates the reported measurements.

## Launch on the research website

Select a shared dataset containing the raw run files and a saved **Codex** or **OpenRouter** connection with the **sol** tier or higher. The agent uses the connection's configured model. With a blank model, Codex uses its CLI default and OpenRouter uses `openrouter/free`. Model charges may apply. The agent runs on one worker with Python's standard library and the website runtime's Codex CLI when selected.

Enter the dataset name and, if needed, the path within it to the run. For a dataset named graph-demo with a subfolder named graph_fpt_weights_claude, the website input is:

```json
{"run_folder": "graph-demo/graph_fpt_weights_claude"}
```

If the run files are at the dataset root, enter just the dataset name. Keep the original file names and relative paths.

| Harness format | Required files in the selected folder |
| --- | --- |
| V1 | `spec.json`, `status.json`, `artifacts.jsonl`, `final/manifest.json` |
| V2 (shared V1 log format) | `spec.json`, `status.json`, `artifacts.jsonl`, `final/manifest.json` |
| V3 | `spec.json`, `evidence_bundle.json`, `program_evaluation.json` |

For V2, evidence extraction and prompt preparation were checked on 17 archived heat runs. The reader uses the baseline, selection, final checkpoint, and audit records shared with V1. It does not read the separate V2 research trace. Full manuscript generation on V2 has yet to be verified.

Download `paper.md` for the reader-facing manuscript, `outline.md` for the evidence-linked outline, and `run.json` for the generation and validation record.

The agent inserts reported measurements, units and recorded decisions from the run evidence.
It requests a correction for missing or inconsistent result evidence. Setup numbers and
notation that it cannot match go into `run.json` under `warnings`, along with editorial
issues such as heading changes. These warnings allow manuscript export and identify
passages for a reader to check.

For an optional scientific and readability review, select **Request an advisory manuscript
review** on the website or pass `--llm-review` locally. It uses one additional call to
the selected provider after the paper is saved. Read the notes under `review.notes` in
`run.json`. If the reviewer fails, the paper still exports and the record gives the error.

The writing guide aims for a detailed article when the evidence supports it.
For `graph_fpt` runs, the prompt also receives the team's project background and
the proposed absorption problem. Numerical claims come from the selected run.
On completion, `run.json` reports an approximate prose word count.

## Math research swarm studies

The agent also writes a theorem-and-proof paper from the **Math research swarm** (`lean-proof-swarm`). Select the
study's dataset and enter the study folder, which holds `runs/`, or one archived run folder. The agent reads the
study's theorem ledger from the newest run (`artifacts/ledger/`), the topic and final summary of the newest research
run, and the Lean files of results the kernel verified.

```json
{"run_folder": "study-2026-12-04_graph-absorption-potential-q-reconstruct"}
```

The model plans the paper, then writes one section per call. Validation rejects a response, and asks for one
correction, when it:

- presents a result as a Theorem, Lemma, Proposition or Corollary although the referee and the analyst did not accept
  its proof (or Lean did not verify it);
- says a result was verified, checked or proved in Lean although the ledger has no kernel verification for it;
- cites an id that is not in the ledger.

`paper.md` ends with two appendices generated from the ledger, not by the model: the status of every cited result and
its statement as recorded. AI-referee acceptance is reported as such; it is not a check by a person. Locally:

```sh
python3 agents/paper-agent/run.py --run-dir /path/to/study-folder --provider openrouter --model openai/gpt-5.1
```

## Debug locally

From the repository root, test the same raw harness folder. Use `--provider codex`
with an existing local Codex CLI sign-in. For OpenRouter, use a local API key.
If `OPENROUTER_API_KEY` is unset, the terminal
prompts for it with input hidden. Use `--model` to match a model configured on
the website. The default `openrouter/free` may route different requests to
different models.

```sh
python3 agents/paper-agent/run.py \
  --run-dir /path/to/graph_fpt_weights_claude \
  --output-dir /tmp/paper-agent-debug \
  --provider openrouter --outline-only
```

The command prints a new output directory. Its `run.json` records each attempt,
validation errors, and the stage where the run stopped. When OpenRouter rejects
or stops a draft, the error records the available HTTP status or response
details, including the returned model and finish reason where present.
Completed model responses are saved as `outline_response_1.txt`,
`outline_response_2.txt`, and their `paper_response_*.txt` counterparts.

Reuse the saved evidence and response to test changes to the outline validator
without calling a model. Set `RUN_OUTPUT` to the directory printed by the command.

```sh
python3 agents/paper-agent/outline.py "$RUN_OUTPUT/paper_input.json" \
  --response "$RUN_OUTPUT/outline_response_1.txt"
```

Remove `--outline-only` for a local run that also generates and validates the manuscript.
Pass `--outline-response "$RUN_OUTPUT/outline_response_1.txt"` to `run.py` to
revalidate a saved outline and continue to manuscript generation without
calling the model for the outline again. Combine it with `--outline-only`
to validate the saved response without making any model calls.
