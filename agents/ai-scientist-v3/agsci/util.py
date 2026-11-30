"""Small shared helpers: JSON I/O, logging, progress, deadlines, safe copying and zipping."""
from __future__ import annotations

import datetime as _dt
import difflib
import json
import os
import re
import shutil
import time
import zipfile
from pathlib import Path
from typing import Any, Iterable

AGENT_DIR = Path(__file__).resolve().parent.parent          # agents/ai-scientist-v3
SHARED_DIR = AGENT_DIR.parent / "shared"                     # agents/shared
PROMPTS_DIR = AGENT_DIR / "prompts"
TASKS_DIR = AGENT_DIR / "tasks"
TEMPLATES_DIR = AGENT_DIR / "templates"

COPY_EXCLUDE_DIRS = {"__pycache__", ".git", ".venv", "node_modules", ".mypy_cache", ".pytest_cache",
                     ".ruff_cache", ".tox", ".nox", "dist", "build"}
EVALUATOR_ARTIFACTS = ("metrics.json", "correct.json", "rubric_status.json", "stdout.log", "stderr.log",
                       "evaluation_manifest.json", "evaluation_evidence.json")


def now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(message: str) -> None:
    print(f"[{_dt.datetime.now().strftime('%H:%M:%S')}] {message}", flush=True)


def progress(value: float) -> None:
    print(json.dumps({"progress": round(min(max(float(value), 0.0), 1.0), 4)}), flush=True)


def read_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(path: Path, data: Any) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=False, default=str), encoding="utf-8")
    os.replace(tmp, path)
    return path


def append_jsonl(path: Path, record: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, default=str) + "\n")


def read_jsonl(path: Path) -> list[dict]:
    out: list[dict] = []
    try:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        pass
    return out


def read_text(path: Path, limit: int | None = None, default: str = "") -> str:
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return default
    if limit is not None and len(text) > limit:
        half = limit // 2
        text = text[:half] + f"\n... [{len(text) - limit} characters truncated] ...\n" + text[-half:]
    return text


def slug(text: str, fallback: str = "item", max_len: int = 48) -> str:
    value = re.sub(r"[^a-z0-9]+", "_", (text or "").lower()).strip("_")
    return (value or re.sub(r"[^a-z0-9]+", "_", fallback.lower()).strip("_") or "item")[:max_len].strip("_")


def child_slug(text: str, max_len: int = 64) -> str:
    """Swarm child IDs: lowercase letters, digits, '-' and '_' (max 64)."""
    return re.sub(r"[^a-z0-9_-]+", "-", text.lower()).strip("-")[:max_len] or "child"


def copy_tree(src: Path, dst: Path, *, exclude_artifacts: bool = False) -> Path:
    """Copy a program/task tree with regular files only (no symlinks), skipping caches."""
    src, dst = Path(src), Path(dst)
    dst.mkdir(parents=True, exist_ok=True)
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in COPY_EXCLUDE_DIRS and not Path(root, d).is_symlink()]
        rel = Path(root).relative_to(src)
        (dst / rel).mkdir(parents=True, exist_ok=True)
        for name in files:
            source = Path(root, name)
            if source.is_symlink() or not source.is_file() or name.endswith(".pyc"):
                continue
            if exclude_artifacts and rel == Path(".") and name in EVALUATOR_ARTIFACTS:
                continue
            shutil.copyfile(source, dst / rel / name)
    return dst


def tree_files(root: Path, suffixes: Iterable[str] | None = None) -> list[Path]:
    root = Path(root)
    found = []
    if not root.exists():
        return found
    for path in sorted(root.rglob("*")):
        if path.is_file() and not path.is_symlink() and not any(p in COPY_EXCLUDE_DIRS for p in path.parts):
            if suffixes is None or path.suffix in suffixes:
                found.append(path)
    return found


def tree_size(root: Path) -> int:
    return sum(p.stat().st_size for p in tree_files(root))


def program_source_text(program_dir: Path, limit: int = 60000) -> str:
    """All source files of a program (src/** plus program_spec.toml) as one annotated string."""
    program_dir = Path(program_dir)
    parts = []
    spec = program_dir / "program_spec.toml"
    if spec.exists():
        parts.append(f"### program_spec.toml\n{read_text(spec)}")
    for path in tree_files(program_dir / "src"):
        if path.suffix in {".py", ".toml", ".txt", ".md", ".json", ".yaml", ".yml", ".cfg", ".sh"}:
            parts.append(f"### src/{path.relative_to(program_dir / 'src').as_posix()}\n{read_text(path)}")
    text = "\n\n".join(parts)
    return text if len(text) <= limit else read_text_limit(text, limit)


def read_text_limit(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    half = limit // 2
    return text[:half] + f"\n... [{len(text) - limit} characters truncated] ...\n" + text[-half:]


def program_diff(old_dir: Path, new_dir: Path, limit: int = 40000) -> str:
    """Unified diff of src/** between two programs."""
    old_dir, new_dir = Path(old_dir), Path(new_dir)
    rels = sorted({p.relative_to(old_dir).as_posix() for p in tree_files(old_dir / "src")}
                  | {p.relative_to(new_dir).as_posix() for p in tree_files(new_dir / "src")}
                  | {"program_spec.toml"})
    chunks = []
    for rel in rels:
        a = read_text(old_dir / rel).splitlines(keepends=True)
        b = read_text(new_dir / rel).splitlines(keepends=True)
        if a != b:
            chunks.extend(difflib.unified_diff(a, b, fromfile=f"reference/{rel}", tofile=f"candidate/{rel}"))
    return read_text_limit("".join(chunks), limit)


def zip_dir(src: Path, zip_path: Path, *, arc_prefix: str = "", max_file_bytes: int = 8 * 1024 * 1024) -> Path:
    src, zip_path = Path(src), Path(zip_path)
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in tree_files(src):
            if path.stat().st_size > max_file_bytes or path.resolve() == zip_path.resolve():
                continue
            arc = (Path(arc_prefix) / path.relative_to(src)).as_posix() if arc_prefix else path.relative_to(src).as_posix()
            archive.write(path, arc)
    return zip_path


def safe_extract(zip_path: Path, dst: Path) -> None:
    dst = Path(dst).resolve()
    with zipfile.ZipFile(zip_path) as archive:
        for member in archive.infolist():
            target = (dst / member.filename).resolve()
            if not str(target).startswith(str(dst)) or member.is_dir():
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as source, target.open("wb") as out:
                shutil.copyfileobj(source, out)


def safe_rel(path: str) -> str | None:
    """A normalized relative POSIX path with no '..', absolute root or empty parts, else None."""
    if not isinstance(path, str) or not path.strip() or "\x00" in path:
        return None
    parts = [p for p in path.replace("\\", "/").split("/") if p not in ("", ".")]
    if not parts or any(p == ".." for p in parts) or path.startswith("/") or re.match(r"^[A-Za-z]:", path):
        return None
    return "/".join(parts)


class Deadline:
    """Wall-clock budget for the whole run, with per-phase reservations."""

    def __init__(self, seconds: float):
        self.start = time.monotonic()
        self.seconds = float(seconds)

    def elapsed(self) -> float:
        return time.monotonic() - self.start

    def remaining(self) -> float:
        return self.seconds - self.elapsed()

    def has(self, seconds: float) -> bool:
        return self.remaining() > seconds


def fmt_score(value: Any, digits: int = 6) -> str:
    if isinstance(value, bool) or value is None:
        return "n/a"
    try:
        return f"{float(value):.{digits}g}"
    except (TypeError, ValueError):
        return str(value)


def finite(value: Any) -> bool:
    import math
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))
