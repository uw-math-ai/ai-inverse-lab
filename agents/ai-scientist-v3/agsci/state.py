"""Run context shared by the phases: configuration, persisted state, events, memory and handoff."""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

from .llm import Model
from .tasks import Task
from .util import SHARED_DIR, Deadline, append_jsonl, log, now_iso, read_json, read_jsonl, write_json

if str(SHARED_DIR) not in sys.path:
    sys.path.insert(0, str(SHARED_DIR))
try:
    import platform_usage
except ImportError:  # pragma: no cover
    platform_usage = None

PHASES = ("task_drafting", "investigation", "ablations", "final_evaluation", "posthoc", "paper")


class HandoffRequested(Exception):
    """The connection's plan is nearly used up: stop cleanly and write handoff notes."""


class PhaseDegraded(Exception):
    """A phase could not produce its evidence; later phases continue without it."""


@dataclass
class Context:
    run_dir: Path
    work: Path
    out: Path
    task: Task | None
    model: Model
    dispatcher: object
    cfg: dict
    deadline: Deadline
    mock: bool
    mock_spec: dict = field(default_factory=dict)
    state: dict = field(default_factory=dict)

    # ------------------------------------------------------------------ persisted state
    @property
    def state_path(self) -> Path:
        return self.run_dir / "state.json"

    def load_state(self) -> None:
        self.state = read_json(self.state_path, {}) or {}
        self.state.setdefault("phases", {})

    def save_state(self) -> None:
        self.state["updated"] = now_iso()
        write_json(self.state_path, self.state)

    def phase_status(self, phase: str) -> str | None:
        return (self.state.get("phases", {}).get(phase) or {}).get("status")

    def set_phase(self, phase: str, status: str, **info) -> None:
        self.state.setdefault("phases", {})[phase] = {"status": status, "at": now_iso(), **info}
        self.save_state()
        self.event("phase", phase=phase, status=status, **info)

    # ------------------------------------------------------------------ events and memory
    def event(self, kind: str, **data) -> None:
        append_jsonl(self.run_dir / "events.jsonl", {"t": now_iso(), "event": kind, **data})

    def memory(self, step: str, scope: str, summary: str, evidence: str = "", next_action: str = "", **extra) -> None:
        """Campaign memory (memory-log skill schema): append-only JSONL plus a Markdown mirror."""
        record = {"timestamp": now_iso(), "step": step, "scope": scope, "summary": summary, "evidence": evidence,
                  "next_action": next_action, **extra}
        append_jsonl(self.run_dir / "investigation" / "memory.jsonl", record)
        md = self.run_dir / "investigation" / "memory.md"
        if not md.exists():
            md.write_text("# Memory Log\n\n", encoding="utf-8")
        with md.open("a", encoding="utf-8") as handle:
            handle.write(f"### {record['timestamp']} | step={step} | scope={scope}\n- summary: {summary}\n"
                         + (f"- evidence: {evidence}\n" if evidence else "")
                         + (f"- next_action: {next_action}\n" if next_action else "") + "\n")

    def recent_memory(self, n: int = 15) -> list[dict]:
        return read_jsonl(self.run_dir / "investigation" / "memory.jsonl")[-n:]

    # ------------------------------------------------------------------ control
    def check_handoff(self, where: str) -> None:
        if platform_usage is not None and platform_usage.handoff_requested():
            log(f"handoff requested by the platform during {where}")
            raise HandoffRequested(where)

    @property
    def eval_timeout(self) -> float:
        return float(self.cfg["eval_timeout_seconds"])

    @property
    def agent_timeout(self) -> float:
        return float(self.cfg["agent_timeout_seconds"])
