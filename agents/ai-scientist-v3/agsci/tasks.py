"""Task sources, the run-local task snapshot, and scaffold validation.

A task directory follows the AI-Scientist-v3 layout:

    task.md                  goal, candidate interface, constraints (shown to agents)
    evaluate.py              sealed evaluator (never shown to coding agents)
    program_0/               baseline: program_spec.toml + src/**
    task_contract.json       optional: {"objective", "interface", "final_split", "replication_seeds", ...}
    capture.py, ...          optional evaluator helpers (sealed)
    .agentic_task_ignore     optional glob patterns excluded from the snapshot

A directory with only task.md is a research brief: the task_drafting phase writes the rest.
"""
from __future__ import annotations

import fnmatch
import os
import re
from dataclasses import dataclass
from pathlib import Path

from .evalcore import read_spec
from .util import TASKS_DIR, copy_tree, read_json, read_text, safe_rel, tree_files, write_json

BUNDLED = {p.name for p in TASKS_DIR.iterdir() if p.is_dir()} if TASKS_DIR.exists() else set()
MAX_TASK_BYTES = 24 * 1024 * 1024


class TaskError(RuntimeError):
    pass


@dataclass
class Task:
    name: str
    dir: Path                 # run-local snapshot (immutable after snapshot)
    contract: dict

    @property
    def md(self) -> str:
        return read_text(self.dir / "task.md")

    @property
    def baseline_dir(self) -> Path:
        return self.dir / "program_0"

    @property
    def has_scaffold(self) -> bool:
        return (self.dir / "evaluate.py").is_file() and (self.dir / "program_0" / "program_spec.toml").is_file()

    @property
    def final_split(self) -> bool:
        return bool(self.contract.get("final_split"))

    def public_files(self) -> list[Path]:
        """Files a coding agent may see: task.md only (the evaluator stays sealed)."""
        return [self.dir / "task.md"]


def _ignore_patterns(src: Path) -> list[str]:
    raw = read_text(src / ".agentic_task_ignore")
    return [line.strip() for line in raw.splitlines() if line.strip() and not line.startswith("#")]


def snapshot(source: Path, dest: Path) -> None:
    """Copy a task source into the run (regular files only, honouring .agentic_task_ignore)."""
    source = Path(source)
    if not source.is_dir():
        raise TaskError(f"task folder not found: {source}")
    patterns = _ignore_patterns(source)
    total = 0
    for path in tree_files(source):
        rel = path.relative_to(source).as_posix()
        if any(fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(path.name, pat) for pat in patterns):
            continue
        if rel.startswith("mock/"):
            continue  # offline-mock assets stay with the bundled task, not in the run snapshot
        total += path.stat().st_size
        if total > MAX_TASK_BYTES:
            raise TaskError(f"task folder exceeds {MAX_TASK_BYTES // (1024 * 1024)} MiB; use a shared dataset for large data")
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())


def resolve_source(inputs: dict, staging: Path) -> tuple[str, Path]:
    """(task name, source directory) from the run inputs."""
    if inputs.get("task_files"):
        files = inputs["task_files"]
        if not isinstance(files, dict) or not files:
            raise TaskError("task_files must be an object mapping relative paths to file contents")
        root = staging / "inline_task"
        for raw, content in files.items():
            rel = safe_rel(raw)
            if not rel or not isinstance(content, str):
                raise TaskError(f"task_files: invalid entry {raw!r}")
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(content, encoding="utf-8")
        return inputs.get("task_name") or "custom_task", root
    if inputs.get("task_brief"):
        root = staging / "brief_task"
        root.mkdir(parents=True, exist_ok=True)
        (root / "task.md").write_text(str(inputs["task_brief"]).strip() + "\n", encoding="utf-8")
        return inputs.get("task_name") or "drafted_task", root
    if inputs.get("task_dataset"):
        base = os.environ.get("AGENT_DATASETS_DIR")
        rel = safe_rel(str(inputs["task_dataset"]))
        if not base or not rel:
            raise TaskError("task_dataset needs a selected shared dataset; give '<dataset name>/<subfolder>'")
        root = Path(base) / rel
        if not (root / "task.md").is_file():
            raise TaskError(f"task_dataset: no task.md in /run/datasets/{rel}")
        return inputs.get("task_name") or Path(rel).name, root
    name = inputs.get("task") or "heat_inverse"
    if name not in BUNDLED:
        raise TaskError(f"unknown bundled task {name!r}; choose one of {sorted(BUNDLED)}")
    return name, TASKS_DIR / name


def load(name: str, snapshot_dir: Path) -> Task:
    contract = read_json(snapshot_dir / "task_contract.json", {}) or {}
    return Task(re.sub(r"[^A-Za-z0-9_.-]+", "_", name)[:60] or "task", snapshot_dir, contract)


def validate_scaffold(task: Task) -> list[str]:
    """Structural problems with a task scaffold (empty list means structurally valid)."""
    problems = []
    if not (task.dir / "task.md").is_file() or not task.md.strip():
        problems.append("task.md is missing or empty")
    if not (task.dir / "evaluate.py").is_file():
        problems.append("evaluate.py is missing")
    spec = task.baseline_dir / "program_spec.toml"
    if not spec.is_file():
        problems.append("program_0/program_spec.toml is missing")
    else:
        code_root, entry = read_spec(task.baseline_dir)
        if not (task.baseline_dir / code_root / entry).is_file():
            problems.append(f"program_0/{code_root}/{entry} (the entrypoint) is missing")
    if task.contract and task.contract.get("objective", "maximize combined_score") != "maximize combined_score":
        problems.append("task_contract.json objective must be 'maximize combined_score'")
    return problems


def write_contract_defaults(task: Task) -> None:
    if not (task.dir / "task_contract.json").exists():
        write_json(task.dir / "task_contract.json", {"objective": "maximize combined_score", "final_split": False,
                                                     "replication_seeds": False, "notes": "default contract"})
        task.contract = read_json(task.dir / "task_contract.json", {})


def copy_baseline(task: Task, dest: Path) -> Path:
    return copy_tree(task.baseline_dir, dest, exclude_artifacts=True)
