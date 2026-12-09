"""Find or provision Lean plus Mathlib, and compile files with ``lean --json``.

No approved image contains Lean and jobs cannot reach lab machines, so Lean runs inside the job. Measured on
the lab's pin (4.36.0-rc2): core Lean peaks near 300-480 MB, a narrow Mathlib import near 1.3-1.7 GB, and
``import Mathlib`` needs several GB. Jobs may ask for up to 64 GB on worker servers that allow it.

Modes
-----
download the Lean toolchain plus a Lake project that requires Mathlib at a pinned commit, with Mathlib's
         prebuilt oleans from ``lake exe cache get``. Installed once per worker server into the platform cache
         ``$AGENT_CACHE_DIR/lean-mathlib/<pin>/`` (manifest ``caches``), so later runs and subagents reuse it;
         without a cache it goes into scratch for this run only. Needs git, curl and network "internet".
         Installs are atomic: built in a temporary sibling folder under a lock file, then renamed into place,
         with a marker file that is checked on every use. Concurrent jobs wait on the lock.
dataset  a shared dataset built by tools/build_lean_bundle.py: ``bundle.json`` + ``oleans/`` (the prelude's
         import closure) + optionally ``toolchain/``. Without a toolchain in the dataset, the Linux release
         zip is downloaded from GitHub into /work (needs network "internet"; about 950 MB, once per run).
system   ``lean`` from LPS_LEAN_BIN or PATH, search path from LPS_LEAN_PATH or LEAN_PATH (local development).
none     no Lean; nothing can be verified and every candidate stays "unchecked".
auto     an installed cache, else download, else dataset, else system, else none.

Imports: with a Mathlib install, ``import Mathlib`` when the job has at least 12 GB of memory (cgroup limit),
else ``BROAD_PRELUDE``. A dataset can only offer the modules it holds (``DEFAULT_PRELUDE`` by default).
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import stat
import subprocess
import sys
import threading
import time
import urllib.request
import uuid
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
# Imports for a Mathlib install when the job has too little memory for all of Mathlib. Modules missing at the
# pinned commit are dropped (with a note), so a rename upstream does not break the run.
BROAD_PRELUDE = [
    "Mathlib.Tactic",
    "Mathlib.Data.Real.Basic", "Mathlib.Data.Real.Sqrt", "Mathlib.Data.Real.Archimedean",
    "Mathlib.Data.Complex.Basic", "Mathlib.Data.Rat.Defs", "Mathlib.Data.ZMod.Basic", "Mathlib.Data.Nat.Prime.Basic",
    "Mathlib.Data.Finset.Basic", "Mathlib.Data.Fintype.BigOperators",
    "Mathlib.Algebra.BigOperators.Group.Finset.Basic", "Mathlib.Algebra.BigOperators.Ring.Finset",
    "Mathlib.Algebra.BigOperators.Fin",
    "Mathlib.Data.Matrix.Basic", "Mathlib.LinearAlgebra.Matrix.NonsingularInverse", "Mathlib.LinearAlgebra.Matrix.Rank",
    "Mathlib.LinearAlgebra.Matrix.PosDef", "Mathlib.LinearAlgebra.Matrix.Symmetric",
    "Mathlib.LinearAlgebra.Matrix.Determinant.Basic", "Mathlib.LinearAlgebra.Eigenspace.Basic",
    "Mathlib.Algebra.Polynomial.Basic", "Mathlib.Algebra.Polynomial.Roots", "Mathlib.FieldTheory.RatFunc.Basic",
    "Mathlib.Analysis.SpecialFunctions.Pow.Real", "Mathlib.Analysis.SpecialFunctions.Exp",
    "Mathlib.Analysis.SpecialFunctions.Log.Basic", "Mathlib.Analysis.Normed.Field.Basic",
    "Mathlib.Analysis.InnerProductSpace.Basic", "Mathlib.Analysis.Calculus.Deriv.Basic",
    "Mathlib.Topology.MetricSpace.Basic", "Mathlib.Topology.Order.Basic",
    "Mathlib.Order.Basic", "Mathlib.Order.ConditionallyCompleteLattice.Basic", "Mathlib.Order.CompleteLattice.Basic",
    "Mathlib.Order.Filter.Basic",
    "Mathlib.Combinatorics.SimpleGraph.Basic", "Mathlib.Combinatorics.SimpleGraph.LapMatrix",
]
FULL_MATHLIB_MIN_MB = 12 * 1024
# Mathlib publishes a tag per toolchain; tag v4.36.0-rc2 is this commit, and its lean-toolchain is v4.36.0-rc2.
MATHLIB_URL = "https://github.com/leanprover-community/mathlib4"
MATHLIB_TAG = "v4.36.0-rc2"
MATHLIB_REV = "9d581dfff2e41de989072ea63abf3daf69311520"
CACHE_NAME = "lean-mathlib"
MARKER = "lps-install.json"
INSTALL_FORMAT = 1
MIN_FREE_GB = 20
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
    install: dict = field(default_factory=dict)       # download mode: marker contents and install root
    shared: bool = False                              # subagents on this server can use the same install
    repl: object = None                               # lps.repl.LeanRepl when a persistent REPL is running
    repl_stats: dict = field(default_factory=lambda: {"commands": 0, "fallbacks": 0})

    def header(self, context: str = "", imports: list[str] | None = None) -> str:
        lines = [f"import {m}" for m in (imports or self.prelude)]
        lines += ["", "set_option autoImplicit false", ""]
        if context.strip():
            lines += [context.rstrip(), ""]
        return "\n".join(lines) + "\n"

    def start_repl(self, required: bool = False, context: str = "") -> str:
        """Start a persistent REPL for files that begin with ``header(context)``. Returns a note for the log."""
        from .repl import LeanRepl, ReplError, find_binary
        exe = find_binary((self.install or {}).get("root"))
        if exe is None:
            if required:
                raise LeanUnavailable("lean_repl is on but no repl binary was found (LPS_REPL_BIN or repl/ in the install)")
            return ""
        repl = LeanRepl(exe, self.lean_path, self.workdir / "repl", self.header(context))
        try:
            repl.start()
        except (ReplError, OSError, TimeoutError) as exc:
            if required:
                raise LeanUnavailable(f"the Lean REPL did not start: {exc}") from None
            return f"Lean REPL not used: {exc}"
        self.repl = repl
        return f"Lean REPL started ({exe}); the imports are loaded once"

    def stop_repl(self) -> None:
        if self.repl is not None:
            self.repl.close()
            self.repl = None

    def compile(self, source: str, timeout: float = 600) -> CompileResult:
        if self.repl is not None and self.repl.handles(source):
            from .repl import ReplError
            t0 = time.time()
            try:
                msgs, timed_out = self.repl.compile(source, timeout)
            except (ReplError, OSError) as exc:
                self.repl_stats["fallbacks"] += 1
                self.notes.append(f"REPL failed ({str(exc)[:200]}); compiling files instead")
                self.stop_repl()
            else:
                self.repl_stats["commands"] += 1
                res = CompileResult(returncode=1 if any(m["severity"] == "error" for m in msgs) else 0,
                                    seconds=time.time() - t0, timed_out=timed_out)
                for m in msgs:
                    pos, endp = m["pos"], m["endPos"]
                    res.messages.append(Message(m["severity"], int(pos["line"]), int(pos.get("column") or 0),
                                                int(endp["line"]), int(endp.get("column") or 0), str(m["data"])))
                if res.returncode == 1 and not res.messages:
                    res.returncode = 0
                return res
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
        out = {"mode": self.mode, "lean_bin": str(self.lean_bin), "version": self.version,
               "prelude": self.prelude, "lean_path_entries": len(self.lean_path), "notes": self.notes,
               "shared_with_subagents": self.shared, "repl": dict(self.repl_stats, running=self.repl is not None)}
        if self.install:
            out["mathlib"] = {k: self.install.get(k) for k in ("mathlib_tag", "mathlib_rev", "mathlib_url",
                                                               "lean_version", "installed_at", "root")}
        return out

    def child_spec(self) -> dict | None:
        """What a subagent needs to compile with the same Lean (absolute paths in the shared cache)."""
        if not self.shared:
            return None
        return {"lean_bin": str(self.lean_bin), "lean_path": list(self.lean_path), "imports": list(self.prelude),
                "version": self.version, "mode": self.mode}

    def using_full_mathlib(self) -> bool:
        return "Mathlib" in self.prelude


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


def extract_toolchain(zip_path: Path, dest: Path, log=print, full: bool = False) -> Path:
    """Extract the runnable part of a Lean release zip (everything with ``full``); returns the path of bin/lean."""
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as zf:
        infos = {i.filename: i for i in zf.infolist()}
        members = [n for n in infos if not n.endswith("/")] if full else select_members(list(infos))
        for k, name in enumerate(members):
            info = infos[name]
            target = dest / name
            if not str(target.resolve()).startswith(str(dest.resolve())):
                raise LeanUnavailable(f"unsafe path in toolchain zip: {name}")
            if stat.S_ISLNK(info.external_attr >> 16) and os.name != "nt":     # keep symlinks as symlinks
                link = zf.read(info).decode("utf-8", "replace")
                if os.path.isabs(link) or not str((target.parent / link).resolve()).startswith(str(dest.resolve())):
                    raise LeanUnavailable(f"unsafe symlink in toolchain zip: {name}")
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists():
                    os.symlink(link, target)
                continue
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


def _dataset_root(name: str) -> Path | None:
    base = os.environ.get("AGENT_DATASETS_DIR")
    bundle_dir = os.environ.get("LPS_BUNDLE_DIR") or (str(Path(base) / name) if base else "")
    if not bundle_dir or not (Path(bundle_dir) / "bundle.json").is_file():
        return None
    return Path(bundle_dir)


def _dataset(name: str, prelude: list[str] | None, workdir: Path, scratch: Path, allow_download: bool,
             log) -> LeanEnv | None:
    root = _dataset_root(name)
    if root is None:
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
              workdir: Path, scratch: Path, allow_download: bool = True, log=print,
              wait_seconds: float = 7200) -> LeanEnv | None:
    """Returns a LeanEnv, or None for mode 'none' (or 'auto' with nothing found). Raises LeanUnavailable when
    an explicitly requested mode cannot be satisfied."""
    mode = (mode or "auto").lower()
    if mode == "none":
        return None
    env = None
    if mode == "auto":
        env = _mathlib(prelude, workdir, scratch, log, install=False)       # already installed on this server
    # auto: without the shared cache a download lasts one run, so a dataset the researcher mounted comes first
    per_run = not install_roots(scratch)[0][1]
    if env is None and (mode == "download" or (mode == "auto" and allow_download and
                                               not (per_run and _dataset_root(dataset) is not None))):
        try:
            env = _mathlib(prelude, workdir, scratch, log, install=True, wait_seconds=wait_seconds)
        except (LeanUnavailable, OSError, subprocess.SubprocessError) as exc:
            if mode == "download":
                raise LeanUnavailable(f"Lean + Mathlib download failed: {exc}") from None
            log(f"Lean + Mathlib download unavailable ({str(exc)[:300]}); trying the dataset")
    if env is None and mode in ("dataset", "auto"):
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


# ------------------------------------------------------------------------------------- memory
def memory_limit_mb() -> int | None:
    """This job's memory limit in MB (cgroup v2 or v1), else physical memory, else None. LPS_MEMORY_MB overrides."""
    override = os.environ.get("LPS_MEMORY_MB")
    if override:
        try:
            return int(override)
        except ValueError:
            pass
    for path in ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
        try:
            raw = Path(path).read_text().strip()
        except OSError:
            continue
        if raw and raw != "max":
            try:
                value = int(raw)
            except ValueError:
                continue
            if value < (1 << 60):           # cgroup v1 reports "unlimited" as a huge number
                return value >> 20
        break
    try:
        return (os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")) >> 20
    except (AttributeError, ValueError, OSError):
        return None


def default_imports(env: LeanEnv, memory_mb: int | None = None) -> tuple[list[str], str]:
    """``import Mathlib`` with enough memory, else the broad prelude (modules missing at this commit dropped)."""
    mem = memory_limit_mb() if memory_mb is None else memory_mb
    if (mem is None or mem >= FULL_MATHLIB_MIN_MB) and env.has_module("Mathlib"):
        return ["Mathlib"], f"import Mathlib ({mem or '?'} MB of memory)"
    present = [m for m in BROAD_PRELUDE if env.has_module(m)]
    dropped = len(BROAD_PRELUDE) - len(present)
    return present, (f"broad prelude of {len(present)} modules ({mem} MB of memory is below "
                     f"{FULL_MATHLIB_MIN_MB} MB for all of Mathlib)"
                     + (f"; {dropped} modules missing at this Mathlib commit dropped" if dropped else ""))


# ------------------------------------------------------------------------------------- locking
class FileLock:
    """An exclusive lock on a file that the kernel releases when the holder dies (flock on Linux, msvcrt on
    Windows). Waits up to ``timeout`` seconds, logging every ``every`` seconds."""

    def __init__(self, path: Path, timeout: float = 7200, log=print, every: float = 60, poll: float = 2.0):
        self.path, self.timeout, self.log, self.every, self.poll = Path(path), timeout, log, every, poll
        self.fh = None
        self.waited = 0.0

    def _try(self) -> bool:
        try:
            if os.name == "nt":
                import msvcrt
                self.fh.seek(0)
                msvcrt.locking(self.fh.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            return False

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.fh = open(self.path, "a+")
        t0 = last = time.monotonic()
        while not self._try():
            now = time.monotonic()
            if now - t0 > self.timeout:
                self.fh.close()
                raise LeanUnavailable(f"timed out after {self.timeout:.0f}s waiting for the lock {self.path.name}")
            if now - last >= self.every:
                last = now
                self.log(f"  waiting for another job's Lean + Mathlib install ({now - t0:.0f}s)")
            time.sleep(self.poll)
        self.waited = time.monotonic() - t0
        if os.name != "nt":                 # who holds it, for a person looking at the cache
            try:
                self.fh.seek(0)
                self.fh.truncate()
                self.fh.write(json.dumps({"pid": os.getpid(), "host": socket.gethostname(), "t": time.time()}))
                self.fh.flush()
            except OSError:
                pass
        return self

    def __exit__(self, *exc):
        try:
            if os.name == "nt":
                import msvcrt
                self.fh.seek(0)
                msvcrt.locking(self.fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.fh.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        self.fh.close()
        return False


# ------------------------------------------------------------------------------- Mathlib install
def pin_name(version: str = DEFAULT_VERSION, rev: str = MATHLIB_REV) -> str:
    return f"lean-{version}-mathlib-{rev[:12]}"


def install_roots(scratch: Path, writable: bool = True) -> list[tuple[Path, bool]]:
    """(directory, shared) candidates: the platform cache first, then this run's scratch. With ``writable=False``
    a cache this job can only read still counts (an install made by another job can be used, not made)."""
    roots = []
    cache = os.environ.get("LPS_CACHE_DIR") or os.environ.get("AGENT_CACHE_DIR")
    if cache:
        d = Path(cache) / CACHE_NAME
        if d.is_dir() and os.access(d, (os.W_OK | os.X_OK) if writable else (os.R_OK | os.X_OK)):
            roots.append((d, True))
    roots.append((Path(scratch) / CACHE_NAME, False))
    return roots


def read_marker(base: Path, version: str = DEFAULT_VERSION, rev: str = MATHLIB_REV) -> dict | None:
    """The install's marker if it is complete and matches the pin, else None (cheap: no Lean is run)."""
    try:
        meta = json.loads((Path(base) / MARKER).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(meta, dict) or meta.get("format") != INSTALL_FORMAT or meta.get("lean_version") != version \
            or meta.get("mathlib_rev") != rev:
        return None
    lean = Path(base) / str(meta.get("lean_bin") or "-")
    if not lean.is_file() or not os.access(lean, os.X_OK):
        return None
    paths = [Path(base) / p for p in meta.get("lean_path") or []]
    if not paths or not any((p / "Mathlib.olean").is_file() for p in paths):
        return None
    return meta


def _env_from_install(base: Path, meta: dict, prelude, workdir: Path, shared: bool) -> LeanEnv:
    lean = base / meta["lean_bin"]
    env = LeanEnv("download", lean, [str(base / p) for p in meta["lean_path"]], [], meta.get("lean_version_line") or "",
                  workdir, [f"Mathlib {meta.get('mathlib_tag') or ''} ({str(meta.get('mathlib_rev', ''))[:12]}) "
                            f"installed {meta.get('installed_at', '?')} in "
                            f"{'the shared cache ' + str(base) if shared else 'scratch (this run only)'}"],
                  install={**meta, "root": str(base)}, shared=shared)
    env.version = _lean_version(lean) or env.version
    if prelude:
        env.prelude = list(prelude)
    else:
        env.prelude, why = default_imports(env)
        env.notes.append(why)
    return env


def _mathlib(prelude, workdir: Path, scratch: Path, log, install: bool, wait_seconds: float = 7200,
             builder=None) -> LeanEnv | None:
    for root, shared in install_roots(scratch, writable=False):
        base = root / pin_name()
        meta = read_marker(base)
        if meta:
            return _env_from_install(base, meta, prelude, workdir, shared)
    if not install:
        return None
    root, shared = install_roots(scratch)[0]
    base = ensure_install(root, log, wait_seconds=wait_seconds, builder=builder)
    return _env_from_install(base, read_marker(base), prelude, workdir, shared)


def ensure_install(root: Path, log=print, *, wait_seconds: float = 7200, builder=None,
                   version: str = DEFAULT_VERSION, rev: str = MATHLIB_REV) -> Path:
    """Installs Lean + Mathlib at ``root/<pin>`` unless a valid install is there. Atomic: one job builds in
    ``root/.<pin>.tmp-<id>`` under ``root/.<pin>.lock`` and renames it into place; the others wait on the lock and
    then find the finished install. ``builder(tmp_dir, log, version=, rev=) -> marker fields`` does the work
    (``build_install``; tests pass a fake)."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    name = pin_name(version, rev)
    base = root / name
    if read_marker(base, version, rev):
        return base
    with FileLock(root / f".{name}.lock", timeout=wait_seconds, log=log) as lock:
        if read_marker(base, version, rev):
            if lock.waited > 1:
                log("  another job finished the Lean + Mathlib install while this one waited")
            return base
        for stale in root.glob(f".{name}.tmp-*"):          # left by a job that died while holding the lock
            shutil.rmtree(stale, ignore_errors=True)
        if base.exists():
            broken = root / f".{name}.broken-{int(time.time())}"
            log(f"  the install at {base} is incomplete or damaged; replacing it")
            os.replace(base, broken)
            shutil.rmtree(broken, ignore_errors=True)
        if builder is None:
            free = shutil.disk_usage(root).free >> 30
            if free < MIN_FREE_GB:
                raise LeanUnavailable(f"only {free} GiB free under {root}; Lean + Mathlib needs about {MIN_FREE_GB} GiB")
        tmp = root / f".{name}.tmp-{uuid.uuid4().hex[:8]}"
        tmp.mkdir()
        try:
            meta = (builder or build_install)(tmp, log, version=version, rev=rev)
            meta = {**meta, "format": INSTALL_FORMAT, "lean_version": version, "mathlib_rev": rev,
                    "mathlib_tag": MATHLIB_TAG if rev == MATHLIB_REV else None, "mathlib_url": MATHLIB_URL,
                    "installed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "host": socket.gethostname()}
            (tmp / MARKER).write_text(json.dumps(meta, indent=1), encoding="utf-8")
            if not read_marker(tmp, version, rev):
                raise LeanUnavailable("the new install failed its own check (no lean binary or Mathlib.olean)")
            os.replace(tmp, base)
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
    log(f"Lean + Mathlib installed at {base}")
    return base


def _run_logged(args: list[str], cwd: Path, env: dict, log, timeout: float, what: str) -> None:
    """Runs a command, logging a line of its output at most every 20 s; raises LeanUnavailable on failure."""
    t0, last, tail = time.time(), 0.0, []
    proc = subprocess.Popen(args, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace")
    timer = threading.Timer(timeout, proc.kill)
    timer.start()
    try:
        for line in proc.stdout:
            line = line.rstrip()
            if not line:
                continue
            tail = (tail + [line])[-15:]
            if time.time() - last > 20:
                last = time.time()
                log(f"  {what}: {line[:200]}")
        code = proc.wait()
    finally:
        timer.cancel()
    if code != 0:
        late = " (timed out)" if time.time() - t0 >= timeout else ""
        raise LeanUnavailable(f"{what} failed with exit code {code}{late}: " + " | ".join(tail[-4:])[:800])
    log(f"  {what}: done in {time.time() - t0:.0f}s")


def _git(args: list[str], cwd: Path, env: dict, timeout: float = 900) -> None:
    subprocess.run(["git", *args], cwd=cwd, env=env, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                   timeout=timeout)


def _shallow_checkout(url: str, rev: str, dest: Path, env: dict) -> bool:
    """A depth-1 clone at one commit, so Lake finds the package at the manifest's revision and fetches nothing."""
    try:
        dest.mkdir(parents=True, exist_ok=True)
        _git(["init", "-q"], dest, env)
        _git(["remote", "add", "origin", url], dest, env)
        _git(["fetch", "-q", "--depth", "1", "origin", rev], dest, env)
        _git(["checkout", "-q", "--detach", "FETCH_HEAD"], dest, env)
        return True
    except (OSError, subprocess.SubprocessError):
        shutil.rmtree(dest, ignore_errors=True)
        return False


def build_install(tmp: Path, log=print, *, version: str = DEFAULT_VERSION, rev: str = MATHLIB_REV) -> dict:
    """Downloads the toolchain, creates the Lake project and fetches Mathlib's prebuilt oleans. Returns the marker
    fields that describe the layout (paths relative to the install)."""
    if not sys.platform.startswith("linux"):
        raise LeanUnavailable("the download installs the Linux toolchain; on this machine use lean: system or dataset")
    missing = [t for t in ("git", "curl") if not shutil.which(t)]
    if missing:
        raise LeanUnavailable(f"{' and '.join(missing)} not found (the runtime image needs them for the download)")
    t0 = time.time()
    log(f"installing Lean {version} + Mathlib {MATHLIB_TAG if rev == MATHLIB_REV else rev[:12]} into {tmp.parent}")
    log(f"downloading the Lean {version} Linux toolchain (about 950 MB)")
    zpath = download(RELEASE_URL.format(v=version), tmp / "lean-toolchain.zip", log)
    lean = extract_toolchain(zpath, tmp / "toolchain", log, full=True)   # lake compiles Mathlib's cache tool
    zpath.unlink(missing_ok=True)
    bindir = lean.parent
    proj = tmp / "project"
    pkgs = proj / ".lake" / "packages"
    pkgs.mkdir(parents=True)
    (proj / "lean-toolchain").write_text(f"leanprover/lean4:v{version}\n", encoding="utf-8")
    (proj / "lakefile.toml").write_text(
        f'name = "lps_mathlib"\n\n[[require]]\nname = "mathlib"\ngit = "{MATHLIB_URL}"\nrev = "{rev}"\n',
        encoding="utf-8")
    for d in ("home", "tmp", "mathlib-cache", "xdg-cache"):
        (tmp / d).mkdir(exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k not in ("LEAN_PATH", "LEAN_SYSROOT", "ELAN_TOOLCHAIN")}
    env.update({"PATH": f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}", "HOME": str(tmp / "home"),
                "TMPDIR": str(tmp / "tmp"), "MATHLIB_CACHE_DIR": str(tmp / "mathlib-cache"),
                "XDG_CACHE_HOME": str(tmp / "xdg-cache"), "GIT_TERMINAL_PROMPT": "0"})
    log("fetching Mathlib and its dependencies (depth-1 git checkouts)")
    seeded = _shallow_checkout(MATHLIB_URL, rev, pkgs / "mathlib", env)
    if seeded:
        try:
            upstream = json.loads((pkgs / "mathlib" / "lake-manifest.json").read_text(encoding="utf-8"))
            entries = []
            for pkg in upstream.get("packages") or []:
                if pkg.get("type") != "git" or not _shallow_checkout(pkg["url"], pkg["rev"], pkgs / pkg["name"], env):
                    raise LeanUnavailable(f"could not fetch {pkg.get('name')}")
                entries.append({**pkg, "inherited": True})
            config = "lakefile.toml" if (pkgs / "mathlib" / "lakefile.toml").is_file() else "lakefile.lean"
            entries.insert(0, {"url": MATHLIB_URL, "type": "git", "subDir": None, "scope": "", "rev": rev,
                               "name": "mathlib", "manifestFile": "lake-manifest.json", "inputRev": rev,
                               "inherited": False, "configFile": config})
            (proj / "lake-manifest.json").write_text(json.dumps(
                {"version": upstream.get("version", "1.1.0"), "packagesDir": ".lake/packages", "packages": entries,
                 "name": "lps_mathlib", "lakeDir": ".lake"}, indent=1), encoding="utf-8")
        except (OSError, ValueError, KeyError, LeanUnavailable) as exc:
            log(f"  depth-1 checkouts incomplete ({str(exc)[:200]}); Lake will clone the packages itself")
            seeded = False
    lake = str(bindir / ("lake.exe" if os.name == "nt" else "lake"))
    try:
        if not seeded:
            raise LeanUnavailable("packages not prepared")
        _run_logged([lake, "exe", "cache", "get"], proj, env, log, 3600, "lake exe cache get")
    except LeanUnavailable as exc:
        if seeded:
            log(f"  retrying with a plain lake update ({str(exc)[:200]})")
        shutil.rmtree(pkgs, ignore_errors=True)
        (proj / "lake-manifest.json").unlink(missing_ok=True)
        pkgs.mkdir(parents=True, exist_ok=True)
        _run_logged([lake, "update"], proj, env, log, 5400, "lake update")
        _run_logged([lake, "exe", "cache", "get"], proj, env, log, 3600, "lake exe cache get")
    try:   # anything the cache did not cover is built here (normally nothing is left)
        _run_logged([lake, "build", "--no-build", "Mathlib"], proj, env, log, 1800, "lake build --no-build Mathlib")
    except LeanUnavailable:
        log("  some Mathlib files are not in the cache; building them (this can take a while)")
        _run_logged([lake, "build", "Mathlib"], proj, env, log, 4 * 3600, "lake build Mathlib")
    shutil.rmtree(tmp / "mathlib-cache", ignore_errors=True)      # compressed copies of what is now unpacked
    lean_path = sorted(str(p.relative_to(tmp)).replace(os.sep, "/") for p in pkgs.glob("*/.lake/build/lib/lean")
                       if p.is_dir())
    if not any((tmp / p / "Mathlib.olean").is_file() for p in lean_path):
        raise LeanUnavailable("Mathlib.olean is missing after lake exe cache get")
    check = LeanEnv("download", lean, [str(tmp / p) for p in lean_path],
                    ["Mathlib.Data.Real.Basic", "Mathlib.Tactic.NormNum"], "", tmp / "tmp")
    res = check.compile(check.header() + "example : (2 : ℝ) + 2 = 4 := by norm_num\n", timeout=900)
    errors = [m for m in res.messages if m.severity == "error"]
    if res.crashed or errors:
        raise LeanUnavailable("the installed Mathlib does not compile a test file: "
                              + (errors[0].short(400) if errors else res.raw_tail[-400:]))
    shutil.rmtree(tmp / "tmp", ignore_errors=True)
    log(f"Lean + Mathlib ready in {time.time() - t0:.0f}s (test file compiled in {res.seconds:.0f}s)")
    return {"lean_bin": str(lean.relative_to(tmp)).replace(os.sep, "/"), "lean_path": lean_path,
            "lean_version_line": _lean_version(lean)}
