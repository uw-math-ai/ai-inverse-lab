"""Rolling dispatch of role calls to subagents (agents/shared/platform_swarm.py).

Subagents cannot spawn subagents, so all decomposition lives in the parent's scheduler; each child runs
role_call.py (one model call, or a short compile-and-repair loop for formalizers and provers when Lean is in
the shared cache) and returns JSON. Which connection and model serve a role comes from lps/routing.py: an
ordered chain per role, group or default, built from the ``models`` input or the legacy inputs. When a child
fails with a usage limit, rate limit or unknown model, or the platform rejects the spawn for that connection,
the entry is marked used up (or cooling down) and the same request is resubmitted to the next entry, under a
new child ID whose ``retry_of`` is the original. Every spawn counts against max_total.

Older platforms reject spawn fields they do not know (``caches``, ``model``) or a ``memory_mb`` above their
limit; such a rejection switches that field off for the rest of the run and resubmits unchanged otherwise.
The model is always in request.json, so role_call.py uses it even when the spawn cannot carry it.
"""
from __future__ import annotations

import inspect
import json
import os
import re
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

import platform_swarm as swarm

from . import routing
from .routing import LEAD_ROLES, WORKER_ROLES, Route  # noqa: F401  (re-exported for callers)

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


def _platform_supports_model() -> bool:
    if os.environ.get("LPS_SPAWN_MODEL") in ("0", "1"):
        return os.environ["LPS_SPAWN_MODEL"] == "1"
    try:
        st = swarm.status()
    except Exception:                       # noqa: BLE001
        return False
    feats = st.get("features") or st.get("spawn_fields") or st.get("spawn_options") or []
    return "model" in feats if isinstance(feats, (list, dict)) else False


class Dispatcher:
    def __init__(self, stage_root: Path, *, llm_mode: str, lead_tier: str = "astra",
                 astra_connection: str = "auto", worker_connection: str = "auto", models: dict | None = None,
                 max_concurrent: int = 20, max_total: int = 200, child_memory_mb: int = 1024,
                 lean_child_memory_mb: int | None = None, lean_child_concurrency: int = 6,
                 child_timeout: int = 1800, lean_child_timeout: int | None = None, rate_cooldown: float = 600.0,
                 diverse: bool = False, log=print):
        if not swarm.available():
            raise RuntimeError("subagents are unavailable: the manifest needs a swarm section, and a subagent "
                               "cannot start subagents")
        self.stage_root = Path(stage_root)
        self.stage_root.mkdir(parents=True, exist_ok=True)
        self.llm_mode, self.lead_tier = llm_mode, lead_tier
        self.router = routing.Router(models, lead_tier=lead_tier, astra_connection=astra_connection,
                                     worker_connection=worker_connection, cooldown=rate_cooldown)
        if diverse:
            self.router.rotate = set(routing.SWARM_ROLES)
        self.max_concurrent, self.max_total = max(1, min(20, max_concurrent)), max(1, max_total)
        self.child_memory_mb, self.child_timeout, self.log = child_memory_mb, child_timeout, log
        self.lean_child_memory_mb = lean_child_memory_mb
        self.lean_child_concurrency = max(1, int(lean_child_concurrency or 1))
        self.lean_child_timeout = lean_child_timeout or child_timeout
        self.inflight: dict[str, dict] = {}
        self.spawned = 0
        self.events: list[dict] = []
        self._seq = 0
        self._orphans: list[Finished] = []      # results that arrived while call() waited for another child
        self._ready: list[Finished] = []        # finished without a child (no route left, budget used up)
        # spawn fields an older platform may not know; switched off on the first rejection that names them
        self.caps = {"caches": bool(os.environ.get("AGENT_CACHE_DIR")), "model": None, "memory_mb": True}

    def _routed(self) -> bool:
        """Whether calls follow the model chains (always with llm=platform; with llm=mock only when ``models`` is
        given, so tests can exercise fallbacks at no cost)."""
        return self.llm_mode != "mock" or bool(self.router.models)

    @property
    def astra_on(self) -> bool:
        return self.llm_mode != "mock" and self.router.astra_on()

    # -- capacity --------------------------------------------------------------------------------------
    def free_slots(self) -> int:
        return max(0, min(self.max_concurrent - len(self.inflight), self.max_total - self.spawned))

    def exhausted(self) -> bool:
        return self.spawned >= self.max_total

    def no_route(self, role: str) -> bool:
        """Whether every model route for this role is used up for good (not merely cooling down)."""
        if not self._routed():
            return False
        r, _, wait, _ = self.router.pick(role)
        return r is None and wait is None

    def busy_connections(self) -> set:
        """Named accounts already serving a model call in flight (spread new calls to idle backups first)."""
        return {i["connection"] for i in self.inflight.values()
                if i.get("route") is not None and i.get("connection") not in (None, "none", "auto")}

    def lean_inflight(self) -> int:
        return sum(1 for i in self.inflight.values() if (i.get("request") or {}).get("lean"))

    def active(self, ids) -> bool:
        """Whether any of these calls (by original child ID) is still queued, running or awaiting a retry."""
        ids = set(ids)
        return any(i.get("root") in ids for i in self.inflight.values())

    def route(self, role: str) -> tuple[str | None, str | None]:
        """(connection, tier) a new call for this role would use now."""
        if self.llm_mode == "mock" or role == SANDBOX:
            return "none", None
        r, _, _, _ = self.router.pick(role)
        return (r.connection, r.tier) if r else (None, None)

    # -- submit / poll -----------------------------------------------------------------------------------
    def submit(self, role: str, request: dict, tag: str = "") -> str | None:
        if self.free_slots() <= 0:
            return None
        if request.get("lean") and self.lean_inflight() >= self.lean_child_concurrency:
            return None
        self._seq += 1
        child_id = f"{role[:4]}-{self._seq:04d}" + (f"-{tag}" if tag else "")
        child_id = "".join(c if c.isalnum() or c in "-_" else "-" for c in child_id.lower())[:58]
        stage = self.stage_root / child_id
        stage.mkdir(parents=True, exist_ok=True)
        if role == SANDBOX:
            (stage / "job.json").write_text(json.dumps(request["job"]), encoding="utf-8")
            (stage / "program.py").write_text(request["program"], encoding="utf-8")
        info = {"role": role, "stage": stage, "request": request, "root": child_id, "attempt": 0, "fallbacks": [],
                "t0": time.time(), "retry_of": None}
        done = self._dispatch(child_id, info)
        if done is not None:
            self._ready.append(done)
        return child_id

    def _spawn_call(self, child_id: str, **kw) -> None:
        """platform_swarm.spawn, plus the optional fields newer platforms accept (caches, model)."""
        extra = {k: kw.pop(k) for k in ("caches", "model") if kw.get(k) is not None}
        kw.pop("caches", None), kw.pop("model", None)
        if not extra:
            swarm.spawn(child_id, **kw)
            return
        params = inspect.signature(swarm.spawn).parameters
        if all(k in params for k in extra):
            swarm.spawn(child_id, **kw, **extra)
            return
        request = {"action": "spawn", "id": child_id, "inputs": kw.pop("inputs", None) or {}}
        files = kw.pop("files", None)
        request.update({k: v for k, v in kw.items() if v is not None}, **extra)
        if files is not None:
            request["files"] = str(Path(files).resolve())
        swarm._submit(request)          # the helper's own request writer, for fields its spawn() predates

    def _dispatch(self, cid: str, info: dict) -> Finished | None:
        """Spawn ``info`` as child ``cid`` on the best usable route. Returns a Finished when it cannot start."""
        role, request = info["role"], info["request"]
        if self.spawned >= self.max_total:
            return self._finish(cid, info, None, "child budget exhausted", {"status": "not_started"})
        if role == SANDBOX:
            kw = {"agent": SANDBOX_AGENT, "files": str(info["stage"]), "connection": "none", "datasets": [],
                  "timeout_seconds": int(request["job"]["seconds"]) + 300}
            if self.caps["caches"]:
                kw["caches"] = []       # model-written code must never see the writable Lean cache
            self._spawn_call(cid, **kw)
            self.spawned += 1
            self.inflight[cid] = {**info, "route": None, "connection": "none", "tier": None, "model": None,
                                  "t_spawn": time.time()}
            return None
        if self.llm_mode == "mock" and not self.router.models:
            route, index, chain = Route("none"), 0, "mock"
        else:
            route, index, wait, chain = self.router.pick(role, self.busy_connections())
            if route is None:
                if wait is None:
                    return self._finish(cid, info, None, self.router.exhausted_reason(role), {"status": "not_started"})
                if not info.get("deferred_logged"):
                    self.log(f"{role}: every model route is cooling down; retrying in {wait:.0f}s")
                self.inflight[cid] = {**info, "deferred_until": time.time() + wait, "route": None,
                                      "deferred_logged": True}
                return None
        lean = request.get("lean")
        (info["stage"] / "request.json").write_text(json.dumps(
            {**request, "role": role, "llm": self.llm_mode, "model": route.model}), encoding="utf-8")
        memory = self.lean_child_memory_mb if lean and self.lean_child_memory_mb and self.caps["memory_mb"] \
            else self.child_memory_mb
        if self.caps["model"] is None:
            self.caps["model"] = _platform_supports_model()
        mock = self.llm_mode == "mock"           # mock children never get an account, whatever the chain says
        # Model children read only their request files and the shared Lean cache. The parent's datasets (the
        # study folder grows with every archived run: 1.4 GB by run 931fa32d) would be uploaded to every child
        # over SSH before it starts, and several such uploads at once outlast the platform's startup lease.
        kw = {"command": ["python", "role_call.py"], "files": str(info["stage"]),
              "connection": "none" if mock else route.connection, "tier": None if mock else route.tier,
              "memory_mb": memory, "datasets": [],
              "timeout_seconds": self.lean_child_timeout if lean else self.child_timeout}
        if route.model and self.caps["model"] and not mock:
            kw["model"] = route.model
        self._spawn_call(cid, **kw)
        self.spawned += 1
        self.inflight[cid] = {**info, "route": route, "route_index": index, "chain": chain,
                              "connection": route.connection, "tier": route.tier, "model": route.model,
                              "memory_mb": memory, "t_spawn": time.time()}
        return None

    def _redispatch(self, old: str, info: dict) -> Finished | None:
        info = {k: v for k, v in info.items() if k not in ("deferred_until",)}
        info["attempt"] += 1
        info["retry_of"] = info["root"]
        cid = f"{info['root'][:58]}-r{info['attempt']}"
        return self._dispatch(cid, info)

    def _fallback(self, cid: str, info: dict, kind: str, reason: str) -> Finished | None:
        route: Route = info["route"]
        self.router.mark(route, kind, reason)
        ev = {"event": "model_fallback", "child": cid, "root": info["root"], "role": info["role"], "kind": kind,
              "from": route.label(), "reason": reason[:300]}
        if route.legacy and route.tier == "astra":
            ev["event"] = "astra_fallback"
            if not any(e.get("event") == "astra_fallback" for e in self.events):
                self.log(f"astra spawn rejected or used up ({reason[:120]}); lead roles fall back to tier sol for this run")
        nxt, _, _, _ = self.router.pick(info["role"])
        ev["to"] = nxt.label() if nxt else None
        self.events.append(ev)
        info["fallbacks"] = info["fallbacks"] + [{"from": route.label(), "kind": kind, "reason": reason[:200]}]
        self.log(f"{info['role']} {cid}: {kind} on {route.label()}; "
                 + (f"resubmitting on {nxt.label()}" if nxt else "no other route is usable now"))
        return self._redispatch(cid, info)

    def poll(self, timeout: float = 5.0, interval: float = 1.0) -> list[Finished]:
        deadline = time.monotonic() + timeout
        while True:
            done = self._collect()
            if done or time.monotonic() >= deadline or not self.inflight:
                return done
            time.sleep(interval)

    def _collect(self) -> list[Finished]:
        done, self._ready = self._ready, []
        for cid in list(self.inflight):
            info = self.inflight[cid]
            if "deferred_until" in info:
                if time.time() >= info["deferred_until"]:
                    self.inflight.pop(cid)
                    f = self._dispatch(cid, {k: v for k, v in info.items() if k != "deferred_until"})
                    if f is not None:
                        done.append(f)
                continue
            item = swarm.child(cid)
            if item is None:
                reason = swarm.rejected(cid)
                if not reason:
                    continue
                self.inflight.pop(cid)
                f = self._on_rejected(cid, info, reason)
                if f is not None:
                    done.append(f)
                continue
            if not item.get("delivered"):
                continue
            self.inflight.pop(cid)
            response = None
            try:
                response = json.loads((swarm.output_dir(cid) / "response.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass
            if not isinstance(response, dict):
                response = None
            error = (response or {}).get("error") or (None if response else
                                                      (item.get("error") or f"no response ({item.get('status')})"))
            kind = routing.classify((response or {}).get("error_kind") or error or item.get("error"))
            if error and not kind and routing.quick_cli_failure(error, (response or {}).get("seconds")):
                # The CLI died within seconds with no reply: a sign-in or account problem, not the prompt
                # (run aea27b03: every call on one Codex account failed in 3 s). Cool the account down and
                # send the call to the next one instead of losing it.
                kind, error = routing.RATE, f"account failed at once ({error})"
                self.spawned = max(0, self.spawned - 1)     # it did no work: do not charge the subagent budget
            if error and kind and info.get("route") is not None and self._routed():
                f = self._fallback(cid, info, kind, str(error))
                if f is not None:
                    done.append(f)
                continue
            done.append(self._finish(cid, info, response, error, item))
        return done

    def _on_rejected(self, cid: str, info: dict, reason: str) -> Finished | None:
        cap = routing.capability_rejection(reason)
        if cap:
            if cap == "memory_mb":
                m = re.search(r"\((\d+)\)|less than or equal to (\d+)", reason)
                limit = int(next(g for g in m.groups() if g)) if m else None
                if limit and self.lean_child_memory_mb and self.lean_child_memory_mb > limit:
                    self.lean_child_memory_mb = limit
                else:
                    self.caps["memory_mb"] = False
            else:
                self.caps[cap] = False
            self.log(f"the platform does not accept spawn field {cap} ({reason[:120]}); continuing without it")
            self.events.append({"event": "spawn_field_dropped", "field": cap, "reason": reason[:300]})
            return self._redispatch(cid, info)
        if info["role"] == SANDBOX or info.get("route") is None or not self._routed() \
                or routing.swarm_limit_rejection(reason):
            return self._finish(cid, info, None, f"rejected: {reason[:300]}", {"status": "rejected"})
        return self._fallback(cid, info, routing.classify(reason) or routing.REJECTED, f"spawn rejected: {reason}")

    def _finish(self, cid, info, response, error, item) -> Finished:
        route: Route | None = info.get("route")
        meta = {"child": cid, "role": info["role"], "tier": info.get("tier"), "connection": info.get("connection"),
                "model": info.get("model"), "chain": info.get("chain"), "route_index": info.get("route_index"),
                "status": item.get("status"), "server": item.get("server"),
                "seconds": round(time.time() - info["t0"], 1), "retry_of": info.get("retry_of"),
                "fallbacks": info.get("fallbacks") or [], "error": error,
                "served_model": (response or {}).get("model"), "provider": (response or {}).get("provider"),
                "plan_tier": (response or {}).get("plan_tier"), "memory_mb": info.get("memory_mb"),
                "tokens": (response or {}).get("tokens"), "cost_usd": (response or {}).get("cost_usd")}
        if route is not None:
            meta["route"] = route.label()
        lean = (response or {}).get("lean")
        if isinstance(lean, dict) and (lean.get("used") or lean.get("reason")):
            meta["lean"] = lean
        self.events.append(meta)
        shutil.rmtree(info["stage"], ignore_errors=True)
        return Finished(cid, info["role"], error is None and bool((response or {}).get("text")), response, error, meta)

    def cancel_all(self) -> None:
        if self.inflight:
            swarm.cancel("*")
            self.inflight.clear()

    def _lost(self, cid: str) -> bool:
        return not self.active([cid]) and not any(f.child_id == cid or f.meta.get("retry_of") == cid
                                                  for f in self._ready)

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
            if self._lost(cid):
                break
        return Finished(cid, role, False, None, "timed out waiting for the subagent")

    def gather(self, calls: list[tuple[str, dict, str]]) -> list[Finished]:
        """Run (role, request, tag) calls in parallel; results come back in the order of ``calls``."""
        out: list[Finished | None] = [None] * len(calls)
        waiting, index = list(range(len(calls))), {}
        longest = max([self.lean_child_timeout if (r or {}).get("lean") else self.child_timeout
                       for _, r, _ in calls] or [self.child_timeout])
        deadline = time.monotonic() + 2 * longest + 900
        while waiting or index:
            if time.monotonic() > deadline:
                for cid in [c for c, i in self.inflight.items() if i.get("root") in index]:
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
            for cid in [c for c in index if self._lost(c)]:
                i = index.pop(cid)                      # cancelled underneath us
                out[i] = Finished(cid, calls[i][0], False, None, "the subagent was lost")
        return out

    def take_orphans(self) -> list[Finished]:
        out, self._orphans = self._orphans, []
        return out

    # -- reporting -------------------------------------------------------------------------------------
    def model_summary(self, events: list[dict] | None = None) -> dict:
        """Calls per route (connection/model@tier) and the fallbacks taken, for result.json and report.md."""
        events = self.events if events is None else events
        calls: dict[str, dict] = {}
        for e in events:
            if "role" not in e or e.get("role") == SANDBOX or "child" not in e or "event" in e:
                continue
            key = e.get("route") or e.get("connection") or "-"
            c = calls.setdefault(key, {"calls": 0, "failed": 0, "served_models": {}, "roles": {}})
            c["calls"] += 1
            c["failed"] += 1 if e.get("error") else 0
            if e.get("served_model"):
                c["served_models"][e["served_model"]] = c["served_models"].get(e["served_model"], 0) + 1
            c["roles"][e["role"]] = c["roles"].get(e["role"], 0) + 1
        fallbacks = [e for e in events if e.get("event") in ("model_fallback", "astra_fallback")]
        return {"calls_by_route": calls, "fallbacks": len(fallbacks),
                "fallback_events": [{k: e.get(k) for k in ("role", "kind", "from", "to", "reason")} for e in fallbacks][-50:],
                "routing": self.router.describe(), "spawn_fields": dict(self.caps)}
