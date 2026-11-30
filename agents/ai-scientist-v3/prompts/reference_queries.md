You are planning the literature search for a research paper about the study below.
(Adapted from AI-Scientist-v3 `src/prompts/reference_query_plan.md`.)

Task:
```md
{{TASK_MD}}
```

Central method of the best result (summary of its source and the main ideas tried):
{{METHOD_SUMMARY}}

Write {{NUM_QUERIES}} short scholarly search queries (3-8 words each) that together cover: the problem
itself, the classical methods the work builds on, the specific techniques used in the best method, the
baselines and ablated components, and evaluation methodology. Avoid queries that only match this run.

Return ONLY one JSON object:
{"queries": [{"query": "...", "purpose": "problem|background|method|baseline|evaluation"}]}
