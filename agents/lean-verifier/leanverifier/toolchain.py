"""Find a pinned Lean toolchain and run it. Never downloads anything."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

AGENT = Path(__file__).resolve().parent.parent
PIN = json.loads((AGENT / "toolchain.json").read_text(encoding="utf-8"))
LEAN_SOURCES = AGENT / "lean"
MAX_OUTPUT = 8 * 1024 * 1024
LOADERS = ("/lib64/ld-linux-x86-64.so.2", "/lib/ld-linux-aarch64.so.1")


class ToolchainError(RuntimeError):
    """Lean is missing or not the pinned version: nothing can be verified."""


def tree_sha256(root: Path) -> str:
    """Digest of every file's relative path and contents."""
    total = hashlib.sha256()
    for path in sorted((p for p in root.rglob("*") if p.is_file()), key=lambda p: p.relative_to(root).as_posix()):
        with path.open("rb") as handle:
            digest = hashlib.file_digest(handle, "sha256").hexdigest()
        total.update(f"{path.relative_to(root).as_posix()}\0{digest}\n".encode())
    return total.hexdigest()


def _scratch() -> Path:
    base = "/work" if os.path.isdir("/work") and os.access("/work", os.W_OK) else None
    return Path(tempfile.mkdtemp(prefix="lean-", dir=base))


class Lean:
    def __init__(self, timeout: int = 120):
        self.timeout = timeout
        self.argv, self.source = self._find()
        self.sysroot = Path(self.argv[-1]).resolve().parent.parent
        self.dir = _scratch()
        version = self._exec(["--version"])
        self.version = version["output"].strip()
        if version["code"] != 0 or not re.search(rf"version {re.escape(PIN['lean_version'])}[,)\s]", self.version):
            raise ToolchainError(f"Lean from {self.source} is not the pinned {PIN['lean_version']} "
                                 f"(exit {version['code']}): {self.version[:200]}")

    def _find(self):
        if os.environ.get("LEAN_BIN"):
            return [os.environ["LEAN_BIN"]], "LEAN_BIN"
        datasets = os.environ.get("AGENT_DATASETS_DIR")
        for root in sorted(Path(datasets).iterdir()) if datasets else []:
            lean = root / "bin" / "lean"
            if not lean.is_file():
                continue
            # A dataset is untrusted input, so it only runs if it is byte-for-byte the reviewed bundle.
            if tree_sha256(root) != PIN["bundle_sha256"]:
                raise ToolchainError(f"dataset {root.name!r} looks like a Lean toolchain but does not match the "
                                     "pinned digest in toolchain.json; refusing to execute it")
            if os.access(lean, os.X_OK):
                return [str(lean)], f"dataset {root.name}"
            loader = next((l for l in LOADERS if os.path.exists(l)), None)
            if not loader:
                raise ToolchainError("the dataset's bin/lean is not executable and no dynamic loader was found")
            return [loader, str(lean)], f"dataset {root.name} via {loader}"
        found = shutil.which("lean")
        if found:
            return [found], "PATH"
        raise ToolchainError(
            f"Lean {PIN['lean_version']} was not found. Select the Lean toolchain dataset when launching, or ask "
            "the operator to add Lean to the runtime image (see README). Nothing was verified.")

    def _exec(self, args, timeout=None):
        # Minimal environment: no credentials, no inherited LEAN_PATH.
        # The toolchain's own library is listed explicitly because, when started through the dynamic
        # loader, Lean cannot find it relative to its executable.
        env = {"PATH": os.environ.get("PATH", ""), "HOME": str(self.dir), "LANG": "C.UTF-8",
               "LEAN_PATH": os.pathsep.join([str(self.dir), str(self.sysroot / "lib" / "lean")])}
        with tempfile.TemporaryFile() as out:
            try:
                process = subprocess.Popen([*self.argv, *args], cwd=self.dir, env=env, stdin=subprocess.DEVNULL,
                                           stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
            except OSError as exc:
                raise ToolchainError(f"Lean from {self.source} could not start: {exc}") from None
            timed_out = False
            try:
                process.wait(timeout or self.timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(process.pid, 9)
                process.wait()
            out.seek(0)
            raw = out.read(MAX_OUTPUT + 1)
        return {"code": process.returncode, "timed_out": timed_out, "truncated": len(raw) > MAX_OUTPUT,
                "output": raw[:MAX_OUTPUT].decode("utf-8", "replace")}

    def compile(self, name: str, source: str, olean: bool = False) -> dict:
        """Compile one file. `ok` means exit 0, no error message, no timeout, no truncated output."""
        path = self.dir / f"{name}.lean"
        path.write_text(source, encoding="utf-8")
        target = self.dir / f"{name}.olean"
        target.unlink(missing_ok=True)
        result = self._exec(["--json", "-j1", "-M1500", *(["-o", str(target)] if olean else []), path.name])
        messages = []
        for line in result["output"].splitlines():
            try:
                item = json.loads(line)
            except ValueError:
                item = {"severity": "error", "data": line} if line.strip() and result["code"] else None
            if isinstance(item, dict) and "severity" in item:
                messages.append({"severity": item["severity"], "line": (item.get("pos") or {}).get("line"),
                                 "text": str(item.get("data", ""))[:4000]})
        result["messages"] = messages
        result["ok"] = (result["code"] == 0 and not result["timed_out"] and not result["truncated"]
                        and not any(m["severity"] == "error" for m in messages)
                        and (not olean or target.is_file()))
        return result

    def library(self):
        done = self.compile("FormalAgent", (LEAN_SOURCES / "FormalAgent.lean").read_text(encoding="utf-8"), True)
        if not done["ok"]:
            raise ToolchainError("the bundled FormalAgent library did not compile: " + done["output"][:800])

    def audit(self, script: str = "Audit.lean") -> dict:
        source = self.dir / script
        shutil.copyfile(LEAN_SOURCES / script, source)
        result = self._exec(["--run", source.name, str(self.sysroot), str(self.dir)])
        if not result["timed_out"]:
            for line in result["output"].splitlines():
                try:
                    report = json.loads(line)
                except ValueError:
                    continue
                if isinstance(report, dict) and {"ok", "reason", "axioms"} <= set(report):
                    report["ok"] = report["ok"] is True and result["code"] == 0
                    return report
        return {"ok": False, "reason": "audit timed out" if result["timed_out"]
                else "audit did not finish: " + result["output"][:500], "axioms": [], "declarations": [], "theorems": []}

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)
