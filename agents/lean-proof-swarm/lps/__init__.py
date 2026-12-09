"""lean-proof-swarm: a blueprint-DAG proving swarm with a kernel-checked acceptance gate.

Modules
-------
statement   Lean statements as (binders, conclusion), frozen by hash.
gate        forbidden-construct scan, proof normalisation, axiom allowlist.
lean_env    finding or provisioning a Lean toolchain plus the domain prelude, and batch compilation.
llm         model calls: the platform connection (claude, codex, openrouter, openai) or a no-cost mock.
swarm       rolling dispatch of role calls to subagents through agents/shared/platform_swarm.py.
literature  TheoremSearch queries.
prompts     role instructions and briefs.
pipeline    the model-free scheduler: statement -> plan -> prove -> gate -> critique -> report.
research    discovery runs: director -> explorers -> searches -> librarian -> selector -> implementers ->
            mathematician/referee/analyst -> refuters -> promotion into the ledger.
ledger      the durable per-study theorem ledger: result states, proved-lemma library, gotchas, journal.
verify      the Lean backend: statement audit, approval, per-lemma proving with escalation, across jobs.
experiments counterexample, refuter and implementer programs run in the sandbox subagent.
mathsearch  Mathlib name search (Loogle) for names Lean reported unknown.
repl        optional persistent Lean REPL, so the imports are loaded once.
"""
__version__ = "0.1.0"
