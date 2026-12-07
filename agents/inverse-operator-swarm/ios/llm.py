"""Model calls with a hard spending cap.

Every call reserves its worst-case cost first, and is refused if that could pass the cap. Afterwards the real
cost replaces the reservation: the provider's own figure when it gives one, else tokens times list price.
On a subscription the figure is a list-price equivalent, not a bill.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

try:
    import platform_usage
except ImportError:
    platform_usage = None

# list price, $ per million tokens: (input, output, cached input); first match on the model name or plan tier
PRICES = [("fable", (8, 40, 0.2)), ("opus", (4, 20, 0.2)), ("sonnet", (2, 10, 0.1)), ("haiku", (0.5, 2.5, 0.05)),
          ("astra", (8, 40, 0.8)), ("sol", (2, 10, 0.2))]
UNKNOWN = (10, 50, 10)                                # unknown model: assume expensive, so the cap still holds
MAX_OUTPUT = 32_000                                   # tokens reserved for a reply (thinking included)
LIMIT_RE = re.compile(r"(hit your .{0,40}limit|usage limit|rate limit|quota)", re.I)


class LLMError(RuntimeError):
    pass


class BudgetExceeded(LLMError):
    pass


def price(model) -> tuple:
    name = str(model or os.environ.get("AGENT_PLAN_TIER") or "").lower()
    return next((p for key, p in PRICES if key in name), UNKNOWN)


def estimate(model, fresh, out, cached=0) -> float:
    p = price(model)
    return (fresh * p[0] + out * p[1] + cached * p[2]) / 1e6


class Ledger:
    def __init__(self, max_usd, spent=0.0):
        self.max_usd, self.spent, self.reserved = float(max_usd), float(spent), 0.0
        self.calls, self.by_role, self._lock = 0, {}, threading.Lock()

    def reserve(self, usd, keep=0.0):
        with self._lock:
            if self.spent + self.reserved + usd > self.max_usd - keep:
                raise BudgetExceeded(f"a call that could cost ${usd:.2f} would pass the ${self.max_usd:.0f} cap "
                                     f"(spent ${self.spent:.2f}, in flight ${self.reserved:.2f})")
            self.reserved += usd

    def settle(self, reserved, usd, role):
        with self._lock:
            self.reserved -= reserved
            self.spent += usd
            r = self.by_role.setdefault(role, {"calls": 0, "usd": 0.0})
            r["calls"] += 1
            r["usd"] = round(r["usd"] + usd, 4)
            self.calls += 1


def raw_call(prompt, model, timeout, workdir) -> dict:
    """One text-only call on this container's connection: {text, usd, tokens}. No tools, no shell."""
    provider = os.environ.get("AGENT_PROVIDER")
    model = model or os.environ.get("AGENT_MODEL") or os.environ.get(f"{(provider or '').upper()}_MODEL") or None
    Path(workdir).mkdir(parents=True, exist_ok=True)
    try:
        if provider == "claude":
            args = ["claude", "-p", "--tools", "", "--setting-sources", "", "--strict-mcp-config",
                    "--no-session-persistence", "--max-turns", "1", "--output-format", "json"]
            obj = json.loads(_cli(args + (["--model", model] if model else []), prompt, timeout, workdir,
                                  {"CLAUDE_CODE_DISABLE_ATTACHMENTS": "1"}))
            if obj.get("is_error"):
                raise LLMError("usage limit" if LIMIT_RE.search(str(obj.get("result"))) else "claude returned an error")
            u, text = obj.get("usage") or {}, obj.get("result") or ""
            counts = (u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0), u.get("output_tokens", 0), u.get("cache_read_input_tokens", 0))
            usd = obj.get("total_cost_usd")
        elif provider == "codex":
            args = ["codex", "-a", "never", "-c", 'web_search="disabled"', "--disable", "shell_tool", "--disable", "view_image",
                    "exec", "--ephemeral", "--sandbox", "read-only", "--skip-git-repo-check", "--json"]
            text, u = "", {}
            for line in _cli(args + (["--model", model] if model else []) + ["-"], prompt, timeout, workdir).splitlines():
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if event.get("type") == "item.completed" and (event.get("item") or {}).get("type") == "agent_message":
                    text = event["item"].get("text") or ""
                elif event.get("type") == "turn.completed":
                    u = event.get("usage") or {}
            cached = u.get("cached_input_tokens", 0)
            counts, usd = (u.get("input_tokens", 0) - cached, u.get("output_tokens", 0), cached), None
        elif provider in ("openrouter", "openai"):
            router = provider == "openrouter"
            base = os.environ["OPENROUTER_BASE_URL"] if router else os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
            body = {"model": model, "messages": [{"role": "user", "content": prompt}]}
            req = urllib.request.Request(base.rstrip("/") + "/chat/completions", json.dumps(body).encode(), {
                "Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY" if router else "OPENAI_API_KEY"], "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                obj = json.load(resp)
            u, text = obj.get("usage") or {}, ((obj.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            counts, usd = (u.get("prompt_tokens", 0), u.get("completion_tokens", 0), 0), u.get("cost")
        else:
            raise LLMError("this run has no model connection")
    except urllib.error.HTTPError as exc:
        raise LLMError("usage limit" if exc.code == 429 else f"{provider} HTTP {exc.code}") from None
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise LLMError(f"{provider} failed ({type(exc).__name__})") from None
    if not text.strip():
        raise LLMError(f"{provider} returned an empty reply")
    if not sum(counts):                               # no usage reported: estimate from length, rounding up
        counts = (len(prompt) // 3, len(text) // 3 + 4000, 0)
    usd = float(usd) if usd is not None else estimate(model, *counts)
    if platform_usage:
        platform_usage.add_usage(tokens=int(sum(counts)), cost_usd=usd)
    return {"text": text, "usd": usd, "tokens": int(sum(counts))}


def _cli(args, prompt, timeout, workdir, env=None) -> str:
    try:
        p = subprocess.run(args, input=prompt, capture_output=True, text=True, encoding="utf-8", cwd=workdir,
                           timeout=timeout, env={**os.environ, **(env or {})})
    except subprocess.TimeoutExpired:
        raise LLMError(f"{args[0]} timed out") from None
    if p.returncode:                                  # never echo CLI output: it may contain request data
        raise LLMError("usage limit" if LIMIT_RE.search(p.stderr[-800:] + p.stdout[-800:]) else f"{args[0]} exited with code {p.returncode}")
    return p.stdout


class LLM:
    """call(role, prompt) -> text. Lead roles can run on another approved account, as a short subagent."""

    LEADS = ("orchestrator", "critic")

    def __init__(self, ledger, models=None, parallel=2, lead=None, swarm=None, mock=None):
        self.ledger, self.models, self.mock = ledger, models or {}, mock
        self.lead, self.swarm, self._n = lead, swarm, 0
        self._slots, self._lock = threading.BoundedSemaphore(parallel), threading.Lock()
        self.dir = Path(tempfile.mkdtemp(prefix="ios_llm_"))

    def call(self, role, prompt, timeout=1200) -> str:
        if self.mock:
            return self.mock(role, prompt)
        model = self.models.get(role)
        on_lead = bool(self.lead and role in self.LEADS)
        worst = estimate(model or ("astra" if on_lead else None), len(prompt) // 3 + 500, MAX_OUTPUT)
        self.ledger.reserve(worst, keep=0.0 if role == "critic" else min(2.0, self.ledger.max_usd / 2))   # room for the final audit
        usd = 0.0
        try:
            with self._slots:
                r = self._lead_call(prompt, model, timeout) if on_lead else raw_call(prompt, model, timeout, self.dir)
            usd = r["usd"]
            return r["text"]
        except LLMError:
            usd = estimate(model, len(prompt) // 3, 0)  # a failed call may still have been charged
            raise
        finally:
            self.ledger.settle(worst, usd, role)

    def _lead_call(self, prompt, model, timeout):
        with self._lock:
            self._n += 1
            name = f"lead-{self._n:03d}"
        folder = self.dir / name
        folder.mkdir()
        (folder / "request.json").write_text(json.dumps({"prompt": prompt, "model": model, "timeout": timeout}), encoding="utf-8")
        final = {}
        try:
            self.swarm.spawn(name, command=["python", "call.py"], files=folder, connection=self.lead,
                             timeout_seconds=int(timeout) + 300, **({"tier": "astra"} if self.lead == "auto" else {}))
            for final in self.swarm.wait([name], timeout=timeout + 1800):
                pass
            reply = json.loads((self.swarm.output_dir(name) / "response.json").read_text(encoding="utf-8"))
        except (OSError, ValueError, TimeoutError):
            raise LLMError(f"lead account call {final.get('status', 'timed out')}: {str(final.get('error'))[:200]}") from None
        if reply.get("error"):
            raise LLMError(reply["error"])
        return reply


def blocks(text, lang) -> list[str]:
    return re.findall(rf"```{lang}\s*\n(.*?)\n```", text, re.S)


def read_json(text):
    """The first JSON object in a reply, or None."""
    for part in blocks(text, "json") + [text[text.find("{"):text.rfind("}") + 1]]:
        try:
            obj = json.loads(part)
            if isinstance(obj, dict):
                return obj
        except ValueError:
            pass
    return None
