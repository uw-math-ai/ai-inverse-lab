"""Verify mode: the Lean backend. Works through the study ledger's queue of promoted results, across jobs.

Discovery runs put results that passed the promotion gate into the ledger (lps/ledger.py). This worker:

1. **Statement audit** (results not yet frozen): two or more independent formalizations of the informal claim,
   each elaborated and checked for vacuous hypotheses; then an attempt to prove the two equivalent (``A ↔ B``).
   The audited statements wait for a person: ``approve: [{"id", "sha256"}]`` freezes one (``auto_freeze``
   does it without a person and marks the result unsigned; meant for tests). A target given with a
   ``lean_statement`` counts as human-signed and is frozen at once.
2. **Proofs by lemma, not by run** (frozen results): the blueprint (lemma DAG) and every lemma's state, attempts,
   last failures and escalation level are saved in the ledger after every change, so the next job resumes where
   this one stopped. Results get time slices in priority order; a lemma stays open until it is proved,
   disproved or escalated to a person. Proved lemmas go into the study's library and are reused by later
   blueprints (a planned lemma whose statement hash is in the library is closed at once).
3. **Escalation per lemma**: automation ladder -> provers (``split_after`` attempts) -> decomposition into smaller
   lemmas -> the strong model (role ``prover_strong``, lead chain) -> flagged for a person. Every failure is
   classified as Lean engineering or maths; a maths-heavy history tells the provers to test whether the lemma is
   false, and a disproved lemma flags the informal proof in the ledger.
4. **Final gate**: the kernel gate of pipeline.py (clean file, no sorry, axioms within the allowlist, no proof
   search left in the file) plus: the statement's hash must equal the approved hash.
"""
from __future__ import annotations

import json
import re
import time
from collections import Counter
from pathlib import Path

from . import gate, mathsearch, prompts
from .llm import extract_json
from .pipeline import AUTOMATION, VACUITY, Cand, FatalError, Node, Pipeline
from .statement import Statement, StatementError, from_parts, parse_statement, safe_lemma_name

EQUIV = ["by exact Iff.rfl", "by constructor <;> intro h <;> exact h", "by simp", "by tauto", "by aesop",
         "by constructor <;> intro h <;> intros <;> simp_all", "by simp only [ge_iff_le, gt_iff_lt]",
         "by constructor <;> intro h <;> intros <;> omega", "by constructor <;> intro h <;> intros <;> linarith"]
# Lean 4.36 says "Unknown identifier `Even`"; older versions "unknown identifier 'Even'"
UNKNOWN = re.compile(r"unknown (?:identifier|constant)\s+[`'‘]([^`'’\s]+)[`'’]", re.I)
MAX_LIBRARY_NODES = 40


def _name_for(rid: str) -> str:
    return f"result_{rid}"


# ------------------------------------------------------------------------------------------------- one result
class LedgerPipeline(Pipeline):
    """The proof loop of pipeline.py for one frozen ledger result, with persistence and per-node escalation."""

    def __init__(self, cfg: dict, out: Path, lean, dispatcher, ledger, entry: dict, log=print, handoff=None):
        lean_stmt = (entry.get("lean") or {}).get("statement") or {}
        name = lean_stmt.get("name") or _name_for(entry["id"])
        header = Statement(name, lean_stmt.get("binders") or "", lean_stmt.get("conclusion") or "").header()
        informal = (entry.get("informal") or {}).get("proof") or ""
        cfg = {**cfg, "lean_statement": header,
               "lean_statement_parts": {"name": name, "binders": lean_stmt.get("binders") or "",
                                        "conclusion": lean_stmt.get("conclusion") or ""},
               "problem": entry.get("claim") or entry["statement"],
               "informal_proof": informal, "counterexample_search": False, "literature": False,
               "max_attempts_per_node": int(cfg.get("split_after", 3)), "theorem_name": name}
        super().__init__(cfg, out, lean, dispatcher, log=log, handoff=handoff)
        self.ledger, self.rid, self.entry = ledger, entry["id"], entry
        self.approved_sha = (entry.get("lean") or {}).get("approved_sha") or lean_stmt.get("sha256")
        self.max_depth = int(cfg.get("max_decompose_depth", 2))
        self.child_gotcha: dict[str, str] = {}
        self.unknown: Counter = Counter()
        self.slice_log: list[str] = []
        self.changed = False                # whether this slice proved, disproved, split or escalated anything

    # ------------------------------------------------------------------------------------- persistence
    def _node_dict(self, n: Node) -> dict:
        return {"name": n.name, "kind": n.kind, "binders": n.stmt.binders, "conclusion": n.stmt.conclusion,
                "sha256": n.stmt.sha256(), "deps": n.deps, "hint": n.hint,
                "status": "open" if n.status == "parked" else n.status, "proof": n.proof, "disproof": n.disproof,
                "closed_by": n.closed_by, "uses": n.uses, "level": n.level, "depth": n.depth, "plan": n.plan,
                "attempts": n.attempts if n.status not in ("parked",) else 0, "total_attempts": n.total_attempts,
                "failures": n.failures[-3:]}

    def progress_counts(self) -> dict:
        lemmas = [n for n in self.lemma_nodes() if n.closed_by != "library" or n.name in self._used(self.main.uses)]
        need = [self.nodes[x] for x in self._used(self.main.uses)] if self.main.status == "proved" else lemmas
        nodes = need + [self.main]
        return {"proved": sum(1 for n in nodes if n.status == "proved"), "total": len(nodes),
                "escalated": [n.name for n in self.nodes.values() if n.status == "escalated"],
                "disproved": [n.name for n in self.nodes.values() if n.status == "disproved"]}

    def persist(self, note: str = "") -> None:
        blueprint = {"informal": self.informal, "plans": self.plans,
                     "order": [n for n in self.order if self.nodes[n].closed_by != "library"],
                     "nodes": [self._node_dict(n) for n in self.nodes.values() if n.closed_by != "library"],
                     "main": self.main.name, "updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        prog = self.progress_counts()
        state = "kernel_verified" if self.result.get("final_ok") and self.result.get("status") == "proved" else \
            "disproved" if self.result.get("final_ok") else "lemmas_in_progress"
        self.ledger.advance(self.rid, state, note or f"{prog['proved']}/{prog['total']} proved",
                            lean={"blueprint": blueprint, "progress": prog})

    def restore(self) -> bool:
        bp = (self.entry.get("lean") or {}).get("blueprint") or {}
        if not bp.get("nodes"):
            return False
        self.informal = bp.get("informal") or self.informal
        self.plans = int(bp.get("plans") or 1)
        self.nodes[self.main.name] = self.main
        for d in bp["nodes"]:
            try:
                stmt = from_parts(d["name"], d.get("binders"), d["conclusion"])
            except (StatementError, KeyError):
                continue
            if d.get("kind") == "main":
                n = self.main
                if stmt.sha256() != n.stmt.sha256():
                    continue                    # a blueprint of another statement: ignore its main node
            else:
                n = Node(d["name"], stmt, "lemma")
                self.nodes[n.name] = n
                self.taken_names.add(n.name)
            n.deps, n.hint, n.uses = list(d.get("deps") or []), d.get("hint") or "", list(d.get("uses") or [])
            n.status = d.get("status") or "open"
            n.proof, n.disproof, n.closed_by = d.get("proof"), d.get("disproof"), d.get("closed_by")
            n.level, n.depth, n.plan = int(d.get("level") or 0), int(d.get("depth") or 0), int(d.get("plan") or 0)
            n.attempts = 0 if n.status == "open" else int(d.get("attempts") or 0)     # a new job: fresh attempt caps
            n.total_attempts = int(d.get("total_attempts") or 0)
            n.failures = list(d.get("failures") or [])
        for name in bp.get("order") or []:
            if name in self.nodes and name not in self.order and self.nodes[name].kind == "lemma":
                self.order.append(name)
        if self.rid in (self.cfg.get("reopen") or []):
            # a person asked for it, usually after a harness bug escalated nodes whose proofs were never judged
            back = [n for n in self.nodes.values() if n.status == "escalated"]
            for n in back:
                n.status, n.level, n.attempts = "open", 0, 0
            if back:
                self.log(f"{self.rid}: reopened {len(back)} escalated node(s) (input reopen)")
        m = self.main
        last = m.failures[-1] if m.failures else {}
        # only when that refusal is the latest failure: once the retry has failed, the node keeps its state
        if ("proof search left" in str(last.get("error") or "") and last.get("proof")
                and m.status in ("open", "escalated")):
            # the final gate refused this main proof only for a search left in the file, which now comes from
            # an `exact?` fallback in a lemma that normalize_proof drops: check the proof again
            m.status, m.level = "open", 0
            self.pending.append(Cand(m, "prove", last["proof"], "gate-retry", self.available_lemmas(m)))
            self.log(f"{self.rid}: main proof refused only for a proof search; checking it again")
        own = [n for n in self.lemma_nodes() if n.closed_by != "library"]
        self.log(f"{self.rid}: resumed blueprint with {len(own)} lemmas "
                 f"({sum(1 for n in own if n.status == 'proved')} proved"
                 + (f", main {self.main.status}" if self.main.status != "open" else "") + ")")
        return True

    def add_library(self) -> None:
        """Proved library lemmas of the study become proved nodes (cited by name, included in the final file when
        used)."""
        lib = self.ledger.proved_lemmas()[:MAX_LIBRARY_NODES]
        for e in lib:
            if e["name"] in self.nodes:
                continue
            try:
                stmt = from_parts(e["name"], e.get("binders"), e["conclusion"])
            except StatementError:
                continue
            n = Node(e["name"], stmt, "lemma", list(e.get("deps") or []), status="proved", proof=e["proof"],
                     closed_by="library", uses=[d for d in e.get("deps") or [] if d in self.nodes or
                                                any(x["name"] == d for x in lib)])
            self.nodes[n.name] = n
            self.order.append(n.name)
            self.taken_names.add(n.name)

    def reuse_library(self, nodes: list[Node]) -> None:
        """Close planned lemmas whose exact statement is already proved in the library."""
        by_sha = {e["sha256"]: e for e in self.ledger.proved_lemmas()}
        for n in nodes:
            e = by_sha.get(n.stmt.sha256())
            if e and n.status == "open" and e["name"] in self.nodes and e["name"] != n.name:
                n.status, n.proof, n.closed_by, n.uses = "proved", f"by\n  exact {e['name']}", "library", [e["name"]]
                n.deps = list(dict.fromkeys(n.deps + [e["name"]]))
                self.log(f"  {n.name}: reused library lemma {e['name']}")

    # ---------------------------------------------------------------------------------------- hooks
    def freeze_statement(self) -> None:
        super().freeze_statement()
        lean = self.entry.get("lean") or {}
        self.statement_source = f"approved ({lean.get('approved_by') or 'human'}, hash {str(self.approved_sha)[:12]})"
        if self.approved_sha and self.main.stmt.sha256() != self.approved_sha:
            raise FatalError(f"{self.rid}: the statement to prove does not match the approved hash")

    def plan(self, failures: str = "") -> None:
        before = set(self.nodes)
        super().plan(failures)
        new = [n for name, n in self.nodes.items() if name not in before and n.kind == "lemma"]
        self.reuse_library(new)
        self.changed = True

    def gate_checks(self, body: str, verdict: str) -> list[str]:
        out = super().gate_checks(body, verdict)
        if self.approved_sha and self.main.stmt.sha256() != self.approved_sha:
            out.append("the statement's hash does not match the approved statement")
        return out

    def on_reply(self, n: Node, f, data: dict) -> None:
        g = data.get("gotcha") or data.get("lean_gotcha")
        if isinstance(g, str) and g.strip():
            self.child_gotcha[f.child_id] = g.strip()

    def apply(self, c: Cand) -> None:
        super().apply(c)
        if c.verdict == "rejected" and c.source != "automation":
            for name in set(UNKNOWN.findall(c.error or "")):
                self.unknown[name] += 1
                if self.unknown[name] == 2:
                    self.ledger.add_gotcha(f"`{name}` does not exist at this Mathlib commit (unknown in failed proofs "
                                           "of this study); search for its current name.", f"{self.rid} {c.node.name}")

    def on_closed(self, n: Node, c: Cand) -> None:
        self.changed = True
        if c.source in self.child_gotcha:
            self.ledger.add_gotcha(self.child_gotcha.pop(c.source), f"{self.rid} {n.name} (prover note)")
        if n.kind == "lemma" and n.status == "proved" and n.closed_by != "library":
            stored = self.ledger.record_lemma(n.name, n.stmt.binders, n.stmt.conclusion, n.stmt.sha256(), "proved",
                                              n.proof, n.uses, self.rid)
            self.log(f"  library: {n.name}" + (f" (stored as {stored})" if stored != n.name else ""))
        if n.kind == "lemma" and n.status == "disproved":
            self.ledger.record_lemma(n.name, n.stmt.binders, n.stmt.conclusion, n.stmt.sha256(), "disproved",
                                     n.disproof, [], self.rid)
            self.ledger.flag(self.rid, "informal_flagged",
                             f"blueprint lemma {n.name} is FALSE (Lean proved its negation): the step of the informal "
                             f"proof behind it needs repair. Lemma: {n.stmt.header(n.name)[:600]}")
        self.persist(f"{n.name} {n.status}")

    def extra_prompt(self, n: Node) -> str:
        parts = []
        gotchas = self.ledger.gotchas()[-15:]
        if gotchas:
            parts.append("Lean gotchas learned in this study:\n" + "\n".join(f"- {g}" for g in gotchas))
        names = sorted({x for f in n.failures for x in UNKNOWN.findall(f.get("error") or "")})[:3]
        if names and self.cfg.get("mathlib_search", True):
            found = []
            for name in names:
                hits = mathsearch.search(name.split(".")[-1])
                if hits:
                    found.append(f"- for `{name}` (unknown): " + "; ".join(f"`{h['name']}` : {h['type'][:160]}"
                                                                         for h in hits[:4]))
            if found:
                parts.append("Mathlib names that exist (Loogle search):\n" + "\n".join(found))
        cls = Counter(f.get("class") for f in n.failures)
        if cls["maths"] >= 2 and cls["maths"] > cls["engineering"]:
            parts.append("Failure analysis: most attempts left goals Lean could not close. The lemma may be FALSE as "
                         "stated: test it on small instances first, and if it is false, give a disproof.")
        elif cls["engineering"] >= 2:
            parts.append("Failure analysis: the failures are Lean engineering problems (names, coercions, instances), "
                         "not the mathematics. Fix the API usage; use only names you are sure exist.")
        parts.append('If you learned a Lean pitfall worth recording for later provers, add "gotcha": "one line" to '
                     "your JSON.")
        return "\n\n" + "\n\n".join(parts) + "\n"

    def prover_role(self, n: Node) -> str:
        return "prover_strong" if n.level >= 2 else "prover"

    # ------------------------------------------------------------------------------------- escalation
    def decompose(self, n: Node) -> bool:
        avail = [self.nodes[x].stmt.header(x) for x in self.available_lemmas(n)]
        prompt = prompts.decomposer(n.stmt.header(n.name), avail, self.informal, n.failures[-3:], self.context,
                                    self.extra_prompt(n))
        f = self.d.call("decomposer", self._req("decomposer", prompt, {"node": n.name}), n.name[-20:])
        data = extract_json((f.response or {}).get("text") or "") if f.ok else None
        data = data if isinstance(data, dict) else {}
        if data.get("false_because"):
            n.hint = (f"The decomposer thinks this lemma is false: {str(data['false_because'])[:600]}. Check it and "
                      f"give a disproof if so. " + n.hint)[:1500]
            self.ledger.flag(self.rid, "maths", f"{n.name} may be false: {str(data['false_because'])[:400]}")
        subs: list[Node] = []
        rename = {}
        for i, item in enumerate(data.get("lemmas") or []):
            if not isinstance(item, dict) or len(subs) >= 4:
                continue
            raw = str(item.get("name") or f"{n.name}_part{i}")
            name = safe_lemma_name(raw, i, self.taken_names)
            rename[raw] = name
            try:
                stmt = from_parts(name, item.get("binders"), str(item.get("conclusion") or ""))
            except StatementError:
                continue
            if gate.scan_statement(stmt.binders + "\n" + stmt.conclusion):
                continue
            subs.append(Node(name, stmt, "lemma", list(n.deps), str(item.get("hint") or "")[:1500], plan=self.plans,
                             depth=n.depth + 1))
        if subs and self.lean is not None:
            checks = [Cand(s, "stmt", "", "decomposer") for s in subs]
            self.check(checks, with_lemmas=False)
            subs = [s for s, c in zip(subs, checks) if c.verdict == "accepted"]
        if not subs:
            self.log(f"  {n.name}: decomposition gave no usable lemmas ({f.error or 'empty'})")
            return False
        at = self.order.index(n.name) if n.name in self.order else len(self.order)
        for k, s in enumerate(subs):
            self.nodes[s.name] = s
            self.order.insert(at + k, s.name)
        n.deps = list(dict.fromkeys(n.deps + [s.name for s in subs]))
        proof = data.get("proof")
        if isinstance(proof, str) and proof.strip():
            self.pending.append(Cand(n, "prove", self._rename(proof, rename), f"decomposer-{n.name}",
                                     self.available_lemmas(n)))
        self.log(f"  {n.name}: split into {', '.join(s.name for s in subs)}")
        self.automation(subs)
        return True

    def when_stuck(self, open_needed: list[Node], replans: int, unparks: int) -> tuple[bool, int, int]:
        """Escalate every stuck node one step: decompose (lemmas) or replan (main), then the strong model, then a
        person. Unlike a time-boxed run nothing is unparked for its own sake: a node's history stays."""
        progressed = False
        for n in open_needed:
            if self.out_of_time() or self.d.exhausted():
                break
            n.status, n.attempts = "open", 0
            if n.level == 0:
                n.level = 1
                if n.kind == "lemma" and n.depth < self.max_depth and self.decompose(n):
                    progressed = True
                elif n.kind == "main" and replans > 0:
                    replans -= 1
                    digest = "\n".join(f"- {m.name}: stuck after {m.total_attempts} attempts; last error: "
                                       f"{(m.failures[-1]['error'] if m.failures else '')[:300]}" for m in open_needed)
                    self.plan(digest)
                    self.automation([m for m in self.lemma_nodes() if m.status == "open"])
                    progressed = True
                else:
                    n.level = 2
                    progressed = True
            elif n.level == 1:
                n.level = 2
                progressed = True
                self.log(f"  {n.name}: escalated to the strong model")
            else:
                n.status = "escalated"
                tried = "decomposition" if n.kind == "lemma" else "a new plan"
                self.ledger.flag(self.rid, "needs_human",
                                 f"{n.name} resisted automation, provers, {tried} and the strong model "
                                 f"({n.total_attempts} attempts; failures {dict(Counter(f.get('class') for f in n.failures))})")
                self.log(f"  {n.name}: ESCALATED to a person")
            self.changed = True
        self.persist("escalation")
        self.try_finalize()
        return (progressed and (bool(self.pending) or self.pick() is not None or bool(self.result.get("final_ok"))),
                replans, unparks)

    # -------------------------------------------------------------------------------------------- run
    def run(self) -> dict:
        try:
            self.result["self_test"] = self.self_test or self.setup_checks()
            self.freeze_statement()
            self.add_library()
            if not self.restore():
                self.plan()
                self.persist("blueprint written")
            if self.pending:
                self.flush_pending()
                self.try_finalize()
            self.prove_loop()
            if self.result.get("final_ok"):
                self.critique()
                self.ledger.save_file(self.rid, "final.lean", self.final_file)
                if self.result.get("status") == "proved":
                    self.ledger.record_lemma(self.main.name, self.main.stmt.binders, self.main.stmt.conclusion,
                                             self.main.stmt.sha256(), "proved", self.main.proof,
                                             self._used(self.main.uses), self.rid)
                crit = self.result.get("critic") or {}
                if crit.get("faithful") is False or crit.get("vacuous"):
                    self.ledger.flag(self.rid, "critic", str(crit.get("summary") or crit)[:600])
            else:
                self.result["status"] = "unproved"
        except FatalError as exc:
            self.result.update(status="error", error=str(exc)[:3000])
            self.log(f"{self.rid}: FATAL: {exc}")
        except Exception as exc:            # noqa: BLE001 - one bad result must not stop the queue
            import traceback
            self.result.update(status="error", error=f"internal error: {type(exc).__name__}: {str(exc)[:1000]}",
                               traceback=traceback.format_exc()[-3000:])
            self.log(f"{self.rid}: FATAL (internal): {type(exc).__name__}: {exc}")
        finally:
            self.records.close()
            if self.d is not None:
                self.d.cancel_all()
        if self.main is not None and self.result.get("status") != "error":
            self.persist("kernel gate passed" if self.result.get("final_ok") else "slice ended")
        return self.finish()


# ------------------------------------------------------------------------------------------------ the worker
class Verifier:
    def __init__(self, cfg: dict, out: Path, lean, dispatcher, ledger, log=print, progress=None, handoff=None):
        self.cfg, self.out, self.lean, self.d, self.ledger, self.log = cfg, Path(out), lean, dispatcher, ledger, log
        self.progress, self.handoff = progress or (lambda x: None), handoff or (lambda: False)
        self.t0 = time.time()
        self.notes: list[str] = []
        self.audits: dict[str, dict] = {}
        self.slices: list[dict] = []
        self.self_test: dict | None = None
        (self.out / "audit").mkdir(parents=True, exist_ok=True)
        self.aux = Pipeline({**cfg, "literature": False}, self.out / "audit", lean, dispatcher, log=log, handoff=handoff)

    def left(self) -> float:
        return float(self.cfg["time_budget_seconds"]) - (time.time() - self.t0)

    def stop(self) -> bool:
        if self.handoff():
            if "plan usage threshold reached (handoff)" not in self.notes:
                self.notes.append("plan usage threshold reached (handoff)")
            return True
        return self.left() < 60 or (self.d is not None and self.d.exhausted())

    # ------------------------------------------------------------------------------- human decisions
    def decisions(self) -> None:
        for a in self.cfg.get("approve") or []:
            try:
                self.notes.append(self.ledger.approve(str(a.get("id")), str(a.get("sha256")), "human (input approve)"))
            except Exception as exc:        # noqa: BLE001
                self.notes.append(f"approval {a} not applied: {exc}")
        for rid in self.cfg.get("confirm") or []:
            r = self.ledger.get(str(rid))
            if r and r["state"] == "kernel_verified":
                self.ledger.advance(r["id"], "human_confirmed", "confirmed by a person (input confirm)")
                self.notes.append(f"{rid}: human_confirmed")
            else:
                self.notes.append(f"{rid}: not confirmed (only a kernel_verified result can be)")

    # ----------------------------------------------------------------------------------- statements
    def _stmt_ok(self, stmts: list[Statement]) -> tuple[list[bool], list[bool], list[str]]:
        nodes = [Node(f"aud{i}", s, "main") for i, s in enumerate(stmts)]
        checks = [Cand(n, "stmt", "", "audit") for n in nodes]
        vac = [Cand(n, "vacuity", p, "audit-vacuity") for n in nodes for p in VACUITY]
        self.aux.check(checks + vac, with_lemmas=False)
        ok = [c.verdict == "accepted" for c in checks]
        vacuous = [any(v.verdict == "accepted" for v in vac if v.node is n) for n in nodes]
        return ok, vacuous, [c.error for c in checks]

    def freeze_given(self, entry: dict) -> None:
        """A target that came with a Lean statement is human-signed: elaborate it and freeze it."""
        raw = (entry.get("lean") or {}).get("given_statement") or ""
        try:
            s = parse_statement(raw, _name_for(entry["id"]))
        except StatementError as exc:
            self.ledger.flag(entry["id"], "statement", f"the given Lean statement does not parse: {exc}")
            return
        s = Statement(_name_for(entry["id"]), s.binders, s.conclusion)
        ok, vacuous, err = self._stmt_ok([s])
        if not ok[0]:
            self.ledger.flag(entry["id"], "statement", f"the given Lean statement does not elaborate: {err[0][:600]}")
            return
        if vacuous[0]:
            self.ledger.flag(entry["id"], "statement", "the given Lean statement has contradictory hypotheses")
        stmt = {"name": s.name, "binders": s.binders, "conclusion": s.conclusion, "sha256": s.sha256()}
        self.ledger.advance(entry["id"], "statement_frozen", "Lean statement given with the target (human-signed)",
                            lean={"statement": stmt, "approved_sha": s.sha256(),
                                  "approved_by": "human (lean_statement of the target)"})
        self.log(f"{entry['id']}: given statement frozen ({s.sha256()[:12]})")

    def audit(self, entry: dict) -> dict:
        """Independent formalizations, elaboration, vacuity, equivalence; the result waits for a person."""
        rid, k = entry["id"], max(2, int(self.cfg.get("audit_formalizers", 2)))
        claim = entry.get("claim") or entry["statement"]
        name = _name_for(rid)
        base = prompts.formalizer(claim, self.aux.context, "(not searched)") + (
            "\nYou are one of several formalizers working independently; your statement will be compared with "
            "theirs, so translate the claim itself, not a convenient variant.\n")
        found: list[tuple[int, Statement]] = []
        feedback = ""
        for rnd in range(1 + int(self.cfg.get("formalizer_repairs", 2))):
            if self.stop():
                break
            need = [i for i in range(k) if not any(j == i for j, _ in found)]
            replies = self.d.gather([("formalizer", self.aux._req("formalizer", base + feedback,
                                                                  {"index": i, "round": rnd, "theorem_name": name}),
                                      f"{rid}-a{rnd}-{i}") for i in need])
            tried: list[tuple[int, Statement]] = []
            for i, f in zip(need, replies):
                data = extract_json((f.response or {}).get("text") or "")
                for c in (data.get("candidates") if isinstance(data, dict) else None) or []:
                    try:
                        s = from_parts(name, c.get("binders"), c.get("conclusion") or "")
                    except (StatementError, AttributeError, TypeError):
                        continue
                    if not gate.scan_statement(s.binders + "\n" + s.conclusion):
                        tried.append((i, s))
                        break                               # each formalizer's first usable candidate
            if tried:
                ok, _, errs = self._stmt_ok([s for _, s in tried])
                found += [t for t, good in zip(tried, ok) if good]
                feedback = prompts.formalizer_repair("\n".join(f"- `{s.header()}`\n  Lean: {e[:600]}"
                                                               for (_, s), good, e in zip(tried, ok, errs) if not good))
            if len({j for j, _ in found}) >= k:
                break
        stmts = list(dict.fromkeys(s for _, s in found))[:3]
        rec: dict = {"candidates": [], "equivalence": "none", "t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        if not stmts:
            rec["error"] = "no formalization elaborates"
            self.ledger.flag(rid, "statement", "statement audit: no formalization elaborates")
            self.ledger.set_fields(rid, lean={"audit": rec})
            return rec
        _, vacuous, _ = self._stmt_ok(stmts)
        for s, vac in zip(stmts, vacuous):
            rec["candidates"].append({"name": name, "binders": s.binders, "conclusion": s.conclusion,
                                      "sha256": s.sha256(), "lean": s.header(), "vacuous": vac})
        distinct = {s.sha256() for s in stmts}
        if len(found) >= 2 and len(distinct) == 1:
            rec["equivalence"] = "identical"
        elif len(stmts) >= 2:
            rec["equivalence"] = self.equivalence(rid, stmts[0], stmts[1])
        else:
            rec["equivalence"] = "single formalization"
        if len(stmts) > 1:
            listing = [{"index": i, "lean": s.header()} for i, s in enumerate(stmts)]
            f = self.d.call("judge", self.aux._req("judge", prompts.judge(claim, listing)), f"{rid}-judge")
            judge = extract_json((f.response or {}).get("text") or "")
            rec["judge"] = judge if isinstance(judge, dict) else {"error": f.error}
            try:
                first = int(rec["judge"].get("choice", 0))
                rec["candidates"].insert(0, rec["candidates"].pop(first))
            except (ValueError, TypeError, IndexError, AttributeError):
                pass
        if rec["equivalence"] == "different":
            self.ledger.flag(rid, "statement", "two independent formalizations are NOT equivalent (Lean proved one "
                                               "does not imply the other): a person must choose")
        if any(c["vacuous"] for c in rec["candidates"]):
            self.ledger.flag(rid, "statement", "a formalization has contradictory hypotheses")
        self.ledger.set_fields(rid, lean={"audit": rec})
        self.log(f"{rid}: audited ({len(stmts)} statements, equivalence {rec['equivalence']}); approve with "
                 f"{{\"id\": \"{rid}\", \"sha256\": \"{rec['candidates'][0]['sha256']}\"}}")
        return rec

    def equivalence(self, rid: str, a: Statement, b: Statement) -> str:
        """'proved' if Lean proves (∀ A) ↔ (∀ B), 'different' if it proves the negation, else 'unknown'."""
        try:
            stmt = from_parts(f"equiv_{rid}", "", f"({a.prop()}) ↔ ({b.prop()})")
        except StatementError:
            return "unknown"
        n = Node(stmt.name, stmt, "main")
        cands = [Cand(n, "prove", p, "audit-automation") for p in EQUIV + AUTOMATION[2:8]]
        self.aux.check(cands, with_lemmas=False)
        if any(c.verdict == "accepted" for c in cands):
            return "proved"
        k = int(self.cfg.get("audit_equiv_provers", 2))
        if k < 1 or self.stop():
            return "unknown"
        replies = self.d.gather([("prover", self.aux._req("prover", prompts.prover(
            stmt.header(), [], "Two formalizations of the same claim; prove they are equivalent, or prove the "
            "negation as `disproof` if they differ.", "", [], self.aux.context, prompts.STRATEGIES[i % 5]),
            {"node": stmt.name, "attempt": i}), f"{rid}-eq{i}") for i in range(k)])
        more = []
        for f in replies:
            data = extract_json((f.response or {}).get("text") or "") if f.ok else None
            data = data if isinstance(data, dict) else {}
            more += [Cand(n, "prove", p, f.child_id) for p in (data.get("proofs") or [])[:3] if isinstance(p, str)]
            if isinstance(data.get("disproof"), str) and data["disproof"].strip():
                more.append(Cand(n, "disprove", data["disproof"], f.child_id))
        self.aux.check(more, with_lemmas=False)
        if any(c.verdict == "accepted" and c.kind == "disprove" for c in more):
            return "different"
        return "proved" if any(c.verdict == "accepted" for c in more) else "unknown"

    # -------------------------------------------------------------------------------------------- run
    def run(self) -> dict:
        status = "completed"
        try:
            self.decisions()
            if self.lean is None:
                raise FatalError("verify mode needs Lean (lean: auto, download, dataset or system)")
            self.self_test = self.aux.setup_checks()
            self.progress(0.1)
            for e in self.ledger.queue():
                if e["state"] in ("statement_frozen", "lemmas_in_progress"):
                    continue
                if (e.get("lean") or {}).get("given_statement"):
                    self.freeze_given(e)
                elif not (e.get("lean") or {}).get("audit", {}).get("candidates") and not self.stop():
                    self.audits[e["id"]] = self.audit(e)
                audit = (self.ledger.get(e["id"]).get("lean") or {}).get("audit") or {}
                if self.cfg.get("auto_freeze") and audit.get("candidates") and \
                        audit.get("equivalence") in ("proved", "identical", "single formalization") and \
                        not audit["candidates"][0]["vacuous"] and self.ledger.get(e["id"])["state"] != "statement_frozen":
                    self.notes.append(self.ledger.approve(e["id"], audit["candidates"][0]["sha256"],
                                                          "auto_freeze (unsigned: no person has read it)"))
            self.progress(0.2)
            self.prove()
        except FatalError as exc:
            status = "error"
            self.notes.append(str(exc))
            self.log(f"FATAL: {exc}")
        finally:
            if self.d is not None:
                self.d.cancel_all()
            self.aux.records.close()
        self.ledger.record_run({"mode": "verify", "label": self.cfg.get("run_label"), "slices": len(self.slices),
                                "seconds": round(time.time() - self.t0, 1)})
        return self.summary(status)

    def prove(self) -> None:
        """Time slices over the frozen results, best first, until time runs out or no slice changes anything."""
        sweep, ids_done = 0, set()
        while not self.stop():
            work = [e for e in self.ledger.queue() if e["state"] in ("statement_frozen", "lemmas_in_progress")
                    and e["id"] not in ids_done]
            if not work:
                break
            sweep += 1
            progressed = False
            for e in work:
                if self.stop():
                    break
                budget = min(float(self.cfg.get("verify_slice_seconds", 3600)), self.left() - 30)
                folder = self.out / e["id"] / f"slice{sweep}"
                folder.mkdir(parents=True, exist_ok=True)
                self.log(f"{e['id']}: slice {sweep} ({budget:.0f}s): {e['title'][:80]}")
                pipe = LedgerPipeline({**self.cfg, "time_budget_seconds": max(30, budget)}, folder, self.lean,
                                      self.d, self.ledger, self.ledger.get(e["id"]), log=self.log, handoff=self.handoff)
                pipe.self_test = self.self_test
                r = pipe.run()
                (folder / "result.json").write_text(json.dumps(r, ensure_ascii=False, indent=1, default=str),
                                                    encoding="utf-8")
                prog = pipe.progress_counts() if pipe.main is not None else {}
                self.slices.append({"id": e["id"], "sweep": sweep, "status": r.get("status"),
                                    "progress": prog, "seconds": r.get("seconds"), "error": r.get("error"),
                                    "spawned": (r.get("subagents") or {}).get("spawned")})
                progressed |= pipe.changed
                # escalated: it waits on a person, so it gets no new slice in this job
                waiting = pipe.main is not None and pipe.main.status == "escalated"
                if r.get("status") == "error" or r.get("final_ok") or not pipe.changed or waiting:
                    ids_done.add(e["id"])           # done, broken, or no progress: not again in this job
            if not progressed:
                break

    def summary(self, status: str) -> dict:
        data = self.ledger.reload()
        rows, pending = [], []
        for r in data["results"].values():
            lean = r.get("lean") or {}
            audit = lean.get("audit") or {}
            if r["state"] not in ("statement_frozen", "lemmas_in_progress", "kernel_verified", "human_confirmed") \
                    and audit.get("candidates"):
                pending.append({"id": r["id"], "title": r["title"], "equivalence": audit.get("equivalence"),
                                "candidates": [{"sha256": c["sha256"], "lean": c["lean"], "vacuous": c["vacuous"]}
                                               for c in audit["candidates"]]})
            rows.append({"id": r["id"], "title": r["title"], "state": r["state"], "progress": lean.get("progress"),
                         "flags": r.get("flags") or []})
        ev = [e for e in (self.d.events if self.d else []) if "role" in e and "event" not in e]
        return {"mode": "verify", "status": status, "claim_type": "see ledger", "study": self.ledger.study,
                "ledger": {"path": str(self.ledger.path), "durable": self.ledger.durable},
                "results": rows, "pending_approval": pending, "audits": self.audits, "slices": self.slices,
                "notes": self.notes, "self_test": self.self_test, "seconds": round(time.time() - self.t0, 1),
                "subagents": {"spawned": self.d.spawned if self.d else 0, "failed": sum(1 for e in ev if e.get("error")),
                              "by_role": {role: sum(1 for e in ev if e["role"] == role) for role in
                                          sorted({e["role"] for e in ev})},
                              "models": self.d.model_summary() if self.d else {}}}
