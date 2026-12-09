"""Model calls for role subagents.

``PlatformLLM`` calls the run's connection exactly as agents/instructions.md section 5 prescribes (the
same invocations as agents/ml-research-v3/mlharness/llm.py) and reports usage through
agents/shared/platform_usage.py. ``MockLLM`` returns deterministic role-shaped JSON with no model call; it
exists so the whole swarm (spawn, files, parsing, Lean checking) can be smoke-tested at no cost.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path

try:
    import platform_usage as _usage          # agents/shared, put on sys.path by the entrypoint
except ImportError:                          # pragma: no cover
    _usage = None

PROVIDERS = ("claude", "codex", "openrouter", "openai")
MODEL_VARS = {"claude": "CLAUDE_MODEL", "codex": "CODEX_MODEL", "openrouter": "OPENROUTER_MODEL",
              "openai": "OPENAI_MODEL"}


class LLMError(RuntimeError):
    """``kind`` is usage_limit, rate_limit or model_unavailable when the call should move to the next model route
    (lps/routing.py); the message then starts with that kind, so the parent can classify it from response.json."""

    def __init__(self, message: str, kind: str | None = None):
        super().__init__(f"{kind}: {message}" if kind and not message.startswith(kind) else message)
        self.kind = kind


def _classify(*texts) -> str | None:
    from .routing import classify
    for t in texts:
        if isinstance(t, bytes):
            t = t.decode("utf-8", "replace")
        kind = classify(t or "")
        if kind:
            return kind
    return None


@dataclass
class LLMResponse:
    text: str
    model: str | None = None
    provider: str | None = None
    seconds: float = 0.0
    cost_usd: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    cache_creation_tokens: int | None = None
    cache_read_tokens: int | None = None

    def tokens(self) -> int:
        return sum(int(v or 0) for v in (self.input_tokens, self.output_tokens, self.cache_creation_tokens,
                                         self.cache_read_tokens))

    def to_dict(self) -> dict:
        return asdict(self)


class PlatformLLM:
    def __init__(self, provider: str, model: str | None = None, workdir: Path | None = None):
        if provider not in PROVIDERS:
            raise LLMError(f"unsupported AGENT_PROVIDER {provider!r}")
        self.provider, self.model = provider, model
        self.workdir = Path(workdir or tempfile.mkdtemp(prefix="lps_llm_"))
        self.workdir.mkdir(parents=True, exist_ok=True)

    def complete(self, system: str, prompt: str, timeout: float = 900) -> LLMResponse:
        import urllib.error
        text = f"{system}\n\n---\n\n{prompt}"
        t0 = time.time()
        try:
            resp = getattr(self, f"_{self.provider}")(text, float(timeout))
        except subprocess.TimeoutExpired as exc:
            raise LLMError(f"{self.provider} timed out after {exc.timeout}s") from None
        except subprocess.CalledProcessError as exc:
            # The CLI's own words are only classified, never logged: they may echo the prompt.
            kind = _classify(exc.stderr, exc.stdout)
            raise LLMError(f"{self.provider} CLI exited with code {exc.returncode}"
                           + (f" ({kind.replace('_', ' ')} reported)" if kind else ""), kind) from None
        except urllib.error.HTTPError as exc:
            try:
                body = exc.read(4096).decode("utf-8", "replace")
            except Exception:                     # noqa: BLE001 - the body is only a hint
                body = ""
            kind = _classify(body) or {402: "usage_limit", 429: "rate_limit"}.get(exc.code) or                 ("model_unavailable" if exc.code in (400, 404) and "model" in body.lower() else None)
            raise LLMError(f"{self.provider} HTTP {exc.code}", kind) from None
        except (urllib.error.URLError, OSError) as exc:
            raise LLMError(f"{self.provider} connection error ({type(exc).__name__})") from None
        resp.seconds, resp.provider = time.time() - t0, self.provider
        if _usage is not None:
            _usage.add_usage(tokens=resp.tokens(), cost_usd=float(resp.cost_usd or 0.0))
        return resp

    def _claude(self, prompt, timeout):
        env = {**os.environ, "CLAUDE_CODE_DISABLE_ATTACHMENTS": "1"}
        args = ["claude", "-p", "--tools", "", "--setting-sources", "", "--strict-mcp-config",
                "--no-session-persistence", "--max-turns", "1", "--output-format", "json"]
        if self.model:
            args += ["--model", self.model]
        proc = subprocess.run(args, input=prompt, text=True, encoding="utf-8", errors="replace",
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=self.workdir, env=env, timeout=timeout)
        out = proc.stdout or ""
        try:
            obj = json.loads(out)
        except json.JSONDecodeError:
            obj = None
        if proc.returncode != 0 and not (isinstance(obj, dict) and obj.get("is_error")):
            raise subprocess.CalledProcessError(proc.returncode, args, out, proc.stderr)
        if not isinstance(obj, dict):
            return LLMResponse(out, self.model or "claude-code-default")
        if obj.get("is_error"):
            kind = _classify(obj.get("result"), obj.get("subtype"), proc.stderr)
            raise LLMError("claude reported an error result" + (f" ({kind.replace('_', ' ')})" if kind else ""), kind)
        u = obj.get("usage") or {}
        return LLMResponse(obj.get("result", "") or "", self.model or "claude-code-default", None, 0.0,
                           obj.get("total_cost_usd"), u.get("input_tokens"), u.get("output_tokens"),
                           u.get("cache_creation_input_tokens"), u.get("cache_read_input_tokens"))

    def _codex(self, prompt, timeout):
        cdir = self.workdir / "codex"
        cdir.mkdir(exist_ok=True)
        last = cdir / f"last_{time.time_ns()}.md"
        args = ["codex", "-a", "never", "-c", 'web_search="disabled"', "--disable", "shell_tool",
                "--disable", "view_image", "exec", "--ephemeral", "--sandbox", "read-only",
                "--skip-git-repo-check", "--output-last-message", str(last)]
        if self.model:
            args += ["--model", self.model]
        proc = subprocess.run([*args, "-"], input=prompt, text=True, encoding="utf-8", errors="replace", cwd=cdir,
                              check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
        text = last.read_text(encoding="utf-8") if last.exists() else ""
        if not text.strip():
            kind = _classify(proc.stderr, proc.stdout)      # codex can exit 0 after a limit or model error
            if kind:
                raise LLMError(f"codex returned no reply ({kind.replace('_', ' ')} reported)", kind)
        return LLMResponse(text, self.model or "codex-default")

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
        return LLMResponse(((choices[0].get("message") or {}).get("content")) or "", obj.get("model") or model,
                           None, 0.0, u.get("cost"), u.get("prompt_tokens"), u.get("completion_tokens"))

    def _openai(self, prompt, timeout):
        base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        model = self.model or os.environ["OPENAI_MODEL"]
        obj = self._post(base + "/responses", {"model": model, "input": prompt}, os.environ["OPENAI_API_KEY"], timeout)
        u = obj.get("usage") or {}
        parts = [c.get("text", "") for item in obj.get("output") or [] if item.get("type") == "message"
                 for c in item.get("content") or [] if c.get("type") == "output_text"]
        return LLMResponse("".join(parts) or obj.get("output_text", ""), model, None, 0.0, None,
                           u.get("input_tokens"), u.get("output_tokens"))


def make_platform_llm(workdir: Path | None = None, model: str | None = None) -> PlatformLLM:
    """``model`` (from the parent's request.json) takes precedence over AGENT_MODEL and the provider's variable."""
    provider = os.environ.get("AGENT_PROVIDER")
    if not provider:
        raise LLMError("this job has no model connection (AGENT_PROVIDER is unset)")
    model = (model or "").strip() or os.environ.get("AGENT_MODEL") or os.environ.get(MODEL_VARS.get(provider, "")) or None
    return PlatformLLM(provider, model, workdir)


# ---------------------------------------------------------------------------------------------------------
class MockLLM:
    """Deterministic, no-cost stand-in. ``mock`` comes from the run's inputs (``mock`` object):
    statements: [{binders, conclusion}] for formalizers; plan: {lemmas, main_proof} for the planner;
    proofs: {node_name or "*": [proof, ...]} for provers; errors: {model id: error text} makes a call with that
    model fail (for routing tests)."""

    def __init__(self, role: str, brief: dict, mock: dict | None, model: str | None = None):
        self.role, self.brief, self.mock, self.model = role, brief or {}, mock or {}, model

    def complete(self, system: str, prompt: str, timeout: float = 0) -> LLMResponse:
        role, m, b = self.role, self.mock, self.brief
        errors = m.get("errors") or {}           # {model id: error text}, to test fallbacks at no cost
        if self.model and self.model in errors:
            raise LLMError(str(errors[self.model]), _classify(str(errors[self.model])))
        if role == "formalizer":
            out = {"candidates": m.get("statements") or []}
        elif role == "judge":
            out = {"choice": 0, "faithful": True, "back_translation": "(mock judge)", "concerns": []}
        elif role == "planner":
            plan = m.get("plan") or {}
            out = {"informal_proof": plan.get("informal_proof", "(mock plan)"), "lemmas": plan.get("lemmas", []),
                   "main_proof": plan.get("main_proof")}
        elif role in ("prover", "prover_strong"):
            table = (m.get("strong_proofs") if role == "prover_strong" and m.get("strong_proofs") else
                     m.get("proofs")) or {}
            node = b.get("node", "")
            proofs = list(table.get(node) or table.get("*") or ["by simp"])
            k = int(b.get("attempt", 0))
            out = {"proofs": proofs[k:] + proofs[:k], "disproof": (m.get("disproofs") or {}).get(node),
                   "notes": "mock prover"}
        elif role == "critic":
            out = {"faithful": True, "vacuous": False, "objections": [], "summary": "(mock critic)"}
        elif role == "explorer":                # mock "conjectures": one list per round; only the first explorer replies
            rounds = m.get("conjectures") or []
            k = int(b.get("round", 0))
            out = {"conjectures": rounds[k] if k < len(rounds) and not b.get("index") else []}
        elif role == "experimenter":            # mock "programs": {conjecture title or "*": source}
            table = m.get("programs") or {}
            out = {"program": table.get(b.get("title")) or table.get("*") or "", "notes": "mock experimenter"}
        elif role == "selector":
            out = {"ranking": [{"id": i, "novelty": "no_match_found", "interest": 3, "formalizable": True,
                                "reason": "(mock selector)"} for i in b.get("ids") or []]}
        elif role == "director":                # mock "directions": one list per round
            rounds = m.get("directions") or []
            k = int(b.get("round", 0))
            out = {"directions": rounds[k] if k < len(rounds) else [], "journal": f"(mock director) round {k + 1}"}
        elif role == "librarian":               # mock "known": {conjecture title: known|near_duplicate}
            known = m.get("known") or {}
            out = {"checks": [{"id": i, "status": known.get(t, "no_match_found"), "references": [], "note": "(mock)"}
                              for i, t in zip(b.get("ids") or [], b.get("titles") or [])]}
        elif role == "analyst":                 # mock "analysis_fails": [conjecture title, ...] (first attempt only)
            bad = b.get("title") in (m.get("analysis_fails") or []) and not int(b.get("attempt", 0))
            out = {"ok": not bad, "issues": [{"severity": "major", "line": "step 2", "text": "(mock) gap"}] if bad else [],
                   "summary": "(mock analyst)"}
        elif role in ("refuter", "implementer"):  # mock "refuter_programs" / "implementer_programs": {title or "*": src}
            table = m.get(f"{role}_programs") or {}
            out = {"program": table.get(b.get("title")) or table.get("*") or "", "notes": f"mock {role}"}
        elif role == "decomposer":              # mock "decompose": {node: {lemmas, proof}}
            out = (m.get("decompose") or {}).get(b.get("node", "")) or {"lemmas": [], "proof": None}
        elif role == "mathematician":
            out = {"status": "proof", "proved_statement": "", "proof": "(mock proof)"}
        elif role == "referee":
            out = {"accept": True, "objections": [], "summary": "(mock referee)"}
        else:
            raise LLMError(f"mock has no policy for role {role!r}")
        return LLMResponse(json.dumps(out), self.model or "mock", "mock", 0.0, 0.0, 0, 0)


# ---------------------------------------------------------------------------------------------------------
def extract_json(text: str):
    """First JSON object in a reply (fenced or bare). Returns None when there is none."""
    if not text:
        return None
    for m in re.finditer(r"```(?:json)?\s*\n(.*?)```", text, re.S):
        try:
            return json.loads(m.group(1))
        except ValueError:
            pass
    start = text.find("{")
    while start != -1:
        depth, in_str, esc = 0, False, False
        for i in range(start, len(text)):
            c = text[i]
            if in_str:
                if esc:
                    esc = False
                elif c == "\\":
                    esc = True
                elif c == '"':
                    in_str = False
            elif c == '"':
                in_str = True
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(text[start:i + 1])
                    except ValueError:
                        break
        start = text.find("{", start + 1)
    return None
