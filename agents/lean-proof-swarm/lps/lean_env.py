"""Find or provision Lean plus the domain prelude, and compile files with ``lean --json``.

Why this module looks the way it does (platform limits as of 2026-12-01): jobs get 512 MB by default and at
most 4,096 MB; scratch is 20 GiB on disk; the root filesystem is read-only; no approved image contains
Lean; jobs cannot reach lab machines, so there is no central Lean service. Measured on the lab's pin
(4.36.0-rc2), core Lean peaks near 300-480 MB and a narrow Mathlib import near 1.3-1.7 GB, while
``import Mathlib`` does not fit. So every file starts from a fixed, narrow **domain prelude**, and the
parent (manifest memory_mb 4096) is the only process that runs Lean.

Modes
-----
system   ``lean`` from LPS_LEAN_BIN or PATH, search path from LPS_LEAN_PATH or LEAN_PATH (local development,
         or a future image with Lean baked in).
dataset  a shared dataset built by tools/build_lean_bundle.py: ``bundle.json`` + ``oleans/`` (the prelude's
         import closure) + optionally ``toolchain/``. Without a toolchain in the dataset, the Linux release
         zip is downloaded from GitHub into /work (needs network "internet"; about 950 MB, once per run).
none     no Lean; nothing can be verified and every candidate stays "unchecked".
auto     dataset if one is mounted, else system if found, else none.
"""
from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import time
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_VERSION = "4.36.0-rc2"
DEFAULT_DATASET = "lean-prelude-4.36.0-rc2"
DEFAULT_PRELUDE = [
    "Mathlib.Tactic.NormNum",
    "Mathlib.Tactic.Ring",
    "Mathlib.Tactic.Linarith",
    "Mathlib.Tactic.Positivity",
    "Mathlib.Tactic.FinCases",
    "Mathlib.Tactic.LinearCombination",
    "Mathlib.LinearAlgebra.Matrix.NonsingularInverse",
    "Mathlib.LinearAlgebra.Matrix.Rank",
]
RELEASE_URL = "https://github.com/leanprover/lean4/releases/download/v{v}/lean-{v}-linux.zip"
SKIP_PARTS = ("/src/", "/include/")
SKIP_SUFFIXES = (".a", ".ilean", ".c", ".h", ".lib")


class LeanUnavailable(RuntimeError):
    pass


@dataclass
class Message:
    severity: str
    line: int
    col: int
    end_line: int
    end_col: int
    text: str

    def short(self, n: int = 600) -> str:
        return f"{self.severity} at line {self.line}: {self.text[:n]}"


@dataclass
class CompileResult:
    messages: list[Message] = field(default_factory=list)
    returncode: int | None = None
    seconds: float = 0.0
    timed_out: bool = False
    raw_tail: str = ""

    @property
    def crashed(self) -> bool:
        return self.timed_out or self.returncode not in (0, 1) or (self.returncode == 1 and not self.messages)

    def in_range(self, start: int, end: int) -> list[Message]:
        return [m for m in self.messages if start <= m.line <= end]


@dataclass
class LeanEnv:
    mode: str
    lean_bin: Path
    lean_path: list[str]
    prelude: list[str]
    version: str = ""
    workdir: Path = Path(".")
    notes: list[str] = field(default_factory=list)
    _n: int = 0

    def header(self, context: str = "", imports: list[str] | None = None) -> str:
        lines = [f"import {m}" for m in (imports or self.prelude)]
        lines += ["", "set_option autoImplicit false", ""]
        if context.strip():
            lines += [context.rstrip(), ""]
        return "\n".join(lines) + "\n"

    def compile(self, source: str, timeout: float = 600) -> CompileResult:
        self._n += 1
        self.workdir.mkdir(parents=True, exist_ok=True)
        path = self.workdir / f"check_{self._n:05d}.lean"
        path.write_text(source, encoding="utf-8", newline="\n")      # no BOM: a BOM breaks 'import'
        env = {**os.environ, "LEAN_PATH": os.pathsep.join(self.lean_path)}
        t0 = time.time()
        res = CompileResult()
        try:
            proc = subprocess.run([str(self.lean_bin), "--json", str(path)], capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=timeout, env=env, cwd=self.workdir)
            res.returncode, out, err = proc.returncode, proc.stdout, proc.stderr
        except subprocess.TimeoutExpired as exc:
            res.timed_out = True
            out = exc.stdout.decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
            err = ""
        res.seconds = time.time() - t0
        tail = []
        for line in out.splitlines():
            try:
                m = json.loads(line)
                pos, endp = m.get("pos") or {}, m.get("endPos") or {}
                res.messages.append(Message(m.get("severity", "?"), int(pos.get("line", 0)), int(pos.get("column", 0)),
                                            int(endp.get("line", pos.get("line", 0)) or 0),
                                            int(endp.get("column", 0) or 0), str(m.get("data", ""))))
            except (ValueError, TypeError, AttributeError):
                tail.append(line)
        res.raw_tail = "\n".join((tail + (err or "").splitlines())[-20:])[:2000]
        try:
            path.unlink()
        except OSError:
            pass
        return res

    def has_module(self, module: str) -> bool:
        rel = Path(*module.split(".")).with_suffix(".olean")
        return any((Path(d) / rel).is_file() for d in self.lean_path) or \
            (self.lean_bin.parent.parent / "lib" / "lean" / rel).is_file()

    def describe(self) -> dict:
        return {"mode": self.mode, "lean_bin": str(self.lean_bin), "version": self.version,
                "prelude": self.prelude, "lean_path_entries": len(self.lean_path), "notes": self.notes}


# ---------------------------------------------------------------------------------------------------------
def _lean_version(lean_bin: Path) -> str:
    try:
        out = subprocess.run([str(lean_bin), "--version"], capture_output=True, text=True, timeout=60)
        return (out.stdout or out.stderr).strip().splitlines()[0]
    except (OSError, subprocess.SubprocessError, IndexError):
        return ""


def _system(prelude: list[str], workdir: Path, log) -> LeanEnv | None:
    exe = os.environ.get("LPS_LEAN_BIN") or shutil.which("lean")
    if not exe or not Path(exe).exists():
        return None
    raw = os.environ.get("LPS_LEAN_PATH") or os.environ.get("LEAN_PATH") or ""
    paths = [p for p in raw.split(os.pathsep) if p]
    return LeanEnv("system", Path(exe), paths, prelude, _lean_version(Path(exe)), workdir)


def select_members(names: list[str]) -> list[str]:
    """Zip members needed to run ``lean`` (drops sources, headers and static libraries)."""
    keep = []
    for n in names:
        if n.endswith("/"):
            continue
        low = "/" + n.lower()
        if any(part in low for part in SKIP_PARTS) or low.endswith(SKIP_SUFFIXES):
            continue
        keep.append(n)
    return keep


def extract_toolchain(zip_path: Path, dest: Path, log=print) -> Path:
    """Extract the runnable part of a Lean release zip; returns the path of bin/lean."""
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as zf:
        infos = {i.filename: i for i in zf.infolist()}
        members = select_members(list(infos))
        for k, name in enumerate(members):
            info = infos[name]
            target = dest / name
            if not str(target.resolve()).startswith(str(dest.resolve())):
                raise LeanUnavailable(f"unsafe path in toolchain zip: {name}")
            zf.extract(info, dest)
            mode = (info.external_attr >> 16) & 0o777
            if mode:
                os.chmod(target, mode | stat.S_IRUSR)
            if k % 2000 == 0:
                log(f"  extracted {k}/{len(members)} toolchain files")
    found = sorted(dest.glob("*/bin/lean")) + sorted(dest.glob("bin/lean")) + sorted(dest.glob("*/bin/lean.exe"))
    if not found:
        raise LeanUnavailable("no bin/lean in the toolchain zip")
    lean = found[0]
    for exe in lean.parent.iterdir():
        try:
            os.chmod(exe, os.stat(exe).st_mode | stat.S_IXUSR | stat.S_IRUSR)
        except OSError:
            pass
    return lean


def download(url: str, dest: Path, log=print, chunk: int = 1 << 20) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "lean-proof-swarm"})
    t0, done, last = time.time(), 0, 0.0
    with urllib.request.urlopen(req, timeout=120) as resp, open(dest, "wb") as fh:
        total = int(resp.headers.get("Content-Length") or 0)
        while True:
            block = resp.read(chunk)
            if not block:
                break
            fh.write(block)
            done += len(block)
            if time.time() - last > 15:
                last = time.time()
                log(f"  downloaded {done >> 20} MiB" + (f" of {total >> 20} MiB" if total else ""))
    log(f"  download finished: {done >> 20} MiB in {time.time() - t0:.0f}s")
    return dest


def _dataset(name: str, prelude: list[str] | None, workdir: Path, scratch: Path, allow_download: bool,
             log) -> LeanEnv | None:
    base = os.environ.get("AGENT_DATASETS_DIR")
    bundle_dir = os.environ.get("LPS_BUNDLE_DIR") or (str(Path(base) / name) if base else "")
    if not bundle_dir:
        return None
    root = Path(bundle_dir)
    if not (root / "bundle.json").is_file():
        return None
    meta = json.loads((root / "bundle.json").read_text(encoding="utf-8"))
    version = meta.get("lean_version", DEFAULT_VERSION)
    notes = [f"bundle {root.name}: {meta.get('modules', '?')} modules, built {meta.get('built', '?')}"]
    lean = None
    override = os.environ.get("LPS_LEAN_BIN")        # local testing, or an image that ships Lean
    if override and Path(override).is_file():
        lean = Path(override)
        notes.append("toolchain from LPS_LEAN_BIN")
    for cand in (() if lean else (root / "toolchain" / "bin" / "lean", root / "toolchain" / "bin" / "lean.exe")):
        if cand.is_file():
            lean = cand
            break
    if lean is not None and not os.access(lean, os.X_OK):
        # dataset files may lose their exec bit; copy the toolchain to scratch
        tc = scratch / "lean-toolchain-copy"
        if not tc.exists():
            shutil.copytree(root / "toolchain", tc)
        lean = tc / "bin" / lean.name
        os.chmod(lean, os.stat(lean).st_mode | stat.S_IXUSR)
        notes.append("toolchain copied from the dataset to scratch to restore the exec bit")
    if lean is None:
        if not allow_download:
            raise LeanUnavailable("the dataset has no toolchain/ and downloading is disabled")
        tc = scratch / "lean-toolchain"
        existing = sorted(tc.glob("*/bin/lean"))
        if existing:
            lean = existing[0]
        else:
            log(f"downloading the Lean {version} Linux toolchain (about 950 MB) into scratch")
            zpath = download(RELEASE_URL.format(v=version), scratch / "lean-toolchain.zip", log)
            lean = extract_toolchain(zpath, tc, log)
            zpath.unlink(missing_ok=True)
        notes.append(f"toolchain downloaded from {RELEASE_URL.format(v=version)}")
    env = LeanEnv("dataset", lean, [str(root / "oleans")], prelude or meta.get("prelude") or DEFAULT_PRELUDE,
                  _lean_version(lean), workdir, notes)
    if version not in env.version:
        raise LeanUnavailable(f"toolchain reports {env.version!r}, bundle needs {version}")
    return env


def provision(mode: str = "auto", *, dataset: str = DEFAULT_DATASET, prelude: list[str] | None = None,
              workdir: Path, scratch: Path, allow_download: bool = True, log=print) -> LeanEnv | None:
    """Returns a LeanEnv, or None for mode 'none' (or 'auto' with nothing found). Raises LeanUnavailable when
    an explicitly requested mode cannot be satisfied."""
    mode = (mode or "auto").lower()
    if mode == "none":
        return None
    env = None
    if mode in ("dataset", "auto"):
        env = _dataset(dataset, prelude, workdir, scratch, allow_download, log)
        if env is None and mode == "dataset":
            raise LeanUnavailable(f"dataset {dataset!r} is not mounted (select it under Datasets at launch)")
    if env is None and mode in ("system", "auto"):
        env = _system(prelude or DEFAULT_PRELUDE, workdir, log)
        if env is None and mode == "system":
            raise LeanUnavailable("no lean binary (set LPS_LEAN_BIN or put lean on PATH)")
    if env is None:
        return None
    missing = [m for m in env.prelude if not env.has_module(m)]
    if missing:
        raise LeanUnavailable(f"prelude modules missing from the Lean search path: {missing[:5]}")
    return env
