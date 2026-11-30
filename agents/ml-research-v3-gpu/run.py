"""GPU variant of agents/ml-research-v3: the same entrypoint, with torch experiments sent to GPU subagents.

The agent itself runs on a CPU server. Every experiment that needs PyTorch goes to a GPU subagent on an
approved GPU server (americano) through agents/shared/platform_swarm.py; see
agents/ml-research-v3/gpu_swarm.py. The harness code, presets and inputs live in agents/ml-research-v3
(part of the same agents/ snapshot).
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ml-research-v3"))

import run as harness  # noqa: E402  (agents/ml-research-v3/run.py)

if __name__ == "__main__":
    sys.exit(harness.main(gpu=True))
