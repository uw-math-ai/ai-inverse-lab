# Notice

This agent ports **AI-Scientist-v3 / "The Agentic Scientist"** by Sakana AI
(<https://github.com/SakanaAI/AI-Scientist-v3>, commit in `UPSTREAM_COMMIT.txt`; paper: Lange, Grillotti,
Yamada, Charakorn and Ha, *The Agentic Scientist: Orchestrating Coding Agents for Automated Scientific
(Co-)Discovery*, arXiv:2610.18933), licensed under the Apache License 2.0
(`LICENSE-AI-Scientist-v3.txt`).

Material taken from upstream, with modifications:

- `prompts/*.md` are adapted from upstream `src/prompts/` and `src/agents/skills/` (idea, harness_edit, general,
  variant_generate/select/agent, posthoc_generate/select/agent, draft_task, reference_query_plan,
  paper_standalone, paper_review/review_json, paper_revision and the create-idea, edit-program,
  evaluate-program, verify-rubrics, memory-log and review-paper skills). They were rewritten for this
  harness's workspace layout, tool set and output contracts. `prompts/writing_style.md` is upstream
  `src/prompts/shared/paper_writing_style.md`, unchanged.
- `agsci/rubrics.py` reimplements the harness rubric checks of upstream `src/investigation/rubric_checks.py`
  (canonical incumbent gate, `source_contains` token matching) in simplified form.
- `tasks/circpack/` (`task.md`, `evaluate.py`, `capture.py`, `program_0/`) is upstream `examples/circpack/`,
  unchanged except for the added `task_contract.json`. `tasks/circpack_drafting/task.md` is upstream
  `examples/circpack_task_drafting/task.md` with the dependency line changed to match the runtime image.
- `templates/iclr/paper.sty` and `paper.bst` are the ICLR style files shipped by upstream (themselves
  derived from the ICLR/NeurIPS and natbib style files; see their headers).

Everything else (the orchestrator, the worker, the platform integration, the `heat_inverse` task, the
evaluation sandbox, statistics, figures, reference retrieval and paper validation) is new code written for
the UW Math AI Lab Research Agent Workplace.
