"""Research mode: topic -> conjectures -> computer search -> refine -> novelty check -> informal proof -> Lean.

Like pipeline.py, this is a model-free scheduler. Every round, explorers propose conjectures, a sandboxed search
tries to break each one, and the outcomes (counterexamples included) go back to the explorers. The best survivors
get an informal proof with an independent referee, then the ordinary Lean pipeline. ``outcome`` names the
strongest thing established about a conjecture; only ``kernel_verified`` and ``kernel_disproved`` were checked by Lean.
"""
from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import experiments, literature, prompts
from .llm import extract_json
from .pipeline import Pipeline

FIELDS = ("title", "statement", "motivation", "closest_known", "test_plan")
DISCOVERY_SHARE = 0.6           # of the subagent budget and of the time; the rest is kept for proofs


class Research:
    def __init__(self, cfg: dict, out: Path, lean, dispatcher, log=print, progress=None, handoff=None):
        self.cfg, self.out, self.lean, self.d, self.log = cfg, Path(out), lean, dispatcher, log
        self.progress, self.handoff = progress or (lambda x: None), handoff or (lambda: False)
        self.t0 = time.time()
        self.items: list[dict] = []
        self.notes: list[str] = []
        self.lit: dict = {}
        self.self_test: dict | None = None
        self.budget = dispatcher.max_total

    # ------------------------------------------------------------------------------------------- utils
    def elapsed(self) -> float:
        return time.time() - self.t0

    def stop(self, share: float = 1.0) -> bool:
        """True when the run should move on: plan nearly used up, or this share of the time budget spent."""
        if self.handoff():
            if not any("handoff" in n for n in self.notes):
                self.notes.append("plan usage threshold reached (handoff)")
            return True
        return self.elapsed() > share * float(self.cfg["time_budget_seconds"])

    def _req(self, role: str, prompt: str, brief: dict | None = None) -> dict:
        return {"system": prompts.system(role, "", []), "prompt": prompt, "timeout": int(self.cfg["call_timeout"]),
                "brief": brief or {}, "mock": self.cfg.get("mock")}

    def _search(self, query: str) -> dict:
        if not self.cfg.get("literature", True):
            return {"hits": [], "ok": False, "error": "literature search is off"}
        return literature.search(query, int(self.cfg["literature_hits"]))

    @staticmethod
    def _data(f) -> dict:
        data = extract_json((f.response or {}).get("text") or "")
        return data if isinstance(data, dict) else {}

    def save(self) -> None:
        for c in self.items:
            c["outcome"] = outcome(c)
        (self.out / "conjectures.json").write_text(json.dumps(self.items, ensure_ascii=False, indent=1, default=str),
                                                   encoding="utf-8")

    # --------------------------------------------------------------------------------------- discovery
    def record(self) -> str:
        return "\n".join(f"- [{c['id']}] {c['statement'][:900]}\n  Computer search: {experiments.evidence(c['search'])[:900]}"
                         for c in self.items[-24:])

    def round(self, k: int) -> bool:
        explorers = int(self.cfg["explorers"])
        room = int(self.budget * DISCOVERY_SHARE) - self.d.spawned - explorers
        count = min(int(self.cfg["conjectures_per_round"]), room // 2)     # a program and a search for each
        if count < 1:
            self.notes.append(f"round {k + 1} skipped: the discovery share of the subagent budget is used up")
            return False
        each = -(-count // explorers)
        hits = literature.digest(self.lit, int(self.cfg["literature_hits"]))
        replies = self.d.gather([("explorer", self._req("explorer", prompts.explorer(
            self.cfg["topic"], self.cfg["background"], hits, self.record(),
            prompts.LENSES[(i + k * explorers) % len(prompts.LENSES)], each), {"round": k, "index": i}), f"r{k}-{i}")
            for i in range(explorers)])
        lists = []
        for f in replies:
            found = self._data(f).get("conjectures")
            lists.append([c for c in found if isinstance(c, dict)] if isinstance(found, list) else [])
        if not any(lists):
            self.notes.append(f"round {k + 1}: no conjectures ({next((f.error for f in replies if f.error), 'empty replies')})")
            return False
        seen, new = {" ".join(c["statement"].lower().split()) for c in self.items}, []
        for j in range(max(map(len, lists))):                              # every explorer's best first
            for raw in (x[j] for x in lists if j < len(x)):
                c = {key: str(raw.get(key) or "")[:6000] for key in FIELDS}
                key = " ".join(c["statement"].lower().split())
                if not key or key in seen or len(new) >= count:
                    continue
                seen.add(key)
                q = raw.get("queries")
                c.update(id=f"C{len(self.items) + len(new) + 1}", round=k + 1, title=c["title"][:200] or "untitled",
                         kind="existence" if raw.get("kind") == "existence" else "universal",
                         queries=[str(s) for s in q[:2]] if isinstance(q, list) else [])
                new.append(c)
        self.log(f"round {k + 1}: {len(new)} new conjectures")
        records = experiments.run(self.d, new, self._req, float(self.cfg["search_seconds"]), self.log)
        for c in new:
            c["search"] = records[c["id"]]
        self.items += new
        alive = [c for c in new if not refuted(c)]
        with ThreadPoolExecutor(4) as pool:
            for c, r in zip(alive, pool.map(lambda c: self._search(" ".join(c["queries"]) or c["statement"]), alive)):
                c["literature"] = r
        self.save()
        return True

    # ------------------------------------------------------------------------------------------ proofs
    def select(self) -> list[dict]:
        alive = [c for c in self.items if not refuted(c)]
        if not alive or int(self.cfg["research_targets"]) < 1:
            return []
        listing = [{"id": c["id"], "statement": c["statement"][:2500], "kind": c["kind"], "motivation": c["motivation"][:500],
                    "search": experiments.evidence(c["search"]),
                    "hits": literature.digest(c.get("literature") or {}, 4, 350)} for c in alive]
        f = self.d.call("selector", self._req("selector", prompts.selector(
            self.cfg["topic"], listing, self.lean.prelude if self.lean else []), {"ids": [c["id"] for c in alive]}))
        by_id, ranked = {c["id"]: c for c in alive}, []
        ranking = self._data(f).get("ranking")
        for r in ranking if isinstance(ranking, list) else []:
            c = by_id.pop(str(r.get("id")), None) if isinstance(r, dict) else None
            if c:
                c.update({k: r.get(k) for k in ("novelty", "related", "interest", "formalizable", "reason")})
                ranked.append(c)
        if not ranked:
            self.notes.append(f"the selector gave no ranking ({f.error or 'unparseable reply'}); conjectures that passed "
                              "a search go first")
            ranked = sorted(alive, key=lambda c: c["search"]["verdict"] not in ("none", "hit"))
        self.save()
        return [c for c in ranked if c.get("novelty") not in ("known", "follows_easily")][:int(self.cfg["research_targets"])]

    def informal(self, targets: list[dict]) -> None:
        todo = targets
        for attempt in range(1 + int(self.cfg["proof_revisions"])):
            if not todo or self.stop(0.8):
                return
            calls = []
            for c in todo:
                old = c.get("informal") or {}
                calls.append(("mathematician", self._req("mathematician", prompts.mathematician(
                    c["statement"], self.cfg["background"], experiments.evidence(c["search"]),
                    literature.digest(c.get("literature") or {}), old.get("proof", ""),
                    json.dumps(old.get("referee") or {}, ensure_ascii=False)[:6000])), f"{c['id']}-{attempt}"))
            written = []
            for c, f in zip(todo, self.d.gather(calls)):
                data = self._data(f)
                if data.get("status") in ("proof", "disproof", "partial") and str(data.get("proof") or "").strip():
                    c["informal"] = {"status": data["status"], "proof": str(data["proof"])[:40000], "accepted": False,
                                     "proved_statement": str(data.get("proved_statement") or "")[:6000], "referee": None}
                    written.append(c)
                elif not c.get("informal"):
                    c["informal"] = {"status": "stuck", "proof": "", "accepted": False, "referee": None,
                                     "error": f.error or str(data.get("proof") or "")[:500]}
            reviews = self.d.gather([("referee", self._req("referee", prompts.referee(
                claim(c), c["informal"]["status"], c["informal"]["proof"])), f"{c['id']}-{attempt}") for c in written])
            for c, f in zip(written, reviews):
                data = self._data(f)
                c["informal"].update(referee=data or {"error": f.error or "unparseable reply"},
                                     accepted=data.get("accept") is True)
                self.log(f"  informal {c['informal']['status']} of {c['id']}: "
                         f"{'accepted by the referee' if c['informal']['accepted'] else 'not accepted'}")
            todo = [c for c in written if not c["informal"]["accepted"]]
            self.save()

    def formal(self, targets: list[dict]) -> None:
        if self.lean is None:
            if targets:
                self.notes.append("no Lean in this run: nothing is formally verified")
            return
        for i, c in enumerate(targets):
            if c.get("formalizable") is False:
                c["formal"] = {"status": "skipped", "error": "the selector judged it not expressible with the Lean imports"}
                continue
            if self.stop() or self.d.spawned >= self.budget:
                c["formal"] = {"status": "skipped", "error": "time, plan or subagent budget used up"}
                continue
            left = len(targets) - i
            self.d.max_total = self.d.spawned + max(1, (self.budget - self.d.spawned) // left)
            folder = self.out / c["id"]
            folder.mkdir(exist_ok=True)
            cfg = {**self.cfg, "problem": claim(c), "lean_statement": "", "theorem_name": f"conjecture_{c['id']}",
                   "informal_proof": (c.get("informal") or {}).get("proof"), "counterexample_search": False,
                   "literature": False,
                   "time_budget_seconds": max(60, (float(self.cfg["time_budget_seconds"]) - self.elapsed()) / left)}
            self.log(f"Lean: {c['id']} ({c['title']})")
            try:        # a failure on one target (statement never elaborates, internal error) must not stop the others
                pipe = Pipeline(cfg, folder, self.lean, self.d, log=self.log, handoff=self.handoff)
                pipe.self_test, pipe.evidence = self.self_test, experiments.evidence(c["search"])
                if c.get("literature"):
                    pipe.lit["intake"] = c["literature"]
                r = pipe.run()
            except Exception as exc:        # noqa: BLE001
                self.d.cancel_all()
                r = {"status": "error", "claim_type": "unproved", "error": f"{type(exc).__name__}: {str(exc)[:1000]}"}
            if r.get("status") == "error":
                self.notes.append(f"Lean stage for {c['id']} failed: {str(r.get('error'))[:300]}")
                self.log(f"Lean stage for {c['id']} failed; continuing with the other targets")
            self.self_test = r.get("self_test") or self.self_test
            c["formal"] = {k: r.get(k) for k in ("status", "claim_type", "error", "statement", "critic",
                                                 "vacuous_hypotheses", "gate", "notes")}
            (folder / "result.json").write_text(json.dumps(r, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
            self.save()
        self.d.max_total = self.budget

    # -------------------------------------------------------------------------------------------- run
    def run(self) -> dict:
        self.lit = self._search(self.cfg["topic"])
        self.log(f"TheoremSearch: {len(self.lit['hits'])} hits" + (f" ({self.lit['error']})" if self.lit.get("error") else ""))
        rounds = int(self.cfg["research_rounds"])
        for k in range(rounds):
            if self.stop(DISCOVERY_SHARE) or not self.round(k):
                break
            self.progress(0.05 + 0.5 * (k + 1) / rounds)
        targets = [] if self.stop() else self.select()
        self.informal(targets)
        self.progress(0.7)
        self.formal(targets)
        self.d.cancel_all()
        self.save()
        (self.out / "subagents.jsonl").write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in self.d.events),
                                                  encoding="utf-8")
        ev = [e for e in self.d.events if "role" in e and "event" not in e]
        tested = [c for c in self.items if c["search"]["verdict"] not in ("untested", "error")]
        return {"mode": "research", "status": "completed" if tested else "incomplete", "topic": self.cfg["topic"],
                "claim_type": "see conjectures", "conjectures": self.items, "targets": [c["id"] for c in targets],
                "literature": self.lit, "notes": self.notes, "self_test": self.self_test,
                "seconds": round(self.elapsed(), 1),
                "subagents": {"spawned": self.d.spawned, "failed": sum(1 for e in ev if e.get("error")),
                              "tokens": sum(int(e.get("tokens") or 0) for e in ev),
                              "cost_usd": round(sum(float(e.get("cost_usd") or 0) for e in ev), 4),
                              "models": self.d.model_summary()}}


def refuted(c: dict) -> bool:
    return c["kind"] == "universal" and c["search"]["verdict"] == "hit"


def claim(c: dict) -> str:
    """What the informal proof is about: the conjecture, or the weaker statement a partial result proves."""
    i = c.get("informal") or {}
    return i["proved_statement"] if i.get("status") == "partial" and i.get("proved_statement") else c["statement"]


def outcome(c: dict) -> str:
    formal, informal, verdict = c.get("formal") or {}, c.get("informal") or {}, c["search"]["verdict"]
    partial = "partial_" if informal.get("status") == "partial" else ""
    if formal.get("status") in ("proved", "disproved"):
        critic = formal.get("critic") or {}
        if formal.get("vacuous_hypotheses") or critic.get("vacuous") or critic.get("faithful") is False:
            return "lean_statement_doubtful"        # Lean accepted a proof, but maybe not of this conjecture
        return partial + ("kernel_verified" if formal["status"] == "proved" else "kernel_disproved")
    if informal.get("accepted"):
        return partial + ("informal_disproof" if informal["status"] == "disproof" else "informal_proof")
    if c.get("novelty") in ("known", "follows_easily"):
        return "known"
    exists = c["kind"] == "existence"
    return {"hit": "constructed" if exists else "refuted",
            "suspect": "suspected_witness" if exists else "suspected_counterexample",
            "none": "no_witness_found" if exists else "survived_search"}.get(verdict, "untested")
