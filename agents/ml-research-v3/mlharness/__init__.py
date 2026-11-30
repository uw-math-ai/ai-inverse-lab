"""mlharness: an autonomous, research-first, multi-agent ML research harness (V2).

Layers
------
1. Research specification   -> ``mlharness.spec``
2. Shared research artifacts -> ``mlharness.artifacts`` (canonical provenance ledger)
3. Agent orchestration       -> ``mlharness.scheduler`` (V1) / ``mlharness.scheduler_v2`` (V2) + agents
4. Research pipeline         -> executor / runner (isolated, budgeted, cached execution)
V2 additions
------------
research phase  -> ``mlharness.research`` (4 researchers, shared critic, loop, portfolio, gate)
literature      -> ``mlharness.tools`` (TheoremSearch adapter + applicability screen)
memory          -> ``mlharness.memory`` (persistent cross-run research memory)
methods         -> ``mlharness.methods_v2`` + ``mlharness.inversion`` + ``mlharness.problem``
safety          -> ``mlharness.safety`` (static checks + runtime audit-hook sandbox)
remote GPUs     -> ``mlharness.remote`` (SSH execution on the AMATH servers)
"""

__version__ = "2.0.0"

import os
from pathlib import Path

HARNESS_ROOT = Path(__file__).resolve().parent.parent
# [agents/ml-research-v3] Writable state (dataset cache, research memory, method packages, exposure
# registry, TheoremSearch cache). The agent source tree is read-only on the Research Agent Workplace,
# so run.py points MLH_STATE_DIR at job scratch space; locally it defaults to the harness folder.
STATE_ROOT = Path(os.environ.get("MLH_STATE_DIR") or HARNESS_ROOT)
