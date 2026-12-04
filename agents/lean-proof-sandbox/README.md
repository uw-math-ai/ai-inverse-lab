# Lean proof swarm: search sandbox

Subagent of [`lean-proof-swarm`](../lean-proof-swarm/README.md). **Do not launch it on its own**: without a job
from that agent it prints a notice and exits with code 2.

It runs one model-written Python program that looks for a counterexample or a construction. The manifest sets
`network: none` and `connection: none`, so that code never sees the internet or a provider credential.

- **Input:** `job.json` and `program.py` in `/run/parent-files`. The program's contract is described in `run.py`.
  `inputs.json` is empty (`{}`).
- **Output:** `response.json` with the verdict, the exact instance found, the number of cases tested and whether
  the control was found.
- **Connection, tier, datasets, swarm:** none. **Charges:** none. **Server:** any.
- **Dependencies:** the standard library. Programs may also use NumPy and SciPy from the image.
