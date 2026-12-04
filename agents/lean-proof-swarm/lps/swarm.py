"""Rolling dispatch of role calls to subagents (agents/shared/platform_swarm.py).

Subagents cannot spawn subagents, so all decomposition lives in the parent's scheduler; each child does one
model call (role_call.py) and returns JSON. Lead roles (planner, judge, critic) run at the lead tier
(astra by default) on connection "auto" or a named astra account; worker roles (formalizer, prover) run at
tier sol. A rejected astra spawn (no astra account approved at launch) switches astra routing off for the
rest of the run and resubmits at sol, as agents/ml-research-v3 does. Every child counts against max_total.
"""
from __future__ import annotations

import json
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

import platform_swarm as swarm

LEAD_ROLES = ("planner", "judge", "critic", "explorer", "selector", "mathematician", "referee")
WORKER_ROLES = ("formalizer", "prover", "experimenter")
SANDBOX = "sandbox"                         # runs a model-written search program: no model, network or credential
SANDBOX_AGENT = "lean-proof-sandbox"


@dataclass
class Finished:
    child_id: str
    role: str
    ok: bool
    response: dict | None
    error: str | None
    meta: dict = field(default_factory=dict)


class Dispatcher:
    def __init__(self, stage_root: Path, *, llm_mode: str, lead_tier: str = "astra",
                 astra_connection: str = "auto", worker_connection: str = "auto", max_concurrent: int = 20,
                 max_total: int = 200, child_memory_mb: int = 1024, child_timeout: int = 1800, log=print):
        if not swarm.available():
            raise RuntimeError("subagents are unavailable: the manifest needs a swarm section, and a subagent "
                               "cannot start subagents")
        self.stage_root = Path(stage_root)
        self.stage_root.mkdir(parents=True, exist_ok=True)
        self.llm_mode, self.lead_tier = llm_mode, lead_tier
        self.astra_connection, self.worker_connection = astra_connection, worker_connection
        self.max_concurrent, self.max_total = max(1, min(20, max_concurrent)), max(1, max_total)
        self.child_memory_mb, self.child_timeout, self.log = child_memory_mb, child_timeout, log
        self.inflight: dict[str, dict] = {}
        self.spawned = 0
        self.astra_on = lead_tier == "astra" and llm_mode != "mock"
        self.events: list[dict] = []
        self._seq = 0
        self._orphans: list[Finished] = []      # results that arrived while call() waited for another child

    # -- capacity --------------------------------------------------------------------------------------
    def free_slots(self) -> int:
        return max(0, min(self.max_concurrent - len(self.inflight), self.max_total - self.spawned))

    def exhausted(self) -> bool:
        return self.spawned >= self.max_total

    def route(self, role: str) -> tuple[str, str | None]:
        """(connection, tier) for a role."""
        if self.llm_mode == "mock" or role == SANDBOX:
            return "none", None
        if role in LEAD_ROLES and self.astra_on:
            return self.astra_connection or "auto", "astra"
        return self.worker_connection or "auto", "sol"

    # -- submit / poll -----------------------------------------------------------------------------------
    def submit(self, role: str, request: dict, tag: str = "") -> str | None:
        if self.free_slots() <= 0:
            return None
        self._seq += 1
        child_id = f"{role[:4]}-{self._seq:04d}" + (f"-{tag}" if tag else "")
        child_id = "".join(c if c.isalnum() or c in "-_" else "-" for c in child_id.lower())[:64]
        stage = self.stage_root / child_id
        stage.mkdir(parents=True, exist_ok=True)
        if role == SANDBOX:
            (stage / "job.json").write_text(json.dumps(request["job"]), encoding="utf-8")
            (stage / "program.py").write_text(request["program"], encoding="utf-8")
        else:
            (stage / "request.json").write_text(json.dumps({**request, "role": role, "llm": self.llm_mode}),
                                                encoding="utf-8")
        return self._spawn(child_id, role, stage, request)

    def _spawn(self, child_id: str, role: str, stage: Path, request: dict, retry_of: str | None = None) -> str:
        connection, tier = self.route(role)
        if role == SANDBOX:
            swarm.spawn(child_id, agent=SANDBOX_AGENT, files=str(stage), connection="none", datasets=[],
                        timeout_seconds=int(request["job"]["seconds"]) + 300)
        else:
            swarm.spawn(child_id, command=["python", "role_call.py"], files=str(stage), connection=connection,
                        tier=tier, memory_mb=self.child_memory_mb, timeout_seconds=self.child_timeout)
        self.spawned += 1
        self.inflight[child_id] = {"role": role, "stage": stage, "request": request, "tier": tier,
                                   "connection": connection, "t0": time.time(), "retry_of": retry_of}
        return child_id

    def poll(self, timeout: float = 5.0, interval: float = 1.0) -> list[Finished]:
        deadline = time.monotonic() + timeout
        while True:
            done = self._collect()
            if done or time.monotonic() >= deadline or not self.inflight:
                return done
            time.sleep(interval)

    def _collect(self) -> list[Finished]:
        done = []
        for cid in list(self.inflight):
            info = self.inflight[cid]
            item = swarm.child(cid)
            if item is None:
                reason = swarm.rejected(cid)
                if not reason:
                    continue
                self.inflight.pop(cid)
                if info["tier"] == "astra":         # every astra call in flight is resubmitted, not only the first
                    if self.astra_on:
                        self.astra_on = False
                        self.log(f"astra spawn rejected ({reason[:120]}); lead roles fall back to tier sol for this run")
                        self.events.append({"event": "astra_fallback", "child": cid, "reason": reason[:300]})
                    if self.free_slots() > 0:
                        self._spawn(cid + "-sol", info["role"], info["stage"], info["request"], retry_of=cid)
                        continue
                done.append(self._finish(cid, info, None, f"rejected: {reason[:300]}", {"status": "rejected"}))
                continue
            if not item.get("delivered"):
                continue
            self.inflight.pop(cid)
            response = None
            try:
                response = json.loads((swarm.output_dir(cid) / "response.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass
            error = (response or {}).get("error") or (None if response else f"no response ({item.get('status')})")
            done.append(self._finish(cid, info, response, error, item))
        return done

    def _finish(self, cid, info, response, error, item) -> Finished:
        meta = {"child": cid, "role": info["role"], "tier": info["tier"], "connection": info["connection"],
                "status": item.get("status"), "server": item.get("server"), "seconds": round(time.time() - info["t0"], 1),
                "retry_of": info.get("retry_of"), "error": error,
                "model": (response or {}).get("model"), "plan_tier": (response or {}).get("plan_tier"),
                "tokens": (response or {}).get("tokens"), "cost_usd": (response or {}).get("cost_usd")}
        self.events.append(meta)
        shutil.rmtree(info["stage"], ignore_errors=True)
        return Finished(cid, info["role"], error is None and bool((response or {}).get("text")), response, error, meta)

    def cancel_all(self) -> None:
        if self.inflight:
            swarm.cancel("*")
            self.inflight.clear()

    def call(self, role: str, request: dict, tag: str = "", timeout: float | None = None) -> Finished:
        """Submit one call and wait for it (used for the sequential lead decisions)."""
        cid = None
        while cid is None:
            if self.exhausted():
                return Finished("-", role, False, None, "child budget exhausted")
            cid = self.submit(role, request, tag)
            if cid is None:
                self.poll(5)            # wait for a free slot; results are dropped only for other callers' ids
        deadline = time.monotonic() + (timeout or self.child_timeout + 900)
        while time.monotonic() < deadline:
            for f in self.poll(10):
                if f.child_id == cid or f.meta.get("retry_of") == cid:
                    return f
                self._orphans.append(f)
            if cid not in self.inflight and not any(i.get("retry_of") == cid for i in self.inflight.values()):
                break
        return Finished(cid, role, False, None, "timed out waiting for the subagent")

    def gather(self, calls: list[tuple[str, dict, str]]) -> list[Finished]:
        """Run (role, request, tag) calls in parallel; results come back in the order of ``calls``."""
        out: list[Finished | None] = [None] * len(calls)
        waiting, index = list(range(len(calls))), {}
        deadline = time.monotonic() + 2 * self.child_timeout + 900
        while waiting or index:
            if time.monotonic() > deadline:
                for cid in [c for c, i in self.inflight.items() if c in index or i.get("retry_of") in index]:
                    swarm.cancel(cid)
                    self.inflight.pop(cid)
                for i in waiting:
                    out[i] = Finished("-", calls[i][0], False, None, "timed out before it could start")
                waiting = []
            while waiting and not self.exhausted():
                role, request, tag = calls[waiting[0]]
                cid = self.submit(role, request, tag)
                if cid is None:
                    break
                index[cid] = waiting.pop(0)
            if self.exhausted() and waiting:
                for i in waiting:
                    out[i] = Finished("-", calls[i][0], False, None, "child budget exhausted")
                waiting = []
            for f in self.poll(10):
                key = f.child_id if f.child_id in index else f.meta.get("retry_of")
                if key in index:
                    out[index.pop(key)] = f
                else:
                    self._orphans.append(f)
            for cid in [c for c in index if c not in self.inflight
                        and not any(i.get("retry_of") == c for i in self.inflight.values())]:
                i = index.pop(cid)                      # cancelled underneath us
                out[i] = Finished(cid, calls[i][0], False, None, "the subagent was lost")
        return out

    def take_orphans(self) -> list[Finished]:
        out, self._orphans = self._orphans, []
        return out
