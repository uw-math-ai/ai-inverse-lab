# AI Scientist v3: worker subagent (tier sol)

This agent is the worker of `agents/ai-scientist-v3`. **Do not launch it on its own.** The orchestrator
spawns it with `platform_swarm.spawn(..., agent="ai-scientist-v3-worker", connection="auto", tier="sol",
files=<job folder>)`; started without a job folder, it prints a notice and exits with code 2.

- **Input**: `/run/parent-files/job.json` plus `task/` (the sealed task snapshot), `base_program/` (the incumbent
  or best program) or `evidence/` (post-hoc). Its `inputs.json` only carries the job id.
- **Modes**: `attempt` (implement one idea), `variant` (one baseline or ablation, evaluated on replication
  seeds), `posthoc` (one artifact-only analysis, re-run by the harness to check reproducibility), `draft`
  (write and qualify a task scaffold from a brief).
- **Outputs** (`/output`): `result_summary.json`, `program.zip`, `evals.zip`, `workspace.zip`,
  `rubric_status.json`, `memory.md`, `agent_summary.md`, `diff.patch`, `model_calls.jsonl`.
- **Connection**: required; Claude Code or Codex run as headless coding agents (file tools, plus a shell
  only where the mode needs one). OpenRouter and OpenAI API connections use a file-returning fallback.
- **Tier**: sol. **Network**: provider only (the coding agent cannot reach other websites).
- **Charges**: one coding-agent session per job, which incurs model charges or uses subscription limits.
- **Code**: `worker.py` imports `agents/ai-scientist-v3/agsci/worker_jobs.py`.
