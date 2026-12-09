"""Which connection and model serve each role, with ordered fallbacks.

The ``models`` input maps a role name, a group (``lead`` or ``worker``) or ``default`` to an ordered chain of
entries ``{"connection": "<alias or auto>", "model": "<optional model id>", "tier": "<optional tier>"}``. Any
connection may be paired with any model; the model is written into the child's request.json and passed to the
provider CLI/API by role_call.py. Resolution for a role: its own chain, then its group's, then ``default``, then
the legacy inputs (``lead_tier``, ``astra_connection``, ``worker_connection``), which map to the chains older
runs used: lead roles try astra and fall back to the worker account at sol; workers use the worker account at sol.

A call moves to the next entry when its entry is used up:
- usage limit (``usage_limit:`` errors, quota, plan budget handoff): the entry, and a named connection
  everywhere it appears, is out for the rest of the run;
- model not found / invalid model: that (connection, model) entry is out for the rest of the run;
- rate limit (HTTP 429, "rate limit", overloaded): the entry cools down (default 10 minutes);
- the platform rejected the spawn for that entry (account not approved, no plan at that tier): out for the run.
Every other error is the caller's business (the schedulers already retry by spending another attempt).
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass

LEAD_ROLES = ("planner", "judge", "critic", "explorer", "selector", "mathematician", "referee", "director",
              "librarian", "analyst", "decomposer", "prover_strong")
WORKER_ROLES = ("formalizer", "prover", "experimenter", "refuter", "implementer")
SWARM_ROLES = ("prover", "experimenter", "refuter", "implementer", "formalizer")   # rotated with ``diverse``
GROUPS = ("default", "lead", "worker")
ENTRY_KEYS = ("connection", "model", "tier")
MAX_ENTRIES = 8

USAGE, RATE, MODEL, REJECTED = "usage_limit", "rate_limit", "model_unavailable", "rejected"
FALLBACK_KINDS = (USAGE, RATE, MODEL, REJECTED)

_PREFIX = re.compile(r"^\s*(usage_limit|rate_limit|model_unavailable)\s*:", re.I)
_USAGE = re.compile(r"usage[ _-]?limit|insufficient[ _]quota|quota|credit balance|out of credits|insufficient credits|"
                    r"billing|spending limit|hit your (usage )?limit|limit reached|plan budget|handoff threshold|"
                    r"exceeded your current|payment required|\bhttp 402\b", re.I)
_RATE = re.compile(r"\b429\b|rate[ _-]?limit|too many requests|overloaded|\b529\b", re.I)
_MODEL = re.compile(r"model[_ ]not[_ ]found|invalid[_ ]model|unknown model|not a valid model|no such model|"
                    r"unsupported model|model .{0,80}(does not exist|is not supported|not available|not found)|"
                    r"does not have access to (the )?model|no endpoints found", re.I)


def classify(error: str | None) -> str | None:
    """usage_limit, rate_limit or model_unavailable for an error that should move a call to the next entry."""
    if not error:
        return None
    text = str(error)
    m = _PREFIX.match(text)
    if m:
        return m.group(1).lower()
    if _USAGE.search(text):
        return USAGE
    if _RATE.search(text):
        return RATE
    if _MODEL.search(text):
        return MODEL
    return None


_CLI_EXIT = re.compile(r"CLI exited with code [1-9]", re.I)


def quick_cli_failure(error: str | None, seconds) -> bool:
    """A model CLI that exits non-zero within a minute with no reply: an account problem, worth a fallback."""
    try:
        fast = seconds is not None and float(seconds) < 60
    except (TypeError, ValueError):
        fast = False
    return bool(error) and fast and bool(_CLI_EXIT.search(str(error)))


@dataclass(frozen=True)
class Route:
    connection: str | None          # alias or ID, "auto", or None to reuse the parent's account
    model: str | None = None
    tier: str | None = None
    legacy: bool = False            # legacy routes send the tier with a named account, as older runs did

    @property
    def key(self) -> tuple:
        return (self.connection, self.model, self.tier)

    def label(self) -> str:
        conn = self.connection or "parent"
        return conn + (f"/{self.model}" if self.model else "") + (f"@{self.tier}" if self.tier else "")

    def to_dict(self) -> dict:
        return {"connection": self.connection, "model": self.model, "tier": self.tier}


def parse_models(value) -> dict[str, list[Route]]:
    """Validates the ``models`` input. Raises ValueError with a readable message."""
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError("models must be an object such as {\"lead\": [{\"connection\": \"auto\", \"tier\": \"astra\"}]}")
    out: dict[str, list[Route]] = {}
    for key, chain in value.items():
        if not isinstance(key, str) or not re.fullmatch(r"[a-z_]{1,40}", key):
            raise ValueError(f"models: bad key {key!r} (use default, lead, worker or a role name)")
        if isinstance(chain, dict):
            chain = [chain]
        if not isinstance(chain, list) or not 1 <= len(chain) <= MAX_ENTRIES:
            raise ValueError(f"models.{key} must be a list of 1-{MAX_ENTRIES} entries")
        routes = []
        for i, entry in enumerate(chain):
            if isinstance(entry, str):
                entry = {"connection": entry}
            if not isinstance(entry, dict) or set(entry) - set(ENTRY_KEYS):
                raise ValueError(f"models.{key}[{i}] must be an object with connection, model and tier only")
            vals = {}
            for k in ENTRY_KEYS:
                v = entry.get(k)
                if v is not None and (not isinstance(v, str) or not v.strip() or len(v) > 200):
                    raise ValueError(f"models.{key}[{i}].{k} must be a nonempty string")
                vals[k] = v.strip() if isinstance(v, str) else None
            conn = vals["connection"] or "auto"
            routes.append(Route(None if conn == "parent" else conn, vals["model"], vals["tier"]))
        out[key] = routes
    return out


def legacy_chains(lead_tier: str, astra_connection: str | None, worker_connection: str | None) -> dict[str, list[Route]]:
    worker = Route(worker_connection or "auto", None, "sol", legacy=True)
    lead = [Route(astra_connection or "auto", None, "astra", legacy=True), worker] if lead_tier == "astra" else [worker]
    return {"lead": lead, "worker": [worker]}


class Router:
    """Chains plus what has been used up so far in this run."""

    def __init__(self, models: dict | None = None, *, lead_tier: str = "astra", astra_connection: str | None = "auto",
                 worker_connection: str | None = "auto", cooldown: float = 600.0, clock=time.time):
        self.models = parse_models(models)
        self.legacy = legacy_chains(lead_tier, astra_connection, worker_connection)
        self.cooldown, self.clock = cooldown, clock
        self.dead: dict[tuple, str] = {}             # route key -> reason
        self.dead_connections: dict[str, str] = {}   # named connection -> reason
        self.cooling: dict[tuple, float] = {}        # route key -> time it is usable again
        self.rotate: set[str] = set()                # roles whose calls take turns over their chain (diversity)
        self._turn: dict[str, int] = {}

    def chain(self, role: str) -> tuple[str, list[Route]]:
        group = "lead" if role in LEAD_ROLES else "worker"
        for name in (role, group, "default"):
            if name in self.models:
                return name, self.models[name]
        return f"legacy-{group}", self.legacy[group]

    def usable(self, r: Route) -> bool:
        if r.key in self.dead or (r.connection and r.connection in self.dead_connections):
            return False
        return self.cooling.get(r.key, 0.0) <= self.clock()

    def pick(self, role: str, busy: set | frozenset = frozenset()) -> tuple[Route | None, int, float | None, str]:
        """(route, index in chain, seconds to wait if every live entry is cooling down, chain name).

        busy holds named connections that already serve a call in flight. A Codex sign-in runs one job at a
        time, so the first usable entry on an idle account is preferred; when every usable entry is busy, the
        first usable one is returned and that call waits its turn on the account.
        """
        name, chain = self.chain(role)
        waits = []
        first = None
        order = list(range(len(chain)))
        if role in self.rotate and len(chain) > 1:
            # model diversity: parallel attempts of a swarm role go to different chain entries in turn, so they do
            # not all make the same model's mistakes; a used-up entry is still skipped
            k = self._turn.get(role, 0)
            self._turn[role] = k + 1
            order = order[k % len(chain):] + order[:k % len(chain)]
        for i in order:
            r = chain[i]
            if self.usable(r):
                if not busy or not r.connection or r.connection == "auto" or r.connection not in busy:
                    return r, i, None, name
                if first is None:
                    first = (r, i)
                continue
            if r.key not in self.dead and not (r.connection and r.connection in self.dead_connections):
                waits.append(self.cooling.get(r.key, 0.0) - self.clock())
        if first is not None:
            return first[0], first[1], None, name
        return None, -1, (max(1.0, min(waits)) if waits else None), name

    def mark(self, r: Route, kind: str, reason: str = "") -> None:
        reason = f"{kind}: {reason}"[:300]
        if kind == RATE or (kind == USAGE and r.connection in (None, "auto")):
            self.cooling[r.key] = self.clock() + self.cooldown   # "auto" may route to another account next time
        elif kind == USAGE:
            self.dead[r.key] = reason
            self.dead_connections[r.connection] = reason
        else:
            self.dead[r.key] = reason

    def exhausted_reason(self, role: str) -> str:
        name, chain = self.chain(role)
        parts = [f"{r.label()} ({self.dead.get(r.key) or self.dead_connections.get(r.connection or '') or 'cooling down'})"
                 for r in chain]
        return f"every model route for {role} (chain {name}) is used up: " + "; ".join(parts)

    def astra_on(self) -> bool:
        """Whether lead roles can still reach an astra entry (the legacy report field)."""
        _, chain = self.chain("planner")
        return any(r.tier == "astra" and r.key not in self.dead and r.connection not in self.dead_connections
                   for r in chain)

    def describe(self) -> dict:
        return {"chains": {k: [r.to_dict() for r in v] for k, v in self.models.items()},
                "legacy": {k: [r.to_dict() for r in v] for k, v in self.legacy.items()},
                "dead": [{"route": list(k), "reason": v} for k, v in self.dead.items()],
                "dead_connections": dict(self.dead_connections)}


_CAPABILITY = re.compile(r"Invalid (caches|model|memory_mb)\b|(memory_mb) may not exceed", re.I)


def capability_rejection(reason: str | None) -> str | None:
    """'caches', 'model' or 'memory_mb' when an older platform rejected a spawn field this agent can drop."""
    m = _CAPABILITY.search(reason or "")
    return (m.group(1) or m.group(2)).lower() if m else None


def swarm_limit_rejection(reason: str | None) -> bool:
    return bool(re.search(r"reached its limit of \d+ subagents", reason or ""))
