"""A persistent Lean REPL (leanprover-community/repl) so the imports are loaded once, not on every compile.

Every batch compile with ``lean --json`` re-loads the imports; with all of Mathlib that is most of the time
spent (run L3 spent about 2,500 s compiling). The REPL loads the header (imports, options, vetted context) once
as environment ``env``; each later batch is sent as ``{"cmd": <rest of the file>, "env": env}`` and is
elaborated on top of it, so the result is the same as compiling the whole file.

Protocol: one JSON object per command, followed by a blank line; the reply is one JSON object (possibly over
several lines) followed by a blank line, with ``messages`` [{severity, pos{line, column}, endPos, data}] whose
lines count from the start of the command. A command that hangs kills the process; the next compile starts a
new one. The binary must be built for the same Lean version as the toolchain (``LPS_REPL_BIN``, or
``repl/.lake/build/bin/repl`` next to the Mathlib install).
"""
from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
import time
from pathlib import Path


class ReplError(RuntimeError):
    pass


class LeanRepl:
    def __init__(self, exe: Path, lean_path: list[str], cwd: Path, header: str, start_timeout: float = 1800):
        self.exe, self.lean_path, self.cwd, self.header = Path(exe), list(lean_path), Path(cwd), header
        self.header_lines = header.count("\n")
        self.start_timeout = start_timeout
        self.proc: subprocess.Popen | None = None
        self.lines: queue.Queue = queue.Queue()
        self.env: int | None = None
        self.commands = 0
        self.restarts = 0

    # ------------------------------------------------------------------------------------------ process
    def start(self) -> None:
        self.close()
        env = {**os.environ, "LEAN_PATH": os.pathsep.join(self.lean_path)}
        self.cwd.mkdir(parents=True, exist_ok=True)
        self.proc = subprocess.Popen([str(self.exe)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
                                     cwd=self.cwd, env=env, bufsize=1)
        self.lines = queue.Queue()
        threading.Thread(target=self._pump, args=(self.proc, self.lines), daemon=True).start()
        reply = self._send({"cmd": self.header}, self.start_timeout)
        errors = [m for m in reply.get("messages") or [] if m.get("severity") == "error"]
        if errors or not isinstance(reply.get("env"), int):
            self.close()
            raise ReplError("the REPL could not load the header: " + (errors[0].get("data", "")[:400] if errors
                                                                        else json.dumps(reply)[:400]))
        self.env = reply["env"]
        self.restarts += 1

    @staticmethod
    def _pump(proc, lines: queue.Queue) -> None:
        for line in proc.stdout:
            lines.put(line)
        lines.put(None)

    def _send(self, obj: dict, timeout: float) -> dict:
        if self.proc is None or self.proc.poll() is not None:
            raise ReplError("the REPL is not running")
        self.proc.stdin.write(json.dumps(obj, ensure_ascii=False) + "\n\n")
        self.proc.stdin.flush()
        deadline, buf = time.monotonic() + timeout, []
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                self.close()
                raise TimeoutError("the REPL timed out")
            try:
                line = self.lines.get(timeout=min(left, 5))
            except queue.Empty:
                continue
            if line is None:
                self.close()
                raise ReplError("the REPL exited")
            if line.strip() == "" and buf:
                try:
                    return json.loads("".join(buf))
                except ValueError:
                    continue                    # a blank line inside a message: keep reading
            elif line.strip():
                buf.append(line)

    def close(self) -> None:
        if self.proc is not None:
            try:
                self.proc.kill()
                self.proc.wait(timeout=10)
            except (OSError, subprocess.SubprocessError):
                pass
        self.proc, self.env = None, None

    # ---------------------------------------------------------------------------------------- compiling
    def handles(self, source: str) -> bool:
        return source.startswith(self.header)

    def compile(self, source: str, timeout: float) -> tuple[list[dict], bool]:
        """(messages with file line numbers, timed_out). Raises ReplError if the REPL cannot be used."""
        if self.proc is None or self.env is None:
            self.start()
        rest = source[len(self.header):]
        self.commands += 1
        try:
            reply = self._send({"cmd": rest, "env": self.env}, timeout)
        except TimeoutError:
            return [], True
        if "message" in reply and "messages" not in reply:          # the REPL's own error (bad env, ...)
            raise ReplError(str(reply["message"])[:400])
        out = []
        for m in reply.get("messages") or []:
            pos, endp = m.get("pos") or {}, m.get("endPos") or pos
            out.append({"severity": m.get("severity", "?"), "pos": {"line": int(pos.get("line", 0)) + self.header_lines,
                                                                  "column": pos.get("column", 0)},
                        "endPos": {"line": int((endp or {}).get("line", 0) or 0) + self.header_lines,
                                   "column": (endp or {}).get("column", 0)}, "data": m.get("data", "")})
        return out, False


def find_binary(install_root: str | None) -> Path | None:
    env = os.environ.get("LPS_REPL_BIN")
    if env and Path(env).is_file():
        return Path(env)
    if install_root:
        for rel in ("repl/.lake/build/bin/repl", "repl/.lake/build/bin/repl.exe"):
            p = Path(install_root) / rel
            if p.is_file():
                return p
    return None
