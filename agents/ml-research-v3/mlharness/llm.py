"""LLM / coding-agent backends.

Every agent talks to a model through ``LLMBackend.complete(system, prompt)`` and must cope with
``None``/failure by falling back to its built-in heuristics, so a run never depends on a model.

Backends
--------
none        : no model; agents use heuristic policies (deterministic, offline, free).
claude_code : Claude Code headless (``claude -p --output-format json``), tools disabled.
anthropic   : Anthropic Messages API via the official ``anthropic`` SDK.
codex       : OpenAI Codex CLI (``codex exec``), read-only sandbox.
platform    : [agents/ml-research-v3] the Research Agent Workplace connection (AGENT_PROVIDER = claude |
              codex | openrouter | openai), invoked as in agents/instructions.md section 5, at plan tier
              ``sol``; usage is reported through agents/shared/platform_usage.py.
auto        : platform (if AGENT_PROVIDER is set) -> anthropic (if SDK + credentials) -> claude_code
              -> codex -> none.
"""
from __future__ import annotations

import glob
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path


class LLMError(RuntimeError):
    pass


@dataclass
class LLMResponse:
    text: str
    seconds: float
    backend: str
    model: str | None = None
    cost_usd: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    # Prompt-cache input is billed separately from ``input_tokens`` (Claude Code reports almost all
    # prompt tokens here), so token accounting must include both fields.
    cache_creation_tokens: int | None = None
    cache_read_tokens: int | None = None
    thinking_tokens: int | None = None
    model_usage: dict | None = None      # per-model breakdown when the backend reports one
    waited_seconds: float = 0.0          # time paused for a subscription usage-limit reset (included in seconds)
    plan_tier: str | None = None         # [agents/ml-research-v3] plan tier the call actually ran at

    def usage_record(self) -> dict:
        """Token/cost fields for the artifact ledger (never includes prompt or response text)."""
        return {"input_tokens": self.input_tokens, "output_tokens": self.output_tokens,
                "cache_creation_tokens": self.cache_creation_tokens, "cache_read_tokens": self.cache_read_tokens,
                "thinking_tokens": self.thinking_tokens, "model_usage": self.model_usage,
                "usage_limit_wait_seconds": round(self.waited_seconds, 1) if self.waited_seconds else None}


USAGE_LIMIT = re.compile(r"hit your .{0,40}limit", re.I)


def usage_limit_wait(message: str, now: float | None = None, default: float = 1800.0) -> float:
    """Seconds until a Claude subscription limit resets, parsed from e.g. 'resets 2:10am (...)'."""
    import datetime as dt
    m = re.search(r"resets\s+(\d{1,2})(?::(\d{2}))?\s*([ap]m)", message or "", re.I)
    if not m:
        return default
    hour, minute, ampm = int(m.group(1)) % 12, int(m.group(2) or 0), m.group(3).lower()
    hour += 12 if ampm == "pm" else 0
    cur = dt.datetime.fromtimestamp(now if now is not None else time.time())
    target = cur.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if target <= cur:
        target += dt.timedelta(days=1)
    return min((target - cur).total_seconds(), 6 * 3600.0)


def _model_usage(raw) -> dict | None:
    if not isinstance(raw, dict):
        return None
    keys = ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens",
            "thinkingTokens", "costUSD")
    return {m: {k: v.get(k) for k in keys} for m, v in raw.items() if isinstance(v, dict)}


class LLMBackend:
    name = "base"
    is_null = False
    model = None

    def complete(self, system: str, prompt: str, timeout: float | None = None) -> LLMResponse:
        raise NotImplementedError

    def describe(self) -> str:
        return f"{self.name}" + (f" ({self.model})" if self.model else "")


class NullLLM(LLMBackend):
    name = "none"
    is_null = True

    def complete(self, system, prompt, timeout=None):
        raise LLMError("no LLM backend configured")


def _newest(paths):
    paths = [p for p in paths if os.path.isfile(p)]
    return sorted(paths, key=os.path.getmtime)[-1] if paths else None


def find_claude_cli() -> str | None:
    if os.environ.get("MLH_CLAUDE_CLI"):
        return os.environ["MLH_CLAUDE_CLI"]
    exe = shutil.which("claude")
    if exe:
        return exe
    home = Path.home()
    pats = [str(home / ".vscode" / "extensions" / "anthropic.claude-code-*" / "resources" / "native-binary" / "claude*"),
            str(home / ".cursor" / "extensions" / "anthropic.claude-code-*" / "resources" / "native-binary" / "claude*"),
            str(home / ".local" / "bin" / "claude*"), str(home / ".claude" / "local" / "claude*")]
    return _newest([p for pat in pats for p in glob.glob(pat)])


def find_codex_cli() -> str | None:
    if os.environ.get("MLH_CODEX_CLI"):
        return os.environ["MLH_CODEX_CLI"]
    exe = shutil.which("codex")
    if exe:
        return exe
    import platform
    home = Path.home()
    osname = {"nt": "windows", "posix": "darwin" if platform.system() == "Darwin" else "linux"}[os.name]
    exe = "codex.exe" if os.name == "nt" else "codex"
    pat = str(home / ".vscode" / "extensions" / "openai.chatgpt-*" / "bin" / f"{osname}-*" / exe)
    return _newest(glob.glob(pat))


class ClaudeCodeLLM(LLMBackend):
    """Claude Code in headless print mode. Runs in an empty scratch dir with all tools disabled,
    so it acts as a pure reasoning/code-writing agent; the harness executes everything itself."""
    name = "claude_code"

    def __init__(self, exe: str, model: str | None = None, effort: str | None = None,
                 timeout: float = 300, workdir: Path | None = None):
        self.exe, self.model, self.effort, self.timeout = exe, model, effort, timeout
        self.workdir = Path(workdir or tempfile.mkdtemp(prefix="mlh_claude_"))
        self.workdir.mkdir(parents=True, exist_ok=True)

    def complete(self, system, prompt, timeout=None):
        """One call. With MLH_WAIT_ON_USAGE_LIMIT=1 a subscription usage-limit refusal pauses until the
        stated reset and retries the same call (up to 3 times) instead of failing the run."""
        waited, t_all = 0.0, time.time()
        for attempt in range(4):
            try:
                resp = self._complete_once(system, prompt, timeout)
                resp.waited_seconds, resp.seconds = waited, time.time() - t_all
                return resp
            except LLMError as exc:
                if (os.environ.get("MLH_WAIT_ON_USAGE_LIMIT") != "1" or attempt == 3
                        or not USAGE_LIMIT.search(str(exc))):
                    raise
                pause = usage_limit_wait(str(exc)) + 120
                time.sleep(pause)
                waited += pause
        raise LLMError("unreachable")

    def _complete_once(self, system, prompt, timeout=None):
        cmd = [self.exe, "-p", "--output-format", "json", "--tools", "", "--no-session-persistence",
               "--append-system-prompt", system]
        if self.model:
            cmd += ["--model", self.model]
        if self.effort:
            cmd += ["--effort", self.effort]
        t0 = time.time()
        try:
            proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8",
                                  timeout=timeout or self.timeout, cwd=self.workdir)
        except subprocess.TimeoutExpired as exc:
            raise LLMError(f"claude timed out after {exc.timeout}s") from exc
        if proc.returncode != 0 and not proc.stdout.strip():
            raise LLMError(f"claude exited {proc.returncode}: {proc.stderr.strip()[:500]}")
        try:
            out = json.loads(proc.stdout)
        except json.JSONDecodeError:
            return LLMResponse(proc.stdout, time.time() - t0, self.name, self.model)
        if out.get("is_error"):
            raise LLMError(f"claude error: {str(out.get('result'))[:500]}")
        usage = out.get("usage") or {}
        return LLMResponse(out.get("result", ""), time.time() - t0, self.name,
                           self.model or "claude-code-default", out.get("total_cost_usd"),
                           usage.get("input_tokens"), usage.get("output_tokens"),
                           usage.get("cache_creation_input_tokens"), usage.get("cache_read_input_tokens"),
                           (usage.get("output_tokens_details") or {}).get("thinking_tokens"),
                           _model_usage(out.get("modelUsage")))


class AnthropicLLM(LLMBackend):
    name = "anthropic"

    def __init__(self, model: str | None = None, effort: str | None = "medium", timeout: float = 300):
        import anthropic  # noqa: F401  (fail fast if the SDK is missing)
        self.model = model or "claude-opus-5-5"
        self.effort, self.timeout = effort, timeout
        self.client = anthropic.Anthropic(timeout=timeout)

    def complete(self, system, prompt, timeout=None):
        import anthropic
        t0 = time.time()
        kw = dict(model=self.model, max_tokens=32000, system=system,
                  messages=[{"role": "user", "content": prompt}],
                  thinking={"type": "adaptive"})
        if self.effort:
            kw["output_config"] = {"effort": self.effort}
        try:
            try:   # server-side refusal fallback (opt-in); retried without it on older SDKs
                with self.client.beta.messages.stream(betas=["server-side-fallback-2026-07-01"],
                                                      fallbacks="default", **kw) as stream:
                    msg = stream.get_final_message()
            except TypeError:
                with self.client.messages.stream(**kw) as stream:
                    msg = stream.get_final_message()
        except anthropic.RateLimitError as exc:
            raise LLMError(f"rate limited: {exc}") from exc
        except anthropic.APIStatusError as exc:
            raise LLMError(f"API error {exc.status_code}: {exc.message}") from exc
        except anthropic.APIConnectionError as exc:
            raise LLMError(f"connection error: {exc}") from exc
        if msg.stop_reason == "refusal":
            raise LLMError("model declined the request")
        text = "".join(b.text for b in msg.content if b.type == "text")
        u = msg.usage
        return LLMResponse(text, time.time() - t0, self.name, self.model, None,
                           getattr(u, "input_tokens", None), getattr(u, "output_tokens", None),
                           getattr(u, "cache_creation_input_tokens", None), getattr(u, "cache_read_input_tokens", None))


class CodexLLM(LLMBackend):
    name = "codex"

    def __init__(self, exe: str, model: str | None = None, timeout: float = 300,
                 workdir: Path | None = None):
        self.exe, self.model, self.timeout = exe, model, timeout
        self.workdir = Path(workdir or tempfile.mkdtemp(prefix="mlh_codex_"))
        self.workdir.mkdir(parents=True, exist_ok=True)

    def complete(self, system, prompt, timeout=None):
        out_file = self.workdir / f"last_{time.time_ns()}.txt"
        cmd = [self.exe, "exec", "--skip-git-repo-check", "--sandbox", "read-only",
               "--output-last-message", str(out_file)]
        if self.model:
            cmd += ["--model", self.model]
        cmd.append("-")
        t0 = time.time()
        try:
            proc = subprocess.run(cmd, input=f"{system}\n\n{prompt}", capture_output=True, text=True,
                                  encoding="utf-8", timeout=timeout or self.timeout, cwd=self.workdir)
        except subprocess.TimeoutExpired as exc:
            raise LLMError(f"codex timed out after {exc.timeout}s") from exc
        if out_file.exists():
            text = out_file.read_text(encoding="utf-8")
        elif proc.returncode == 0:
            text = proc.stdout
        else:
            raise LLMError(f"codex exited {proc.returncode}: {proc.stderr.strip()[:500]}")
        return LLMResponse(text, time.time() - t0, self.name, self.model)


# ---------------------------------------------------------------------------------------------
# [agents/ml-research-v3] Research Agent Workplace connection
# ---------------------------------------------------------------------------------------------
PLAN_TIER = "sol"        # the run's own connection; orchestrator and critic go to astra subagents (astra_swarm.py)
PLATFORM_PROVIDERS = ("claude", "codex", "openrouter", "openai")
# List price, $ per million tokens: (input, output, cached input). First match on the model name, then on the
# plan tier. Used only when the provider reports no cost itself (the OpenAI API never does), so usage reports
# and the astra spending cap (astra_swarm.py) still see dollars. Same table as inverse-operator-swarm.
LIST_PRICES = (("fable", (8.0, 40.0, 0.2)), ("opus", (4.0, 20.0, 0.2)), ("sonnet", (2.0, 10.0, 0.1)),
               ("haiku", (0.5, 2.5, 0.05)), ("astra", (8.0, 40.0, 0.8)), ("terra", (4.0, 20.0, 0.4)),
               ("sol", (2.0, 10.0, 0.2)), ("luna", (0.5, 2.5, 0.05)))
UNKNOWN_PRICE = (10.0, 50.0, 10.0)        # unknown model: assume expensive so a cap still holds


def list_price(model: str | None, tier: str | None = None) -> tuple[float, float, float]:
    for name in (str(model or "").lower(), str(tier or "").lower()):
        for key, price in LIST_PRICES:
            if name and key in name:
                return price
    return UNKNOWN_PRICE


def list_cost(model: str | None, tier: str | None, input_tokens, output_tokens, cached_tokens=0) -> float:
    """List-price dollars for one call; cached tokens are part of input_tokens (OpenAI convention)."""
    p = list_price(model, tier)
    cached = int(cached_tokens or 0)
    fresh = max(0, int(input_tokens or 0) - cached)
    return (fresh * p[0] + int(output_tokens or 0) * p[1] + cached * p[2]) / 1e6
_PLATFORM_MODEL_VARS = {"claude": "CLAUDE_MODEL", "codex": "CODEX_MODEL", "openrouter": "OPENROUTER_MODEL",
                        "openai": "OPENAI_MODEL"}

try:                      # agents/shared/platform_usage.py, put on sys.path by the agent's run.py
    import platform_usage as _platform_usage
except ImportError:       # outside the agents/ tree (local harness use)
    _platform_usage = None


class PlatformLLM(LLMBackend):
    """The run's single platform connection. Never prints credentials or raw error bodies."""
    name = "platform"
    plan_tier = PLAN_TIER

    def __init__(self, provider: str, model: str | None = None, timeout: float = 600, workdir: Path | None = None):
        if provider not in PLATFORM_PROVIDERS:
            raise LLMError(f"unsupported AGENT_PROVIDER {provider!r}")
        self.provider, self.model, self.timeout = provider, model, timeout
        self.name = f"platform:{provider}"
        self.workdir = Path(workdir or tempfile.mkdtemp(prefix="mlh_platform_"))
        self.workdir.mkdir(parents=True, exist_ok=True)

    def describe(self) -> str:
        return f"{self.name}" + (f" ({self.model})" if self.model else "") + f" [tier {self.plan_tier}]"

    def complete(self, system, prompt, timeout=None):
        import urllib.error
        text = f"{system}\n\n---\n\n{prompt}"
        t0 = time.time()
        try:
            resp = getattr(self, f"_{self.provider}")(text, float(timeout or self.timeout))
        except subprocess.TimeoutExpired as exc:
            raise LLMError(f"{self.provider} timed out after {exc.timeout}s") from None
        except subprocess.CalledProcessError as exc:
            raise LLMError(f"{self.provider} CLI exited with code {exc.returncode}") from None
        except urllib.error.HTTPError as exc:
            raise LLMError(f"{self.provider} HTTP {exc.code}") from None
        except (urllib.error.URLError, OSError) as exc:
            raise LLMError(f"{self.provider} connection error ({type(exc).__name__})") from None
        resp.seconds = time.time() - t0
        resp.plan_tier = self.plan_tier
        if _platform_usage is not None:
            # prompt-cache tokens are billed separately; Claude Code reports most prompt tokens there
            tokens = sum(int(v or 0) for v in (resp.input_tokens, resp.output_tokens, resp.cache_creation_tokens,
                                                resp.cache_read_tokens))
            _platform_usage.add_usage(tokens=tokens, cost_usd=float(resp.cost_usd or 0.0))
        return resp

    def _claude(self, prompt, timeout):
        env = {**os.environ, "CLAUDE_CODE_DISABLE_ATTACHMENTS": "1"}
        args = ["claude", "-p", "--tools", "", "--setting-sources", "", "--strict-mcp-config",
                "--no-session-persistence", "--max-turns", "1", "--output-format", "json"]
        if self.model:
            args += ["--model", self.model]
        out = subprocess.run(args, input=prompt, text=True, encoding="utf-8", stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, check=True, cwd=self.workdir, env=env, timeout=timeout).stdout
        try:
            obj = json.loads(out)
        except json.JSONDecodeError:
            return LLMResponse(out, 0.0, self.name, self.model or "claude-code-default")
        if obj.get("is_error"):
            raise LLMError("claude reported an error result")
        u = obj.get("usage") or {}
        return LLMResponse(obj.get("result", "") or "", 0.0, self.name, self.model or "claude-code-default",
                           obj.get("total_cost_usd"), u.get("input_tokens"), u.get("output_tokens"),
                           u.get("cache_creation_input_tokens"), u.get("cache_read_input_tokens"),
                           (u.get("output_tokens_details") or {}).get("thinking_tokens"),
                           _model_usage(obj.get("modelUsage")))

    def _codex(self, prompt, timeout):
        codex_dir = self.workdir / "codex"
        codex_dir.mkdir(exist_ok=True)
        last = codex_dir / f"last_{time.time_ns()}.md"
        args = ["codex", "-a", "never", "-c", 'web_search="disabled"', "--disable", "shell_tool",
                "--disable", "view_image", "exec", "--ephemeral", "--sandbox", "read-only",
                "--skip-git-repo-check", "--output-last-message", str(last)]
        if self.model:
            args += ["--model", self.model]
        subprocess.run([*args, "-"], input=prompt, text=True, encoding="utf-8", cwd=codex_dir, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=timeout)
        text = last.read_text(encoding="utf-8") if last.exists() else ""
        return LLMResponse(text, 0.0, self.name, self.model or "codex-default")

    def _post(self, url, body, key, timeout):
        import urllib.request
        req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                     headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.load(resp)

    def _openrouter(self, prompt, timeout):
        model = self.model or os.environ.get("OPENROUTER_MODEL") or "openrouter/free"
        obj = self._post(os.environ["OPENROUTER_BASE_URL"].rstrip("/") + "/chat/completions",
                         {"model": model, "messages": [{"role": "user", "content": prompt}]},
                         os.environ["OPENROUTER_API_KEY"], timeout)
        u = obj.get("usage") or {}
        choices = obj.get("choices") or [{}]
        return LLMResponse(((choices[0].get("message") or {}).get("content")) or "", 0.0, self.name,
                           obj.get("model") or model, u.get("cost"), u.get("prompt_tokens"), u.get("completion_tokens"))

    def _openai(self, prompt, timeout):
        base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        model = self.model or os.environ.get("OPENAI_MODEL")
        if not model:
            raise LLMError("the OpenAI API connection has no model: set one on the connection or pass astra_model")
        body = {"model": model, "input": prompt}
        effort = os.environ.get("MLH_OPENAI_EFFORT")
        if effort:
            body["reasoning"] = {"effort": effort}
        obj = self._post(base + "/responses", body, os.environ["OPENAI_API_KEY"], timeout)
        u = obj.get("usage") or {}
        parts = [c.get("text", "") for item in obj.get("output") or [] if item.get("type") == "message"
                 for c in item.get("content") or [] if c.get("type") == "output_text"]
        cached = (u.get("input_tokens_details") or {}).get("cached_tokens") or 0
        thinking = (u.get("output_tokens_details") or {}).get("reasoning_tokens")
        used = obj.get("model") or model
        # the Responses API reports tokens but no price: estimate at list price so usage limits in dollars work
        cost = list_cost(used, self.plan_tier, u.get("input_tokens"), u.get("output_tokens"), cached)
        return LLMResponse("".join(parts) or obj.get("output_text", ""), 0.0, self.name, used, cost,
                           u.get("input_tokens"), u.get("output_tokens"), None, None, thinking)


def make_platform_llm(model: str | None = None, timeout: float = 600, workdir: Path | None = None) -> LLMBackend:
    provider = os.environ.get("AGENT_PROVIDER")
    if not provider:
        return NullLLM()
    model = model or os.environ.get("AGENT_MODEL") or os.environ.get(_PLATFORM_MODEL_VARS.get(provider, "")) or None
    return PlatformLLM(provider, model, timeout, workdir)


def _anthropic_ready() -> bool:
    import importlib.util
    return importlib.util.find_spec("anthropic") is not None and bool(
        os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")
        or os.environ.get("ANTHROPIC_PROFILE"))


def make_llm(cfg: dict | None, workdir: Path | None = None) -> LLMBackend:
    cfg = cfg or {}
    backend = (cfg.get("backend") or "auto").lower()
    model, timeout, effort = cfg.get("model"), float(cfg.get("timeout", 300)), cfg.get("effort")
    if backend == "auto":
        if os.environ.get("AGENT_PROVIDER"):
            backend = "platform"
        elif _anthropic_ready():
            backend = "anthropic"
        elif find_claude_cli():
            backend = "claude_code"
        elif find_codex_cli():
            backend = "codex"
        else:
            backend = "none"
    if backend == "none":
        return NullLLM()
    if backend == "platform":
        return make_platform_llm(model, timeout, workdir)
    if backend == "anthropic":
        return AnthropicLLM(model, effort, timeout)
    if backend == "claude_code":
        exe = find_claude_cli()
        if not exe:
            raise LLMError("Claude Code CLI not found (set MLH_CLAUDE_CLI)")
        return ClaudeCodeLLM(exe, model, effort, timeout, workdir)
    if backend == "codex":
        exe = find_codex_cli()
        if not exe:
            raise LLMError("Codex CLI not found (set MLH_CODEX_CLI)")
        return CodexLLM(exe, model, timeout, workdir)
    raise LLMError(f"unknown llm backend {backend!r}")


def extract_json(text: str):
    """Parse the first JSON object/array in a model response (fenced or bare)."""
    if text is None:
        return None
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    for m in re.finditer(r"```(?:json)?\s*(.*?)```", text, re.S):
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            continue
    for open_c, close_c in (("{", "}"), ("[", "]")):
        i, j = text.find(open_c), text.rfind(close_c)
        if 0 <= i < j:
            try:
                return json.loads(text[i:j + 1])
            except json.JSONDecodeError:
                continue
    return None
