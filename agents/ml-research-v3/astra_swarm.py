"""Orchestrator and critic model calls at plan tier astra, on astra subagents (agents/instructions.md, 6 and 8).

A platform run has one connection, and this agent's is on tier sol. The researchers and specialists use it
directly. The lead roles (orchestrator, critic and their ``_escalated`` variants) need tier astra, so each of
their calls runs as a short subagent on an astra plan:

1. stage a folder under /tmp holding request.json (system text, prompt, timeout);
2. ``platform_swarm.spawn(..., agent="ml-research-v3", command=["python", "astra_call.py"],
   connection="auto", tier="astra")`` (or the account named in the ``astra_connection`` input, still with
   ``tier="astra"`` so the platform rejects it unless that account's plan is astra);
3. wait for it and read /output/response.json: the reply text, model, token usage and the plan tier the
   child actually ran at.

The child reports its own usage to its plan, so the parent does not add those tokens to its sol plan.

Fallback: when this run cannot start subagents, or no astra account was approved at launch (a rejected
spawn), every lead call runs on the run's sol connection instead. A failed astra call (child error, bad
response, timeout) is retried once on the sol connection, so the program never loses a decision. After
``max_failures`` failures in a row, astra routing switches off for the rest of the run. Every call and every
fallback is recorded in ``dispatches`` and reported in result.json under ``tier_routing``.
"""
from __future__ import annotations

import json
import math
import re
import shutil
import threading
import time
from pathlib import Path

from mlharness.llm import LLMBackend, LLMError, LLMResponse, list_cost

ASTRA = "astra"
LEAD_ROLES = ("orchestrator", "orchestrator_escalated", "critic", "critic_escalated")
CHILD_AGENT = "ml-research-v3"         # the child runs from this folder in both the CPU and GPU variants
CHILD_SCRIPT = "astra_call.py"
STARTUP_SECONDS = 180                  # container start and CLI start-up on top of the call timeout
QUEUE_SECONDS = 900                    # longest wait for the subagent to be scheduled
CHILD_MEMORY_MB = 1024
# Worst-case reservation for one lead call before it is sent, so concurrent calls cannot pass the cap together.
RESERVE_INPUT_TOKENS = 120_000
RESERVE_OUTPUT_TOKENS = 32_000
RESPONSE_FIELDS = ("cost_usd", "input_tokens", "output_tokens", "cache_creation_tokens", "cache_read_tokens",
                   "thinking_tokens", "model_usage")


class AstraDispatcher:
    """Sends one model call to an astra subagent and waits for it. Thread safe."""

    def __init__(self, swarm, stage_root: Path, fallback: LLMBackend, *, connection: str = "auto",
                 timeout: float = 900, max_failures: int = 3, log=print, model: str | None = None,
                 max_usd: float | None = None, effort: str | None = None):
        self.swarm = swarm
        self.stage_root = Path(stage_root)
        self.fallback = fallback
        self.connection = connection or "auto"
        self.timeout = float(timeout)
        self.max_failures = max_failures
        self.log = log
        self._lock = threading.Lock()
        self._count = 0
        self.failures = 0
        self.disabled = False
        self.disabled_reason: str | None = None
        self.last_error: str | None = None
        self.dispatches: list[dict] = []
        # model: the astra model to request (needed for an OpenAI API key whose connection names none).
        # max_usd: hard cap on astra spend at list price. Each call first reserves a worst-case cost; when
        # that could pass the cap, lead calls move to the sol connection for the rest of the run.
        self.model = model or None
        self.effort = effort or None
        self.max_usd = float(max_usd) if max_usd else None
        self.spent_usd = 0.0
        self.reserved_usd = 0.0

    def _worst_case(self, prompt_chars: int) -> float:
        tokens_in = max(RESERVE_INPUT_TOKENS // 4, prompt_chars // 3)
        return list_cost(self.model, ASTRA, tokens_in, RESERVE_OUTPUT_TOKENS)

    def _reserve(self, usd: float) -> bool:
        with self._lock:
            if self.max_usd is not None and self.spent_usd + self.reserved_usd + usd > self.max_usd:
                return False
            self.reserved_usd += usd
            return True

    def _settle(self, reserved: float, cost: float | None):
        with self._lock:
            self.reserved_usd = max(0.0, self.reserved_usd - reserved)
            # a subscription (CLI) reports no price; only API keys are counted against the cap
            self.spent_usd += float(cost or 0.0)

    # -- one call -------------------------------------------------------------------------------------
    def complete(self, role_tier: str, system: str, prompt: str, timeout: float | None = None) -> LLMResponse:
        timeout = float(timeout or self.timeout)
        with self._lock:
            self._count += 1
            n = self._count
        record = {"call": n, "role": role_tier, "requested_tier": ASTRA, "status": None}
        self.dispatches.append(record)
        if self.disabled:
            return self._on_sol(record, system, prompt, timeout, f"astra routing off: {self.disabled_reason}")
        reserve = self._worst_case(len(system) + len(prompt))
        if not self._reserve(reserve):
            self._disable(f"astra spending cap ${self.max_usd:.2f} reached (spent ${self.spent_usd:.2f} at list price)")
            return self._on_sol(record, system, prompt, timeout, self.disabled_reason)
        try:
            response = self._dispatch(record, n, role_tier, system, prompt, timeout)
        except BaseException:
            self._settle(reserve, 0.0)
            raise
        astra_cost = response.cost_usd if record.get("route") == "astra_subagent" else 0.0
        self._settle(reserve, astra_cost)
        record["cost_usd"] = astra_cost
        return response

    def _dispatch(self, record: dict, n: int, role_tier: str, system: str, prompt: str, timeout: float) -> LLMResponse:
        child = re.sub(r"[^a-z0-9_-]", "-", f"astra-{n:03d}-{role_tier}".lower())[:64]
        record["child_id"] = child
        folder = self.stage_root / child
        t0 = time.time()
        try:
            folder.mkdir(parents=True)
            (folder / "request.json").write_text(json.dumps({"system": system, "prompt": prompt, "timeout": timeout,
                                                             "role": role_tier, "effort": self.effort}),
                                                 encoding="utf-8")
            # With a named account the tier is a floor the platform checks, so a sol account is rejected
            # (and the call falls back) instead of silently running a lead role on sol.
            self.swarm.spawn(child, agent=CHILD_AGENT, command=["python", CHILD_SCRIPT], files=str(folder),
                             inputs={"role": role_tier, "call": n}, memory_mb=CHILD_MEMORY_MB,
                             timeout_seconds=int(math.ceil(timeout)) + STARTUP_SECONDS,
                             connection=self.connection, tier=ASTRA, model=self.model)
            final = {"id": child, "status": "unknown"}
            try:
                for item in self.swarm.wait([child], timeout=timeout + STARTUP_SECONDS + QUEUE_SECONDS):
                    final = dict(item)
            except TimeoutError:
                self.swarm.cancel(child)
                final = {"id": child, "status": "timeout", "error": "astra subagent did not finish in time"}
        except Exception as exc:                    # staging or the swarm files themselves failed
            final = {"id": child, "status": "unavailable", "error": f"{type(exc).__name__}: {exc}"}
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        status = final.get("status")
        record.update(status=status, seconds=round(time.time() - t0, 1), server=final.get("server"))
        if status == "rejected":                    # a launch-time setting: do not keep asking
            self._disable(f"astra subagent rejected: {final.get('error')}")
            return self._on_sol(record, system, prompt, timeout, self.disabled_reason)
        response, error = None, None
        if status == "succeeded":
            response, error = self._read_response(child)
        else:
            error = f"astra subagent {status}: {final.get('error') or 'no detail'}"
        if response is None:
            self._fail(error)
            return self._on_sol(record, system, prompt, timeout, error)
        self.failures = 0
        record.update(plan_tier=response.plan_tier, model=response.model, route="astra_subagent")
        return response

    # -- internals -------------------------------------------------------------------------------------
    def _read_response(self, child: str) -> tuple[LLMResponse | None, str | None]:
        try:
            data = json.loads((Path(self.swarm.output_dir(child)) / "response.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            return None, f"astra subagent wrote no readable response.json ({type(exc).__name__})"
        if data.get("error"):
            return None, f"astra call failed: {str(data['error'])[:200]}"
        if not isinstance(data.get("text"), str):
            return None, "astra response.json has no text"
        resp = LLMResponse(data["text"], float(data.get("seconds") or 0.0), f"platform-astra:{data.get('provider')}",
                           data.get("model"), **{k: data.get(k) for k in RESPONSE_FIELDS})
        resp.plan_tier = data.get("plan_tier") or ASTRA
        resp.subagent = child
        return resp, None

    def _on_sol(self, record: dict, system: str, prompt: str, timeout: float, reason: str | None) -> LLMResponse:
        record.update(route="sol_fallback", plan_tier=getattr(self.fallback, "plan_tier", "sol"),
                      fallback_reason=(reason or "")[:300])
        response = self.fallback.complete(system, prompt, timeout)
        response.plan_tier = record["plan_tier"]
        response.astra_fallback = record["fallback_reason"]
        record["model"] = response.model
        return response

    def _fail(self, error: str | None):
        self.failures += 1
        self.last_error = (error or "unknown error")[:300]
        self.log(f"astra routing: {self.last_error}; this call runs on the sol connection")
        if self.failures >= self.max_failures:
            self._disable(f"{self.failures} astra calls failed in a row (last: {self.last_error})")

    def _disable(self, reason: str):
        if not self.disabled:
            self.disabled, self.disabled_reason = True, reason[:300]
            self.log(f"astra routing switched off: {self.disabled_reason}; orchestrator and critic continue on sol")

    def summary(self) -> dict:
        by_route = {}
        for d in self.dispatches:
            by_route[d.get("route") or "pending"] = by_route.get(d.get("route") or "pending", 0) + 1
        return {"connection": self.connection, "model": self.model, "calls": len(self.dispatches), "by_route": by_route,
                "spent_usd_list_price": round(self.spent_usd, 4), "max_usd": self.max_usd,
                "disabled": self.disabled, "disabled_reason": self.disabled_reason, "last_error": self.last_error,
                "dispatches": self.dispatches}


class AstraRoleLLM(LLMBackend):
    """A lead role's backend for RoleRouter: every call goes through the shared dispatcher."""
    plan_tier = ASTRA

    def __init__(self, role_tier: str, dispatcher: AstraDispatcher):
        self.role_tier = role_tier
        self.dispatcher = dispatcher
        self.name = f"platform-astra:{role_tier}"
        self.model = dispatcher.model or getattr(dispatcher.fallback, "model", None)

    def complete(self, system, prompt, timeout=None):
        try:
            return self.dispatcher.complete(self.role_tier, system, prompt, timeout)
        except LLMError:
            raise
        except Exception as exc:                    # the sol fallback failed too: a service error for the router
            raise LLMError(f"{type(exc).__name__}: {exc}") from None

    def describe(self) -> str:
        return f"{self.name} [tier astra via subagents]"


def make_astra_backends(swarm, stage_root: Path, fallback: LLMBackend, roles_off: set[str], *,
                        connection: str = "auto", timeout: float = 900, log=print, model: str | None = None,
                        max_usd: float | None = None, effort: str | None = None):
    """(role backends for RoleRouter, dispatcher, note). Roles switched off in the spec stay off."""
    if not swarm.available():
        return {}, None, ("astra tier unavailable: this run cannot start subagents; orchestrator and critic run "
                          "on the sol connection")
    dispatcher = AstraDispatcher(swarm, stage_root, fallback, connection=connection, timeout=timeout, log=log,
                                 model=model, max_usd=max_usd, effort=effort)
    backends = {t: AstraRoleLLM(t, dispatcher) for t in LEAD_ROLES if t not in roles_off}
    who = "any approved astra plan (connection auto)" if connection == "auto" else f"account {connection!r}"
    if model:
        who += f", model {model}"
    if max_usd:
        who += f", capped at ${float(max_usd):.2f} list price"
    return backends, dispatcher, (f"{', '.join(sorted(backends)) or 'no lead role'} run at tier astra on subagents "
                                  f"using {who}; if no astra account was approved at launch they fall back to sol")
