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
"""
__version__ = "0.1.0"
