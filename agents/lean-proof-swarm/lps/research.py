"""Research mode: topic -> directed conjectures -> computer search -> novelty -> informal proof -> refute -> queue.

Like pipeline.py, this is a model-free scheduler. The shape follows what the runs showed: the ideas come from a
short sequential chain on a strong model, and the swarm pays off where work is independent and cheap.

- Research core (lead model, sequential): a director reads the study ledger and its journal and sets each round's
  directions; explorers propose conjectures along them; a librarian checks novelty; a selector scores how
  constructive and how provable each survivor is; a mathematician writes the proof, a referee and a line-by-line
  analyst check it, and objections go back for up to ``proof_revisions`` repairs.
- Worker pool (swarm, parallel): experimenters search for counterexamples, refuters attack claims whose proofs
  were accepted (the refutation rate is reported), implementers run the algorithm on synthetic data.
- Lean is not run here by default (``verification: queue``): results that pass the promotion gate go into the
  ledger's queue for the verification worker (verify mode, lps/verify.py). ``verification: inline`` keeps the old
  behaviour of proving the targets in Lean inside this run.

``outcome`` names the strongest thing established about a conjecture; only ``kernel_verified`` and
``kernel_disproved`` were checked by Lean.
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
NOT_NEW = ("known", "follows_easily", "near_duplicate")


class Research:
    def __init__(self, cfg: dict, out: Path, lean, dispatcher, log=print, progress=None, handoff=None, ledger=None):
        self.cfg, self.out, self.lean, self.d, self.log = cfg, Path(out), lean, dispatcher, log
        self.progress, self.handoff = progress or (lambda x: None), handoff or (lambda: False)
        self.t0 = time.time()
        self.items: list[dict] = []
        self.notes: list[str] = []
        self.lit: dict = {}
        self.self_test: dict | None = None
        self.budget = dispatcher.max_total
        self.ledger = ledger
        self.directions: list[str] = []
        self.duplicates: list[dict] = []
        self.refutation = {"claims": 0, "searches": 0, "refuted": 0}
        self.promoted: list[str] = []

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
        return {"system": prompts.system(role, "", [], (brief or {}).get("lens", "")), "prompt": prompt,
                "timeout": int(self.cfg["call_timeout"]), "brief": brief or {}, "mock": self.cfg.get("mock")}

    # ------------------------------------------------------------------------------------------ ledger
    def _ledger_text(self) -> str:
        return self.ledger.digest() if self.ledger else ""

    def _targets_text(self) -> str:
        return "\n".join(f"- [{c['id']}] {c['statement'][:900]}" for c in self.items if c.get("fixed"))

    def _to_ledger(self, c: dict, state: str, note: str = "", **fields) -> None:
        if self.ledger is not None and c.get("ledger_id"):
            try:
                self.ledger.advance(c["ledger_id"], state, note, **fields)
            except Exception as exc:        # noqa: BLE001 - the ledger must never stop discovery
                self.notes.append(f"ledger update for {c['id']} failed: {exc}")

    def _register(self, c: dict) -> None:
        """Put a tested conjecture in the ledger and move it as far as its search allows."""
        if self.ledger is None:
            return
        try:
            rid, new = self.ledger.add(c["statement"], title=c["title"], kind=c["kind"], fixed=bool(c.get("fixed")),
                                       source=f"run {self.cfg.get('run_label') or ''} {c['id']}".strip(),
                                       lean_statement=c.get("lean_statement") or "")
        except Exception as exc:            # noqa: BLE001
            self.notes.append(f"ledger: could not add {c['id']}: {exc}")
            return
        c["ledger_id"] = rid
        v = c["search"]["verdict"]
        ev = {"search": {"verdict": v, "summary": experiments.evidence(c["search"])}}
        if refuted(c):
            self._to_ledger(c, "refuted", "counterexample found by computer search", evidence=ev)
        elif v == "none" or (v == "hit" and c["kind"] == "existence"):
            self._to_ledger(c, "numerically_supported", experiments.evidence(c["search"])[:300], evidence=ev)
        else:
            self._to_ledger(c, "conjecture", "", evidence=ev)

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

    def direct(self, k: int) -> list[str]:
        """The research core: one lead call that sets this round's directions and writes the journal."""
        explorers = int(self.cfg["explorers"])
        fallback = [prompts.LENSES[(i + k * explorers) % len(prompts.LENSES)] for i in range(explorers)]
        if not self.cfg.get("director", True):
            return fallback
        f = self.d.call("director", self._req("director", prompts.director(
            self.cfg["topic"], self.cfg["background"], self._ledger_text(), self._targets_text(), self.record(),
            explorers, k + 1), {"round": k}), f"r{k}")
        data = self._data(f)
        got = [str(x)[:1500] for x in data.get("directions") or [] if str(x).strip()] if isinstance(
            data.get("directions"), list) else []
        if data.get("journal") and self.ledger is not None:
            self.ledger.note(str(data["journal"]), f"director, round {k + 1}")
        self.directions.append({"round": k + 1, "directions": got, "journal": str(data.get("journal") or "")[:2000],
                                "error": f.error})
        if not got:
            self.notes.append(f"round {k + 1}: the director gave no directions ({f.error or 'empty reply'}); "
                              "explorers use the default angles")
        return (got + fallback)[:explorers]

    def fixed_targets(self) -> list[dict]:
        """Mandatory targets from the input: they always get a proof attempt and are searched like conjectures."""
        raw = self.cfg.get("targets") or []
        items = []
        for i, t in enumerate(raw):
            t = {"statement": t} if isinstance(t, str) else (t if isinstance(t, dict) else {})
            st = str(t.get("statement") or "").strip()
            if not st:
                continue
            items.append({"id": f"T{i + 1}", "round": 0, "title": str(t.get("title") or st[:80])[:200],
                          "statement": st[:20000], "kind": "existence" if t.get("kind") == "existence" else "universal",
                          "motivation": "mandatory target", "closest_known": "", "test_plan": str(t.get("test_plan") or ""),
                          "queries": [], "fixed": True, "lean_statement": str(t.get("lean_statement") or "")[:8000]})
        if not items:
            return []
        self.log(f"fixed targets: {len(items)}")
        records = experiments.run(self.d, items, self._req, float(self.cfg["search_seconds"]), self.log)
        for c in items:
            c["search"] = records[c["id"]]
            c["literature"] = self._search(c["statement"])
            self._register(c)
        self.items += items
        return items

    def round(self, k: int) -> bool:
        explorers = int(self.cfg["explorers"])
        room = int(self.budget * DISCOVERY_SHARE) - self.d.spawned - explorers
        count = min(int(self.cfg["conjectures_per_round"]), room // 2)     # a program and a search for each
        if count < 1:
            self.notes.append(f"round {k + 1} skipped: the discovery share of the subagent budget is used up")
            return False
        each = -(-count // explorers)
        hits = literature.digest(self.lit, int(self.cfg["literature_hits"]))
        directions = self.direct(k)
        ledger_text, targets_text = self._ledger_text(), self._targets_text()
        replies = self.d.gather([("explorer", self._req("explorer", prompts.explorer(
            self.cfg["topic"], self.cfg["background"], hits, self.record(), directions[i], each, ledger_text,
            targets_text), {"round": k, "index": i}), f"r{k}-{i}") for i in range(explorers)])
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
                old = self.ledger.find_similar(c["statement"]) if self.ledger is not None else None
                if old is not None:          # already studied in an earlier run: do not spend a search on it again
                    self.duplicates.append({"round": k + 1, "statement": c["statement"][:300], "ledger_id": old["id"]})
                    continue
                q = raw.get("queries")
                c.update(id=f"C{len(self.items) + len(new) + 1}", round=k + 1, title=c["title"][:200] or "untitled",
                         kind="existence" if raw.get("kind") == "existence" else "universal",
                         queries=[str(s) for s in q[:2]] if isinstance(q, list) else [])
                new.append(c)
        self.log(f"round {k + 1}: {len(new)} new conjectures"
                 + (f" ({sum(1 for x in self.duplicates if x['round'] == k + 1)} already in the ledger, skipped)"
                    if self.duplicates else ""))
        if not new:
            return True
        records = experiments.run(self.d, new, self._req, float(self.cfg["search_seconds"]), self.log)
        for c in new:
            c["search"] = records[c["id"]]
            self._register(c)
        self.items += new
        alive = [c for c in new if not refuted(c)]
        with ThreadPoolExecutor(4) as pool:
            for c, r in zip(alive, pool.map(lambda c: self._search(" ".join(c["queries"]) or c["statement"]), alive)):
                c["literature"] = r
        self.save()
        return True

    # ------------------------------------------------------------------------------------------ select
    def librarian(self, alive: list[dict]) -> None:
        """One lead call before selection: flag known results and near-duplicates (with names) early."""
        todo = [c for c in alive if not c.get("library")]
        if not todo or not self.cfg.get("librarian", True):
            return
        listing = [{"id": c["id"], "statement": c["statement"][:2000], "closest_known": c.get("closest_known", "")[:300],
                    "hits": literature.digest(c.get("literature") or {}, 4, 350)} for c in todo]
        f = self.d.call("librarian", self._req("librarian", prompts.librarian(self.cfg["topic"], listing),
                                               {"ids": [c["id"] for c in todo], "titles": [c["title"] for c in todo]}))
        checks = self._data(f).get("checks")
        by_id = {c["id"]: c for c in todo}
        for r in checks if isinstance(checks, list) else []:
            c = by_id.get(str(r.get("id"))) if isinstance(r, dict) else None
            if c is None:
                continue
            status = r.get("status") if r.get("status") in ("known", "near_duplicate", "no_match_found") else "no_match_found"
            c["library"] = {"status": status, "references": [str(x)[:200] for x in r.get("references") or []][:5],
                            "note": str(r.get("note") or "")[:600]}
            if status != "no_match_found" and not c.get("fixed"):
                c["novelty"] = status
                self._to_ledger(c, "known", f"librarian: {status}: {c['library']['note'][:200]}",
                                novelty=status, references=c["library"]["references"])

    def select(self) -> list[dict]:
        alive = [c for c in self.items if not refuted(c) and not c.get("fixed")]
        if not alive or int(self.cfg["research_targets"]) < 1:
            return []
        self.librarian(alive)
        alive = [c for c in alive if c.get("novelty") not in NOT_NEW]
        if not alive:
            self.notes.append("the librarian judged every surviving conjecture known or a near-duplicate")
            return []
        listing = [{"id": c["id"], "statement": c["statement"][:2500], "kind": c["kind"], "motivation": c["motivation"][:500],
                    "search": experiments.evidence(c["search"]), "librarian": c.get("library") or {},
                    "hits": literature.digest(c.get("literature") or {}, 4, 350)} for c in alive]
        f = self.d.call("selector", self._req("selector", prompts.selector(
            self.cfg["topic"], listing, self.lean.prelude if self.lean else []), {"ids": [c["id"] for c in alive]}))
        by_id, ranked = {c["id"]: c for c in alive}, []
        ranking = self._data(f).get("ranking")
        for r in ranking if isinstance(ranking, list) else []:
            c = by_id.pop(str(r.get("id")), None) if isinstance(r, dict) else None
            if c:
                c.update({k: r.get(k) for k in ("novelty", "related", "interest", "formalizable", "reason",
                                                "constructive", "provable")})
                ranked.append(c)
        if not ranked:
            self.notes.append(f"the selector gave no ranking ({f.error or 'unparseable reply'}); conjectures that passed "
                              "a search go first")
            ranked = sorted(alive, key=lambda c: c["search"]["verdict"] not in ("none", "hit"))
        # two-way selection: how much it moves the original question counts twice as much as how provable it is
        ranked.sort(key=lambda c: -(2 * _num(c.get("constructive"), 3) + _num(c.get("provable"), 3)
                                    + 0.5 * _num(c.get("interest"), 3)))
        for c in ranked:
            if c.get("constructive") is not None:
                self._to_ledger(c, "conjecture", "", relevance=_num(c.get("constructive"), 0),
                                novelty=c.get("novelty"))
        self.save()
        return [c for c in ranked if c.get("novelty") not in NOT_NEW][:int(self.cfg["research_targets"])]

    # ----------------------------------------------------------------------------------- worker pool
    def implement(self, targets: list[dict]) -> None:
        """Implementers: run the algorithm of each target on synthetic data before the proof is written."""
        if int(self.cfg.get("implementers", 1)) < 1 or not targets or self.stop(0.7):
            return
        items = [{"id": c["id"], "title": c["title"], "statement": claim(c), "evidence": experiments.evidence(c["search"])}
                 for c in targets]
        recs = experiments.implement(self.d, items, self._req, self.cfg["topic"],
                                     float(self.cfg.get("implement_seconds") or self.cfg["search_seconds"]), self.log)
        for c in targets:
            r = recs[c["id"]]
            c["numerics"] = r
            if r.get("verdict") in ("ok", "contradicts"):
                self._to_ledger(c, "conjecture", "", evidence={
                    "numerics": {"verdict": r["verdict"], "summary": experiments.numerics_evidence(r)[:1500]}})
            if r.get("verdict") == "contradicts" and self.ledger is not None and c.get("ledger_id"):
                self.ledger.flag(c["ledger_id"], "numerics", experiments.numerics_evidence(r)[:600])
        self.save()

    def refute(self, targets: list[dict]) -> None:
        """Refuters: adversarial searches against every universal claim whose proof was accepted. A hit means the
        proof is wrong (or the program misreads the claim): the claim is not promoted and the ledger says why."""
        k = int(self.cfg.get("refuters", 2))
        todo = [c for c in targets if (c.get("informal") or {}).get("accepted") and c["kind"] == "universal"
                and c["informal"]["status"] in ("proof", "partial")]
        if k < 1 or not todo or self.stop(0.9):
            return
        items = []
        for c in todo:
            for j in range(k):
                items.append({"id": f"{c['id']}-x{j}", "title": c["title"], "statement": claim(c), "kind": "universal",
                              "test_plan": c.get("test_plan") or "",
                              "lens": prompts.REFUTER_LENSES[j % len(prompts.REFUTER_LENSES)]})
        recs = experiments.run(self.d, items, self._req, float(self.cfg["search_seconds"]), self.log, role="refuter")
        for c in todo:
            mine = [recs[f"{c['id']}-x{j}"] for j in range(k)]
            hits = [r for r in mine if r["verdict"] == "hit"]
            ran = [r for r in mine if r["verdict"] not in ("untested", "error")]
            c["refuters"] = {"searches": len(ran), "hits": [r.get("hit") for r in hits],
                             "verdicts": [r["verdict"] for r in mine]}
            self.refutation["claims"] += 1
            self.refutation["searches"] += len(ran)
            if hits:
                self.refutation["refuted"] += 1
                c["informal"]["accepted"] = False
                c["informal"]["refuted_by_search"] = hits[0].get("hit")
                self.log(f"  REFUTED after proof: {c['id']} ({hits[0].get('hit')})")
                if self.ledger is not None and c.get("ledger_id"):
                    self.ledger.flag(c["ledger_id"], "refuted_after_proof",
                                     f"an adversarial search found an exact counterexample: {str(hits[0].get('hit'))[:500]}")
                    self.ledger.reopen(c["ledger_id"], "refuted", "counterexample to a referee-accepted proof")
        self.save()

    # ------------------------------------------------------------------------------------------ proofs
    def informal(self, targets: list[dict]) -> None:
        """Mathematician -> referee -> line-by-line analyst; objections from either go back as a revision."""
        todo = targets
        for attempt in range(1 + int(self.cfg["proof_revisions"])):
            if not todo or self.stop(0.8):
                return
            calls = []
            for c in todo:
                old = c.get("informal") or {}
                objections = {"referee": old.get("referee"), "analyst": old.get("analysis")} if old else {}
                ev = experiments.evidence(c["search"])
                if c.get("numerics"):
                    ev += " " + experiments.numerics_evidence(c["numerics"])
                calls.append(("mathematician", self._req("mathematician", prompts.mathematician(
                    c["statement"], self.cfg["background"], ev,
                    literature.digest(c.get("literature") or {}), old.get("proof", ""),
                    json.dumps(objections, ensure_ascii=False)[:8000])), f"{c['id']}-{attempt}"))
            written = []
            for c, f in zip(todo, self.d.gather(calls)):
                data = self._data(f)
                if data.get("status") in ("proof", "disproof", "partial") and str(data.get("proof") or "").strip():
                    c["informal"] = {"status": data["status"], "proof": str(data["proof"])[:40000], "accepted": False,
                                     "analysed": False, "proved_statement": str(data.get("proved_statement") or "")[:6000],
                                     "referee": None, "analysis": None, "revision": attempt}
                    written.append(c)
                    # a disproof is not progress towards a proof: it only moves the result once it is accepted
                    self._to_ledger(c, "conjecture" if data["status"] == "disproof" else "informal_proof",
                                    f"{data['status']} written (revision {attempt})")
                elif not c.get("informal"):
                    c["informal"] = {"status": "stuck", "proof": "", "accepted": False, "referee": None,
                                     "error": f.error or str(data.get("proof") or "")[:500]}
            reviews = self.d.gather([("referee", self._req("referee", prompts.referee(
                claim(c), c["informal"]["status"], c["informal"]["proof"])), f"{c['id']}-{attempt}") for c in written])
            passed = []
            for c, f in zip(written, reviews):
                data = self._data(f)
                c["informal"].update(referee=data or {"error": f.error or "unparseable reply"})
                if data.get("accept") is True:
                    passed.append(c)
                    if c["informal"]["status"] != "disproof":
                        self._to_ledger(c, "referee_accepted", str(data.get("summary") or "")[:300])
            analyses = self.d.gather([("analyst", self._req("analyst", prompts.analyst(
                claim(c), c["informal"]["proof"], str(c["informal"]["referee"].get("summary") or "")),
                {"title": c["title"], "attempt": attempt}), f"{c['id']}-{attempt}") for c in passed]) \
                if self.cfg.get("analyst", True) else [None] * len(passed)
            for c, f in zip(passed, analyses):
                data = self._data(f) if f is not None else {"ok": True, "summary": "analyst off"}
                ok = data.get("ok") is True
                c["informal"].update(analysis=data or {"error": f.error or "unparseable reply"}, analysed=ok, accepted=ok)
                if ok and c["informal"]["status"] == "disproof":
                    self._to_ledger(c, "disproved", "informal disproof accepted by the referee and the analyst: "
                                    + str(data.get("summary") or "")[:250],
                                    informal={"status": "disproof", "proof": c["informal"]["proof"], "analysis": data})
                elif ok:
                    self._to_ledger(c, "analysis_checked", str(data.get("summary") or "")[:300],
                                    informal={"status": c["informal"]["status"], "proof": c["informal"]["proof"],
                                              "proved_statement": c["informal"]["proved_statement"],
                                              "referee": c["informal"]["referee"], "analysis": data})
            for c in written:
                self.log(f"  informal {c['informal']['status']} of {c['id']}: "
                         + ("accepted by the referee and the analyst" if c["informal"]["accepted"] else
                            "referee accepted, analyst found problems" if c in passed else "not accepted"))
            todo = [c for c in written if not c["informal"]["accepted"]]
            self.save()

    def promote(self, targets: list[dict]) -> None:
        """The promotion gate: only results that would go in a paper enter the verification queue."""
        need = float(self.cfg.get("promote_min_relevance", 3))
        for c in targets:
            i = c.get("informal") or {}
            numeric_ok = (c["search"]["verdict"] == "none" or (c["kind"] == "existence" and c["search"]["verdict"] == "hit")
                          or (c.get("numerics") or {}).get("verdict") == "ok")
            reasons = []
            if not i.get("accepted"):
                reasons.append("no proof accepted by both referee and analyst")
            if i.get("refuted_by_search"):
                reasons.append("refuted by an adversarial search")
            if i.get("status") == "disproof":
                reasons.append("the claim was disproved informally")
            if not numeric_ok and not c.get("fixed"):
                reasons.append("no numerical evidence (the search was inconclusive and nothing was implemented)")
            if (c.get("numerics") or {}).get("verdict") == "contradicts":
                reasons.append("the implementation contradicts it")
            if c.get("novelty") in NOT_NEW and not c.get("fixed"):
                reasons.append(f"novelty: {c.get('novelty')}")
            if not c.get("fixed") and _num(c.get("constructive"), need) < need:
                reasons.append(f"relevance {c.get('constructive')} below {need:g}")
            c["promotion"] = {"promoted": not reasons, "reasons": reasons}
            if not reasons:
                self.promoted.append(c["id"])
                self._to_ledger(c, "analysis_checked", "promoted to the verification queue", promoted=True,
                                priority=100 if c.get("fixed") else int(10 * _num(c.get("constructive"), 3)
                                                                         + _num(c.get("provable"), 3)),
                                relevance=_num(c.get("constructive"), 3), claim=claim(c))
                self.log(f"  promoted {c['id']} to the verification queue" +
                         (f" as {c['ledger_id']}" if c.get("ledger_id") else ""))
            else:
                self.log(f"  not promoted {c['id']}: {'; '.join(reasons)}")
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
        fixed = self.fixed_targets()
        rounds = int(self.cfg["research_rounds"])
        for k in range(rounds):
            if self.stop(DISCOVERY_SHARE) or not self.round(k):
                break
            self.progress(0.05 + 0.5 * (k + 1) / rounds)
        chosen = [] if self.stop() else self.select()
        targets = fixed + chosen
        self.implement(targets)
        self.informal(targets)
        self.refute(targets)
        self.progress(0.7)
        mode = self.cfg.get("verification", "queue")
        if mode == "inline":
            self.formal(targets)
        elif mode == "queue":
            if self.ledger is None:
                self.notes.append("verification queue requested but no ledger is open: nothing was queued")
            else:
                self.promote(targets)
        self.d.cancel_all()
        self.save()
        (self.out / "subagents.jsonl").write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in self.d.events),
                                                  encoding="utf-8")
        ev = [e for e in self.d.events if "role" in e and "event" not in e]
        tested = [c for c in self.items if c["search"]["verdict"] not in ("untested", "error")]
        rate = self.refutation["refuted"] / self.refutation["claims"] if self.refutation["claims"] else None
        if self.ledger is not None:
            self.ledger.record_run({"mode": "research", "label": self.cfg.get("run_label"), "conjectures": len(self.items),
                                    "promoted": [self.items_by_id(i).get("ledger_id") for i in self.promoted],
                                    "refutation": self.refutation, "duplicates_skipped": len(self.duplicates)})
        return {"mode": "research", "status": "completed" if tested else "incomplete", "topic": self.cfg["topic"],
                "claim_type": "see conjectures", "conjectures": self.items, "targets": [c["id"] for c in targets],
                "fixed_targets": [c["id"] for c in fixed], "verification": mode,
                "promoted": [{"id": i, "ledger_id": self.items_by_id(i).get("ledger_id")} for i in self.promoted],
                "directions": self.directions, "duplicates_skipped": self.duplicates,
                "refutation": {**self.refutation, "rate": rate},
                "ledger": {"study": self.ledger.study, "path": str(self.ledger.path), "durable": self.ledger.durable}
                if self.ledger is not None else None,
                "literature": self.lit, "notes": self.notes, "self_test": self.self_test,
                "seconds": round(self.elapsed(), 1),
                "subagents": {"spawned": self.d.spawned, "failed": sum(1 for e in ev if e.get("error")),
                              "tokens": sum(int(e.get("tokens") or 0) for e in ev),
                              "cost_usd": round(sum(float(e.get("cost_usd") or 0) for e in ev), 4),
                              "by_role": {role: sum(1 for e in ev if e["role"] == role) for role in
                                          sorted({e["role"] for e in ev})},
                              "models": self.d.model_summary()}}

    def items_by_id(self, cid: str) -> dict:
        return next((c for c in self.items if c["id"] == cid), {})


def refuted(c: dict) -> bool:
    return c["kind"] == "universal" and c["search"]["verdict"] == "hit"


def claim(c: dict) -> str:
    """What the informal proof is about: the conjecture, or the weaker statement a partial result proves."""
    i = c.get("informal") or {}
    return i["proved_statement"] if i.get("status") == "partial" and i.get("proved_statement") else c["statement"]


def _num(v, default: float) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return float(default)


def outcome(c: dict) -> str:
    formal, informal, verdict = c.get("formal") or {}, c.get("informal") or {}, c["search"]["verdict"]
    if informal.get("refuted_by_search"):
        return "refuted"
    partial = "partial_" if informal.get("status") == "partial" else ""
    if formal.get("status") in ("proved", "disproved"):
        critic = formal.get("critic") or {}
        if formal.get("vacuous_hypotheses") or critic.get("vacuous") or critic.get("faithful") is False:
            return "lean_statement_doubtful"        # Lean accepted a proof, but maybe not of this conjecture
        return partial + ("kernel_verified" if formal["status"] == "proved" else "kernel_disproved")
    if informal.get("accepted"):
        return partial + ("informal_disproof" if informal["status"] == "disproof" else "informal_proof")
    if c.get("novelty") in NOT_NEW:
        return "known"
    exists = c["kind"] == "existence"
    return {"hit": "constructed" if exists else "refuted",
            "suspect": "suspected_witness" if exists else "suspected_counterexample",
            "none": "no_witness_found" if exists else "survived_search"}.get(verdict, "untested")
