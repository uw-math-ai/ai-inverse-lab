"""Model access through the Research Agent Workplace connection (agents/instructions.md section 5).

Two kinds of call, mirroring how AI-Scientist-v3 drives coding agents:

* ``ask(prompt)``        one turn, no tools. The orchestrator (plan tier astra) uses it for ideation,
                         variant/analysis selection, paper writing and review.
* ``run_agent(prompt)``  a headless coding agent with file tools (and optionally a shell) working in a
                         scratch directory. Workers (plan tier sol) use it to implement candidates.
                         Claude Code and Codex run as real agents. OpenRouter and the OpenAI API have
                         no agent CLI, so they fall back to a file protocol: the model returns whole
                         files between ``<<<FILE path>>>`` / ``<<<END FILE>>>`` markers and the harness
                         writes them inside the allowed directories.

Credentials are never printed. Every call adds its tokens to ``platform_usage``.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from .util import SHARED_DIR, append_jsonl, log, now_iso, safe_rel

if str(SHARED_DIR) not in sys.path:
    sys.path.insert(0, str(SHARED_DIR))
try:
    import platform_usage  # agents/shared/platform_usage.py
except ImportError:  # pragma: no cover - outside the agents/ tree
    platform_usage = None

PROVIDERS = ("claude", "codex", "openrouter", "openai")
AGENT_CLI_PROVIDERS = ("claude", "codex")
MODEL_VARS = {"claude": "CLAUDE_MODEL", "codex": "CODEX_MODEL", "openrouter": "OPENROUTER_MODEL", "openai": "OPENAI_MODEL"}
USAGE_LIMIT_RE = re.compile(r"(hit your .{0,40}limit|usage limit|rate limit|quota)", re.I)
FILE_BLOCK_RE = re.compile(r"<<<FILE\s+([^>\n]+?)\s*>>>\n(.*?)\n?<<<END FILE>>>", re.S)

_lock = threading.Lock()


class LLMError(RuntimeError):
    pass


class UsageLimitError(LLMError):
    """The plan behind the connection refused the call (subscription or rate limit)."""


@dataclass
class Usage:
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_tokens: int = 0
    cost_usd: float = 0.0
    seconds: float = 0.0
    by_role: dict = field(default_factory=dict)

    @property
    def tokens(self) -> int:
        return self.input_tokens + self.output_tokens + self.cache_tokens

    def as_dict(self) -> dict:
        return {"calls": self.calls, "tokens": self.tokens, "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens, "cache_tokens": self.cache_tokens,
                "cost_usd": round(self.cost_usd, 6), "seconds": round(self.seconds, 1), "by_role": self.by_role}


@dataclass
class Reply:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    cache_tokens: int = 0
    cost_usd: float = 0.0
    seconds: float = 0.0
    written_files: list = field(default_factory=list)


class Model:
    """The run's connection. ``mock=True`` (input llm=none) never calls a provider."""

    def __init__(self, *, mock: bool = False, workdir: Path = Path("/work/llm"), tier: str | None = None,
                 ledger: Path | None = None, call_timeout: float = 1800):
        self.mock = mock
        self.provider = None if mock else os.environ.get("AGENT_PROVIDER")
        if not mock and self.provider not in PROVIDERS:
            raise LLMError("No model connection: select a Claude Code, Codex, OpenRouter or OpenAI connection, "
                           "or set the input llm to 'none' for an offline smoke run.")
        self.model = None if mock else (os.environ.get("AGENT_MODEL") or os.environ.get(MODEL_VARS[self.provider]) or None)
        self.tier = tier or os.environ.get("AGENT_PLAN_TIER")
        self.workdir = Path(workdir)
        self.workdir.mkdir(parents=True, exist_ok=True)
        self.ledger = ledger
        self.call_timeout = call_timeout
        self.usage = Usage()
        self.degraded: list[str] = []

    # ------------------------------------------------------------------ public API
    def describe(self) -> str:
        if self.mock:
            return "offline mock (llm=none, no model calls)"
        return f"{self.provider}" + (f" / {self.model}" if self.model else " / provider default") + \
            (f" (plan tier {self.tier})" if self.tier else "")

    @property
    def has_agent_cli(self) -> bool:
        return self.provider in AGENT_CLI_PROVIDERS

    def ask(self, prompt: str, *, role: str, timeout: float | None = None, retries: int = 1) -> str:
        """One tool-free turn; returns the response text."""
        if self.mock:
            raise LLMError("mock model: callers must use their offline policy")
        last: Exception | None = None
        for attempt in range(retries + 1):
            try:
                reply = getattr(self, f"_ask_{self.provider}")(prompt, float(timeout or self.call_timeout))
                self._account(role, reply)
                return reply.text
            except UsageLimitError:
                raise
            except LLMError as exc:
                last = exc
                log(f"model call for {role} failed ({exc}); " + ("retrying" if attempt < retries else "giving up"))
                time.sleep(5 * (attempt + 1))
        raise LLMError(str(last))

    def run_agent(self, prompt: str, *, cwd: Path, role: str, allow_shell: bool, write_roots: list[Path],
                  timeout: float | None = None, max_turns: int = 120, context_files: list[Path] | None = None) -> Reply:
        """A headless coding agent working inside ``cwd``. Returns the final message (and files written
        by the file protocol for providers without an agent CLI)."""
        if self.mock:
            raise LLMError("mock model: callers must use their offline policy")
        timeout = float(timeout or self.call_timeout)
        if self.provider == "claude":
            reply = self._agent_claude(prompt, cwd, allow_shell, timeout, max_turns)
        elif self.provider == "codex":
            reply = self._agent_codex(prompt, cwd, timeout)
        else:
            reply = self._agent_file_protocol(prompt, cwd, write_roots, timeout, context_files or [])
        self._account(role, reply)
        return reply

    # ------------------------------------------------------------------ accounting
    def _account(self, role: str, reply: Reply) -> None:
        with _lock:
            u = self.usage
            u.calls += 1
            u.input_tokens += reply.input_tokens
            u.output_tokens += reply.output_tokens
            u.cache_tokens += reply.cache_tokens
            u.cost_usd += reply.cost_usd
            u.seconds += reply.seconds
            r = u.by_role.setdefault(role, {"calls": 0, "tokens": 0, "cost_usd": 0.0})
            r["calls"] += 1
            r["tokens"] += reply.input_tokens + reply.output_tokens + reply.cache_tokens
            r["cost_usd"] = round(r["cost_usd"] + reply.cost_usd, 6)
        if platform_usage is not None:
            platform_usage.add_usage(tokens=reply.input_tokens + reply.output_tokens + reply.cache_tokens,
                                     cost_usd=reply.cost_usd)
        if self.ledger:
            append_jsonl(self.ledger, {"t": now_iso(), "role": role, "provider": self.provider, "model": self.model,
                                       "tier": self.tier, "input_tokens": reply.input_tokens,
                                       "output_tokens": reply.output_tokens, "cache_tokens": reply.cache_tokens,
                                       "cost_usd": reply.cost_usd, "seconds": round(reply.seconds, 1)})

    # ------------------------------------------------------------------ providers: one turn
    def _env(self) -> dict:
        return {**os.environ, "CLAUDE_CODE_DISABLE_ATTACHMENTS": "1", "DISABLE_AUTOUPDATER": "1"}

    def _run_cli(self, args: list[str], prompt: str, cwd: Path, timeout: float) -> subprocess.CompletedProcess:
        t0 = time.time()
        try:
            proc = subprocess.run(args, input=prompt, text=True, encoding="utf-8", errors="replace",
                                  capture_output=True, cwd=cwd, env=self._env(), timeout=timeout)
        except subprocess.TimeoutExpired:
            raise LLMError(f"{self.provider} CLI timed out after {int(timeout)} s") from None
        except OSError as exc:
            raise LLMError(f"{self.provider} CLI could not start ({type(exc).__name__})") from None
        proc.elapsed = time.time() - t0  # type: ignore[attr-defined]
        return proc

    def _claude_reply(self, proc) -> Reply:
        try:
            obj = json.loads(proc.stdout)
        except ValueError:
            if proc.returncode != 0:
                tail = (proc.stderr or "")[-300:]
                if USAGE_LIMIT_RE.search(tail):
                    raise UsageLimitError("claude: plan usage limit reached") from None
                raise LLMError(f"claude CLI exited with code {proc.returncode}") from None
            return Reply(proc.stdout, seconds=proc.elapsed)
        if isinstance(obj, list):  # stream-style output: take the result event
            obj = next((e for e in reversed(obj) if isinstance(e, dict) and e.get("type") == "result"), {})
        text = obj.get("result") or ""
        if obj.get("is_error"):
            if USAGE_LIMIT_RE.search(str(text)):
                raise UsageLimitError("claude: plan usage limit reached")
            if obj.get("subtype") != "error_max_turns":
                raise LLMError(f"claude reported an error ({obj.get('subtype') or 'error'})")
        u = obj.get("usage") or {}
        return Reply(text, int(u.get("input_tokens") or 0), int(u.get("output_tokens") or 0),
                     int(u.get("cache_creation_input_tokens") or 0) + int(u.get("cache_read_input_tokens") or 0),
                     float(obj.get("total_cost_usd") or 0.0), proc.elapsed)

    def _ask_claude(self, prompt: str, timeout: float) -> Reply:
        args = ["claude", "-p", "--tools", "", "--setting-sources", "", "--strict-mcp-config",
                "--no-session-persistence", "--max-turns", "1", "--output-format", "json"]
        if self.model:
            args += ["--model", self.model]
        return self._claude_reply(self._run_cli(args, prompt, self.workdir, timeout))

    def _ask_codex(self, prompt: str, timeout: float) -> Reply:
        codex_dir = self.workdir / "codex"
        codex_dir.mkdir(parents=True, exist_ok=True)
        last = codex_dir / f"last_{time.time_ns()}.md"
        args = ["codex", "-a", "never", "-c", 'web_search="disabled"', "--disable", "shell_tool",
                "--disable", "view_image", "exec", "--ephemeral", "--sandbox", "read-only",
                "--skip-git-repo-check", "--output-last-message", str(last)]
        if self.model:
            args += ["--model", self.model]
        proc = self._run_cli([*args, "-"], prompt, codex_dir, timeout)
        return self._codex_reply(proc, last)

    def _codex_reply(self, proc, last: Path) -> Reply:
        text = last.read_text(encoding="utf-8", errors="replace") if last.exists() else ""
        if proc.returncode != 0 and not text:
            if USAGE_LIMIT_RE.search((proc.stderr or "")[-500:] + (proc.stdout or "")[-500:]):
                raise UsageLimitError("codex: plan usage limit reached")
            raise LLMError(f"codex CLI exited with code {proc.returncode}")
        tokens_in = tokens_out = 0
        for match in re.finditer(r'"input_tokens"\s*:\s*(\d+).*?"output_tokens"\s*:\s*(\d+)', proc.stdout or "", re.S):
            tokens_in, tokens_out = int(match.group(1)), int(match.group(2))
        return Reply(text, tokens_in, tokens_out, seconds=proc.elapsed)

    def _post(self, url: str, body: dict, key: str, timeout: float) -> dict:
        import urllib.error
        import urllib.request
        request = urllib.request.Request(url, data=json.dumps(body).encode(),
                                         headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            if exc.code in (402, 429):
                raise UsageLimitError(f"{self.provider}: HTTP {exc.code} (limit or quota)") from None
            raise LLMError(f"{self.provider}: HTTP {exc.code}") from None
        except (urllib.error.URLError, OSError, ValueError) as exc:
            raise LLMError(f"{self.provider}: connection error ({type(exc).__name__})") from None

    def _ask_openrouter(self, prompt: str, timeout: float) -> Reply:
        t0 = time.time()
        model = self.model or "openrouter/free"
        obj = self._post(os.environ["OPENROUTER_BASE_URL"].rstrip("/") + "/chat/completions",
                         {"model": model, "messages": [{"role": "user", "content": prompt}]},
                         os.environ["OPENROUTER_API_KEY"], timeout)
        u = obj.get("usage") or {}
        choice = (obj.get("choices") or [{}])[0]
        return Reply(((choice.get("message") or {}).get("content")) or "", int(u.get("prompt_tokens") or 0),
                     int(u.get("completion_tokens") or 0), 0, float(u.get("cost") or 0.0), time.time() - t0)

    def _ask_openai(self, prompt: str, timeout: float) -> Reply:
        t0 = time.time()
        base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        model = self.model or os.environ.get("OPENAI_MODEL")
        obj = self._post(base + "/responses", {"model": model, "input": prompt}, os.environ["OPENAI_API_KEY"], timeout)
        u = obj.get("usage") or {}
        parts = [c.get("text", "") for item in obj.get("output") or [] if item.get("type") == "message"
                 for c in item.get("content") or [] if c.get("type") == "output_text"]
        return Reply("".join(parts) or obj.get("output_text", ""), int(u.get("input_tokens") or 0),
                     int(u.get("output_tokens") or 0), seconds=time.time() - t0)

    # ------------------------------------------------------------------ providers: coding agents
    def _agent_claude(self, prompt: str, cwd: Path, allow_shell: bool, timeout: float, max_turns: int) -> Reply:
        tools = ["Read", "Write", "Edit", "Glob", "Grep"] + (["Bash"] if allow_shell else [])
        tool_list = ",".join(tools)
        args = ["claude", "-p", "--tools", tool_list, "--allowedTools", tool_list, "--permission-mode", "acceptEdits",
                "--setting-sources", "", "--strict-mcp-config", "--no-session-persistence",
                "--max-turns", str(max_turns), "--output-format", "json"]
        if self.model:
            args += ["--model", self.model]
        return self._claude_reply(self._run_cli(args, prompt, cwd, timeout))

    def _agent_codex(self, prompt: str, cwd: Path, timeout: float) -> Reply:
        # The worker container is the sandbox (read-only root, provider-only network), so Codex's own
        # Landlock sandbox, which does not work inside unprivileged containers, is bypassed.
        last = cwd.parent / f".codex_last_{time.time_ns()}.md"
        args = ["codex", "-a", "never", "-c", 'web_search="disabled"', "--disable", "view_image", "exec",
                "--ephemeral", "--dangerously-bypass-approvals-and-sandbox", "--skip-git-repo-check",
                "--json", "-C", str(cwd), "--output-last-message", str(last)]
        if self.model:
            args += ["--model", self.model]
        proc = self._run_cli([*args, "-"], prompt, cwd, timeout)
        reply = self._codex_reply(proc, last)
        last.unlink(missing_ok=True)
        return reply

    def _agent_file_protocol(self, prompt: str, cwd: Path, write_roots: list[Path], timeout: float,
                             context_files: list[Path]) -> Reply:
        cwd = Path(cwd).resolve()
        shown = []
        budget = 120_000
        for path in context_files:
            path = Path(path)
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            if len(text) > budget:
                continue
            budget -= len(text)
            rel = path.resolve().relative_to(cwd).as_posix() if str(path.resolve()).startswith(str(cwd)) else path.name
            shown.append(f"<<<FILE {rel}>>>\n{text}\n<<<END FILE>>>")
        roots = ", ".join(sorted(p.resolve().relative_to(cwd).as_posix() + "/" for p in write_roots))
        full = (f"{prompt}\n\n# Tool note for this session\nYou cannot run tools or commands. The workspace files "
                f"you need are shown below. To create or change a file, output its COMPLETE new contents as\n"
                f"<<<FILE relative/path>>>\n...contents...\n<<<END FILE>>>\nPaths are relative to the workspace root "
                f"and must lie under: {roots}. Files you do not output stay unchanged. After the files, write a short "
                f"summary of what you did.\n\n# Workspace files\n" + "\n\n".join(shown))
        reply = getattr(self, f"_ask_{self.provider}")(full, timeout)
        allowed = [p.resolve() for p in write_roots]
        for raw_path, content in FILE_BLOCK_RE.findall(reply.text):
            rel = safe_rel(raw_path.strip())
            if not rel:
                continue
            target = (cwd / rel).resolve()
            if not any(str(target).startswith(str(root) + os.sep) or target == root for root in allowed):
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content if content.endswith("\n") else content + "\n", encoding="utf-8")
            reply.written_files.append(rel)
        return reply


# ---------------------------------------------------------------------- response parsing
def extract_json(text: str):
    """The first JSON object/array in a response (bare, fenced, or embedded)."""
    if text is None:
        return None
    text = text.strip()
    try:
        return json.loads(text)
    except ValueError:
        pass
    for match in re.finditer(r"```(?:json)?\s*(.*?)```", text, re.S):
        try:
            return json.loads(match.group(1))
        except ValueError:
            continue
    for open_c, close_c in (("{", "}"), ("[", "]")):
        i, j = text.find(open_c), text.rfind(close_c)
        if 0 <= i < j:
            try:
                return json.loads(text[i:j + 1])
            except ValueError:
                continue
    return None


def extract_blocks(text: str) -> dict[str, str]:
    """Named ``<<<FILE name>>>`` blocks in a response."""
    return {name.strip(): body for name, body in FILE_BLOCK_RE.findall(text or "")}
