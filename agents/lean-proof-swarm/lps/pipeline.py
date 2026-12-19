"""The model-free scheduler: statement -> plan -> prove (rolling swarm) -> gate -> critique -> report.

The parent never trusts a child's claim: children return proof *text*, and the parent writes every
declaration header from the frozen statement, compiles candidates in batches with ``lean --json`` and
decides acceptance itself (no errors in the candidate's lines, no ``sorry``, axiom allowlist at the end).
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import experiments, gate, literature, prompts
from .lean_env import LeanEnv
from .llm import extract_json
from .statement import Statement, StatementError, from_parts, parse_statement, safe_lemma_name

NS = "LPSRun"
AUTOMATION = ["by rfl", "by decide", "by norm_num", "by simp", "by omega", "by linarith", "by positivity",
              "by ring", "by nlinarith", "by aesop", "by simp_all", "by exact?"]
VACUITY = ["by simp_all", "by omega", "by linarith", "by contradiction"]
TRY_THIS = re.compile(r"Try this:\s*(?:\[apply\]\s*)?(.+)", re.S)
SEARCH_TACTIC = re.compile(r"(?<![A-Za-z0-9_'])(exact|apply|rw|simp_all|aesop|hint)\?")
# Lean errors that point at Lean engineering (names, instances, coercions, syntax) rather than at the mathematics
ENGINEERING = re.compile(r"unknown (identifier|constant|namespace|tactic)|unknown declaration|failed to synthesize|"
                         r"invalid field|type mismatch|function expected|unexpected token|ambiguous|deprecated|"
                         r"application type mismatch|cannot find synthesization|invalid argument|elaboration function|"
                         r"expected type|does not have|not a structure|universe level|motive is not type correct", re.I)
MATHS = re.compile(r"unsolved goals|linarith failed|omega could not|nlinarith failed|positivity failed|"
                   r"decide failed|evaluates to false|norm_num failed|failed to prove|simp made no progress|"
                   r"aesop: failed|polyrith failed|is false|contradiction", re.I)


def classify_failure(error: str) -> str:
    """'engineering' (Lean API names, coercions, instances, syntax), 'maths' (the goal may be false or the step
    is wrong), or 'other' (timeouts, crashes, pre-scan rejections)."""
    e = error or ""
    if e.startswith("pre-scan") or "timed out" in e or "lean exited" in e:
        return "other"
    if ENGINEERING.search(e):
        return "engineering"
    if MATHS.search(e):
        return "maths"
    return "other"


class FatalError(RuntimeError):
    pass


@dataclass
class Node:
    name: str
    stmt: Statement
    kind: str = "lemma"                 # lemma | main
    deps: list[str] = field(default_factory=list)
    hint: str = ""
    status: str = "open"                # open | proved | disproved | parked | dropped
    proof: str | None = None
    disproof: str | None = None
    closed_by: str | None = None
    uses: list[str] = field(default_factory=list)
    attempts: int = 0
    inflight: int = 0
    failures: list[dict] = field(default_factory=list)
    plan: int = 0
    level: int = 0                      # escalation level (verify mode): 0 prover, 1 decomposed, 2 strong model
    depth: int = 0                      # decomposition depth (sub-lemmas of a decomposed lemma have depth + 1)
    total_attempts: int = 0             # over all runs and levels (verify mode keeps it in the ledger)

    def summary(self) -> dict:
        return {"name": self.name, "kind": self.kind, "statement": self.stmt.header(self.name), "deps": self.deps,
                "status": self.status, "closed_by": self.closed_by, "uses": self.uses, "attempts": self.attempts,
                "failures": len(self.failures), "plan": self.plan, "proof": self.proof, "disproof": self.disproof,
                "failure_classes": {k: sum(1 for f in self.failures if f.get("class") == k)
                                    for k in ("engineering", "maths", "other")},
                "level": self.level, "depth": self.depth}


@dataclass
class Cand:
    node: Node
    kind: str                           # prove | disprove | stmt | vacuity
    proof: str
    source: str
    allowed: list[str] = field(default_factory=list)
    id: str = ""
    verdict: str = ""                   # accepted | rejected | duplicate | unchecked
    error: str = ""

    def record(self) -> dict:
        return {"id": self.id, "node": self.node.name, "kind": self.kind, "source": self.source,
                "verdict": self.verdict, "error": self.error[:1500], "proof": self.proof[:4000]}


class Pipeline:
    def __init__(self, cfg: dict, out: Path, lean: LeanEnv | None, dispatcher, log=print, progress=None,
                 handoff=None):
        self.cfg, self.out, self.lean, self.d, self.log = cfg, Path(out), lean, dispatcher, log
        self.progress = progress or (lambda x: None)
        self.handoff = handoff or (lambda: False)
        self.t0 = time.time()
        self.nodes: dict[str, Node] = {}
        self.order: list[str] = []          # lemma declaration order (topological)
        self.pending: list[Cand] = []
        self.seen: set[tuple] = set()
        self.records = (self.out / "attempts.jsonl").open("w", encoding="utf-8")
        self.context = cfg.get("context_lean") or ""
        self.problem = cfg.get("problem") or ""
        self.result: dict = {"status": "running", "claim_type": "unproved", "notes": []}
        self.informal = ""
        self.plans = 0
        self.lit: dict = {}
        self._cid = 0
        self.compiles = 0
        self.compile_seconds = 0.0
        self.taken_names: set[str] = set()
        self.statement_source = ""
        self.vacuous = False
        self.main: Node | None = None
        self.final_file = ""
        self.self_test: dict | None = None  # set when another pipeline in this run already tested the gate
        self.evidence = ""                  # what a counterexample search found, for planner and provers
        self.refuting = False               # that search found an exact counterexample to the main theorem
        self._events0 = len(dispatcher.events) if dispatcher else 0
        self._spawned0 = dispatcher.spawned if dispatcher else 0
        self.child_lean = self._child_lean_spec()

    def _child_lean_spec(self) -> dict | None:
        """Lean for formalizer and prover subagents: only when the install is in the server's shared cache."""
        rounds = int(self.cfg.get("child_lean_rounds", 4) or 0)
        spec = self.lean.child_spec() if (self.lean is not None and self.d is not None and rounds > 0) else None
        if not spec:
            return None
        compile_timeout = min(float(self.cfg.get("lean_timeout") or 900), 900.0)
        spec.update(context=self.context, heartbeats=int(self.cfg.get("max_heartbeats", 200000)),
                    timeout=compile_timeout, rounds=rounds,
                    budget_seconds=max(300, int(self.cfg.get("lean_child_timeout") or 0) - 300) or None)
        return spec

    # ------------------------------------------------------------------------------------------- utils
    def elapsed(self) -> float:
        return time.time() - self.t0

    def out_of_time(self) -> bool:
        return self.elapsed() > float(self.cfg.get("time_budget_seconds", 10800))

    def lemma_nodes(self) -> list[Node]:
        return [self.nodes[n] for n in self.order if self.nodes[n].status != "dropped"]

    def available_lemmas(self, for_node: Node | None) -> list[str]:
        if for_node is None or for_node.kind == "main":
            names = [n.name for n in self.lemma_nodes() if n.status != "disproved"]
        else:
            names = self._closure(for_node.deps)
        return names

    def _closure(self, names: list[str]) -> list[str]:
        seen, stack = [], list(names)
        while stack:
            n = stack.pop()
            if n in seen or n not in self.nodes:
                continue
            seen.append(n)
            stack.extend(self.nodes[n].deps + self.nodes[n].uses)
        return [n for n in self.order if n in seen]

    def _req(self, role: str, prompt: str, brief: dict | None = None) -> dict:
        imports = self.lean.prelude if self.lean else (self.cfg.get("prelude") or [])
        req = {"system": prompts.system(role, self.lean.version if self.lean else "", imports), "prompt": prompt,
               "timeout": int(self.cfg.get("call_timeout", 900)), "brief": brief or {}, "mock": self.cfg.get("mock")}
        if role in ("formalizer", "prover", "prover_strong") and self.child_lean:
            req["lean"] = self.child_lean
        return req

    # ------------------------------------------------------------------------------------------ checking
    def _decl(self, c: Cand) -> str:
        # Proof candidates are `example`s: Lean keeps a named theorem in scope even when its proof failed, and
        # `exact?` in a later candidate of the same batch would then use it to "prove" a false statement.
        s = c.node.stmt
        b = (" " + s.binders) if s.binders.strip() else ""
        if c.kind == "disprove":
            return f"example : ¬ ({s.prop()}) := {gate.normalize_proof(c.proof)}"
        if c.kind == "vacuity":
            return f"example{b} : False := {gate.normalize_proof(c.proof)}"
        if c.kind == "stmt":
            return f"theorem {c.id}{b} : {s.conclusion} := by sorry"
        return f"example{b} : {s.conclusion} := {gate.normalize_proof(c.proof)}"

    def _context_decls(self, with_lemmas: bool) -> str:
        if not with_lemmas:
            return ""
        return "".join(f"{n.stmt.header(n.name)} := by sorry\n" for n in self.lemma_nodes()
                       if n.status != "disproved")

    def check(self, cands: list[Cand], with_lemmas: bool = True, _depth: int = 0) -> list[Cand]:
        """Pre-scan, then compile all surviving candidates in one Lean process; sets each verdict."""
        todo = []
        for c in cands:
            if not c.id:
                self._cid += 1
                c.id = f"lps_c{self._cid:05d}"
            reasons = [] if c.kind == "stmt" else gate.scan(c.proof)
            if c.kind == "prove":
                for n in self.lemma_nodes():
                    if n.name not in c.allowed and gate.mentions(c.proof, n.name):
                        reasons.append(f"uses {n.name}, which this node may not use")
            if reasons:
                c.verdict, c.error = "rejected", "pre-scan: " + "; ".join(reasons)
                self._log_cand(c)
                continue
            key = (c.node.name, c.kind, " ".join(c.proof.split()))
            if key in self.seen and c.kind in ("prove", "disprove"):
                c.verdict, c.error = "duplicate", "already checked"
                continue
            self.seen.add(key)
            todo.append(c)
        if not todo:
            return cands
        if self.lean is None:
            for c in todo:
                c.verdict, c.error = "unchecked", "no Lean in this run"
                self._log_cand(c)
            return cands
        head = self.lean.header(self.context) + f"namespace {NS}\n\n" + self._context_decls(with_lemmas)
        lines = head.count("\n")
        parts, ranges = [head], {}
        hb = int(self.cfg.get("max_heartbeats", 200000))
        for c in todo:
            # The sentinel keeps the parse error of a cut-off proof ("by exact (") inside this candidate's lines;
            # without it Lean reads on into the next candidate's `set_option ... in`, which is also term syntax.
            block = f"set_option maxHeartbeats {hb} in\n{self._decl(c)}\nexample : True := trivial\n\n"
            ranges[c.id] = (lines + 1, lines + block.count("\n"))
            lines += block.count("\n")
            parts.append(block)
        parts.append(f"end {NS}\n")
        res = self.lean.compile("".join(parts), timeout=float(self.cfg.get("lean_timeout", 900)))
        self.compiles += 1
        self.compile_seconds += res.seconds
        hdr_lines = self.lean.header(self.context).count("\n")
        head_errors = [m for m in res.messages if m.severity == "error" and m.line <= hdr_lines]
        if head_errors and not res.crashed:
            # an error in the imports or the user's context breaks every candidate: stop instead of blaming them
            raise FatalError("the Lean imports or context_lean do not compile: " + head_errors[0].short(800))
        if res.crashed:
            if len(todo) > 1 and _depth < 5:
                self.log(f"  lean crashed or timed out on a batch of {len(todo)}; splitting it")
                for c in todo:
                    self.seen.discard((c.node.name, c.kind, " ".join(c.proof.split())))
                mid = len(todo) // 2
                self.check(todo[:mid], with_lemmas, _depth + 1)
                self.check(todo[mid:], with_lemmas, _depth + 1)
                return cands
            for c in todo:
                c.verdict = "rejected"
                c.error = ("timed out" if res.timed_out else f"lean exited {res.returncode}") + ": " + res.raw_tail[-600:]
                self._log_cand(c)
            return cands
        for c in todo:
            msgs = res.in_range(*ranges[c.id])
            errors = [m for m in msgs if m.severity == "error"]
            uses_sorry = c.kind != "stmt" and any("declaration uses `sorry`" in m.text or
                                                  "declaration uses 'sorry'" in m.text for m in msgs)
            if errors:
                c.verdict, c.error = "rejected", " | ".join(m.short(500) for m in errors[:3])
            elif uses_sorry:
                c.verdict, c.error = "rejected", "uses sorry"
            else:
                c.verdict = "accepted"
                # only a search in the proof turns into its suggestion. Linters also say "Try this" (run 1826cb3a:
                # the haveI and intro linters), and taking their hint replaced compiled main proofs of R63, R89 and
                # R90 with the linter's prose, which the gate then refused for `set_option`
                searched = bool(SEARCH_TACTIC.search(gate.strip_comments(c.proof or "")))
                sugg = next((TRY_THIS.search(m.text) for m in msgs
                             if "Try this" in m.text and "linter" not in m.text), None) if searched else None
                if sugg:
                    # keep every line: run 26417cd9 stored only `exact let s := fun x => ∑ y, w x y;` of a
                    # multi-line suggestion, a proof that does not re-check
                    lines = [ln.rstrip() for ln in sugg.group(1).strip().splitlines() if ln.strip()]
                    c.proof = "by\n  " + "\n  ".join(lines)
                    bad = gate.scan(c.proof) + [f"uses {n.name}" for n in self.lemma_nodes()
                                                if n.name not in c.allowed and gate.mentions(c.proof, n.name)]
                    if bad:
                        c.verdict, c.error = "rejected", "suggested proof not allowed: " + "; ".join(bad)
            self._log_cand(c)
        return cands

    def _log_cand(self, c: Cand) -> None:
        self.records.write(json.dumps({**c.record(), "t": round(self.elapsed(), 1)}, ensure_ascii=False) + "\n")
        self.records.flush()

    # ------------------------------------------------------------------------------------------- phases
    def setup_checks(self) -> dict:
        """Gate self-test with canaries: one good proof must pass; sorry, native_decide and a false
        statement must not. Aborts the run if the gate misbehaves."""
        if self.lean is None:
            return {"skipped": "no Lean"}
        good = Node("canary_true", Statement("canary_true", "", "(2 : ℕ) + 2 = 4"))
        false = Node("canary_false", Statement("canary_false", "", "(1 : ℕ) = 2"))
        cands = [Cand(good, "prove", "by decide", "canary")] + \
                [Cand(false, "prove", p, "canary") for p in AUTOMATION if p != "by exact?"]
        self.check(cands, with_lemmas=False)
        # trust-base canaries compiled directly (they would be stopped by the pre-scan otherwise)
        src = (self.lean.header(self.context) +
               "theorem lps_canary_sorry : (1 : ℕ) = 2 := by sorry\n"
               "theorem lps_canary_native : 2 ^ 10 = 1024 := by native_decide\n"
               "#print axioms lps_canary_sorry\n#print axioms lps_canary_native\n")
        res = self.lean.compile(src, timeout=float(self.cfg.get("lean_timeout", 900)))
        axioms = {}
        for m in res.messages:
            p = gate.parse_axioms(m.text)
            if p:
                axioms[p[0]] = p[1]
        out = {"true_accepted": cands[0].verdict == "accepted",
               "false_rejected": all(c.verdict != "accepted" for c in cands[1:]),
               "sorry_flagged": bool(gate.disallowed_axioms(axioms.get("lps_canary_sorry", []))),
               "native_flagged": bool(gate.disallowed_axioms(axioms.get("lps_canary_native", []))),
               "axioms": axioms, "seconds": round(res.seconds, 1)}
        if not out["true_accepted"]:
            raise FatalError("Lean self-test failed: a trivially true canary was not accepted: " + cands[0].error[:800])
        if not (out["false_rejected"] and out["sorry_flagged"] and out["native_flagged"]):
            raise FatalError(f"gate self-test failed (a canary got through): {out}")
        self.seen = set()
        return out

    def literature_intake(self) -> None:
        if not self.cfg.get("literature", True):
            return
        q = self.problem or self.cfg.get("lean_statement") or ""
        self.lit["intake"] = literature.search(q, int(self.cfg.get("literature_hits", 5)))
        r = self.lit["intake"]
        self.log(f"TheoremSearch intake: {len(r['hits'])} hits" + (f" (error: {r['error']})" if r["error"] else ""))

    def freeze_statement(self) -> None:
        raw = (self.cfg.get("lean_statement") or "").strip()
        parts = self.cfg.get("lean_statement_parts")
        if raw or parts:
            try:
                # A statement frozen as (name, binders, conclusion) is used as is: re-parsing its header text could
                # cut it at a ':=' inside the conclusion.
                stmt = (from_parts(parts["name"], parts.get("binders"), parts["conclusion"]) if parts
                        else parse_statement(raw))
            except StatementError as exc:
                raise FatalError(f"lean_statement could not be parsed: {exc}") from None
            self.statement_source = "human (input lean_statement)"
            node = Node(stmt.name, stmt, "main")
            if self.lean is not None:
                c = self.check([Cand(node, "stmt", "", "input")], with_lemmas=False)[0]
                if c.verdict != "accepted":
                    raise FatalError("lean_statement does not elaborate: " + c.error[:1200])
        else:
            if self.d is None:
                raise FatalError("give lean_statement, or a problem plus a model connection (llm platform/mock)")
            if not self.problem.strip():
                raise FatalError("give a problem (informal statement) or a lean_statement")
            stmt = self._formalize()
            self.statement_source = "auto-formalized (unsigned: a human must check it before any claim)"
        self.main = Node(stmt.name, stmt, "main")
        self.taken_names.add(stmt.name)
        (self.out / "statement.json").write_text(json.dumps({**stmt.to_dict(), "source": self.statement_source},
                                                            ensure_ascii=False, indent=2), encoding="utf-8")
        self.log(f"frozen statement {stmt.sha256()[:12]}: {stmt.header()}")

    def _formalize(self) -> Statement:
        """Formalizer subagents propose statements; the parent elaborates them. When none elaborates, Lean's errors
        go back to the formalizers for up to ``formalizer_repairs`` more rounds before the run gives up."""
        k = max(1, int(self.cfg.get("formalizer_candidates", 3)))
        repairs = max(0, int(self.cfg.get("formalizer_repairs", 2)))
        name = self.cfg.get("theorem_name") or "main_theorem"
        base = prompts.formalizer(self.problem, self.context, literature.digest(self.lit.get("intake")))
        tried: set[str] = set()
        nodes: list[Node] = []
        ok: list[Node] = []
        vacuous: set[str] = set()
        feedback, rounds, last_errors = "", 0, []
        for rnd in range(1 + repairs):
            if rnd and (self.out_of_time() or self.d.exhausted()):
                break
            rounds = rnd + 1
            prompt = base + (prompts.formalizer_repair(feedback) if feedback else "")
            replies = self.d.gather([("formalizer", self._req("formalizer", prompt,
                                                              {"index": i, "round": rnd, "theorem_name": name}),
                                      f"f{rnd}-{i}") for i in range(k)])
            cands: list[Statement] = []
            for f in replies:
                data = extract_json((f.response or {}).get("text") or "")
                items = data.get("candidates") if isinstance(data, dict) else None
                for c in items if isinstance(items, list) else []:
                    try:
                        s = from_parts(name, c.get("binders"), c.get("conclusion") or "")
                    except (StatementError, AttributeError, TypeError):
                        continue
                    if gate.scan_statement(s.binders + "\n" + s.conclusion) or s.sha256() in tried:
                        continue
                    tried.add(s.sha256())
                    cands.append(s)
            if not cands:
                last_errors = [f.error or "no usable candidate" for f in replies]
                feedback = ("No usable candidate came back (each must be a JSON object with binders as bracketed "
                            "groups and a conclusion, without forbidden text, and new).")
                self.log(f"formalizer round {rnd + 1}: no usable candidates")
                continue
            new = [Node(f"cand{len(nodes) + i}", s, "main") for i, s in enumerate(cands)]
            nodes += new
            checks = [Cand(n, "stmt", "", "formalizer") for n in new]
            vac = [Cand(n, "vacuity", p, "vacuity-check") for n in new for p in VACUITY]
            if self.lean is not None:
                self.check(checks + vac, with_lemmas=False)
                ok = [n for n, c in zip(new, checks) if c.verdict == "accepted"]
            else:
                ok = new
            vacuous |= {c.node.name for c in vac if c.verdict == "accepted"}
            if ok:
                break
            last_errors = [c.error[:300] for c in checks[:3]]
            feedback = "\n".join(f"- `{c.node.stmt.header(name)}`\n  Lean: {c.error[:700]}" for c in checks[:6])
            self.log(f"formalizer round {rnd + 1}: none of {len(new)} candidates elaborates"
                     + ("; sending Lean's errors back" if rnd < repairs else ""))
        self.result["formalization"] = {"candidates": [n.stmt.header("main_theorem") for n in nodes],
                                        "elaborated": [n.name for n in ok], "vacuous": sorted(vacuous),
                                        "rounds": rounds, "judge": None}
        if not nodes:
            raise FatalError("no formalizer returned a usable Lean statement"
                             + (f" ({'; '.join(map(str, last_errors))[:600]})" if last_errors else ""))
        good = [n for n in ok if n.name not in vacuous] or ok
        if not good:
            raise FatalError(f"no formalized statement elaborates after {rounds} round(s): "
                             + "; ".join(last_errors))
        chosen = good[0]
        if len(good) > 1:
            listing = [{"index": i, "lean": n.stmt.header("main_theorem")} for i, n in enumerate(good)]
            f = self.d.call("judge", self._req("judge", prompts.judge(self.problem, listing)), "stmt")
            judge = extract_json((f.response or {}).get("text") or "")
            judge = judge if isinstance(judge, dict) else {}
            try:
                chosen = good[int(judge.get("choice", 0))]
            except (ValueError, TypeError, IndexError):
                chosen = good[0]
            self.result["formalization"]["judge"] = judge
        return chosen.stmt

    def counterexample_search(self) -> None:
        """One model-written search program, run in the sandbox, before any prover is spent."""
        if self.d is None or not self.cfg.get("counterexample_search"):
            return
        claim = (self.problem.strip() + "\n\n" if self.problem.strip() else "") + "In Lean: " + self.main.stmt.header()
        rec = experiments.run(self.d, [{"id": "main", "title": self.main.name, "statement": claim, "kind": "universal"}],
                              self._req, float(self.cfg.get("search_seconds", 300)), self.log)["main"]
        self.result["search"] = rec
        self.evidence = experiments.evidence(rec)
        self.refuting = rec["verdict"] == "hit"

    # ------------------------------------------------------------------------------------------- plan
    def plan(self, failures: str = "") -> None:
        main = self.main
        if self.plans == 0:
            self.nodes[main.name] = main
        self.plans += 1
        if self.d is None:
            return
        avail = [self.nodes[n].stmt.header(n) for n in self.order if self.nodes[n].status == "proved"]
        prompt = prompts.planner(self.problem, main.stmt.header(), self.context,
                                 literature.digest(self.lit.get("intake")), avail, failures, self._notes())
        f = self.d.call("planner", self._req("planner", prompt, {"plan": self.plans}), f"p{self.plans}")
        data = extract_json((f.response or {}).get("text") or "")
        data = data if isinstance(data, dict) else {}
        (self.out / f"plan_{self.plans}.json").write_text(json.dumps({"response_ok": f.ok, "error": f.error,
                                                                     "plan": data}, ensure_ascii=False, indent=2),
                                                         encoding="utf-8")
        if not data:
            self.log(f"planner gave no usable plan ({f.error or 'unparseable reply'}); proving the theorem directly")
            return
        self.informal = str(data.get("informal_proof") or self.informal)[:6000]
        rename, new = {}, []
        for i, item in enumerate(data.get("lemmas") or []):
            if not isinstance(item, dict):
                continue
            raw = str(item.get("name") or f"lemma{i}")
            name = safe_lemma_name(raw, i, self.taken_names)
            rename[raw] = name
            try:
                stmt = from_parts(name, item.get("binders"), str(item.get("conclusion") or ""))
            except StatementError as exc:
                self.result["notes"].append(f"plan {self.plans}: lemma {raw} dropped ({exc})")
                continue
            if gate.scan_statement(stmt.binders + "\n" + stmt.conclusion):
                self.result["notes"].append(f"plan {self.plans}: lemma {raw} dropped (forbidden text)")
                continue
            new.append(Node(name, stmt, "lemma", [str(d) for d in item.get("deps") or []],
                            str(item.get("hint") or "")[:1500], plan=self.plans))
        sub = lambda text: self._rename(text, rename)                                   # noqa: E731
        for n in new:
            n.deps = [rename.get(d, d) for d in n.deps]
            n.hint = sub(n.hint)
        known = set(self.order)
        for n in new:
            n.deps = [d for d in n.deps if d in known]       # only earlier lemmas: keeps the DAG acyclic
            known.add(n.name)
        if new and self.lean is not None:
            checks = [Cand(n, "stmt", "", f"planner-{self.plans}") for n in new]
            self.check(checks, with_lemmas=False)
            for n, c in zip(new, checks):
                if c.verdict != "accepted":
                    n.status = "dropped"
                    self.result["notes"].append(f"plan {self.plans}: lemma {n.name} does not elaborate: {c.error[:200]}")
                    self.dropped = getattr(self, "dropped", [])
                    self.dropped.append(f"- `{n.stmt.header(n.name)[:400]}`\n  Lean: {c.error[:400]}")
        for n in new:
            self.nodes[n.name] = n
            if n.status != "dropped":
                self.order.append(n.name)
        mp = data.get("main_proof")
        if isinstance(mp, str) and mp.strip() and main.status in ("open", "parked"):
            self.pending.append(Cand(main, "prove", sub(mp), f"planner-{self.plans}", self.available_lemmas(main)))
        self.log(f"plan {self.plans}: {len([n for n in new if n.status != 'dropped'])} lemmas "
                 f"({len([n for n in new if n.status == 'dropped'])} dropped); main proof "
                 f"{'proposed' if mp else 'not given'}")

    def _notes(self) -> str:
        out = f"\nComputer search: {self.evidence}\n" if self.evidence else ""
        if getattr(self, "dropped", None):   # a real run's planner reused `Even` because it was never told why
            out += ("\nLemma statements of earlier plans did NOT elaborate and were dropped; do not reuse these "
                    "names or definitions, and do not cite the dropped lemmas:\n" + "\n".join(self.dropped[-6:]) + "\n")
        if self.cfg.get("informal_proof"):
            out += f"\nInformal proof to formalize (not verified):\n{str(self.cfg['informal_proof'])[:12000]}\n"
        return out

    @staticmethod
    def _rename(text: str, mapping: dict) -> str:
        for a, b in sorted(mapping.items(), key=lambda kv: -len(kv[0])):
            if a != b:
                text = re.sub(r"(?<![A-Za-z0-9_'.])" + re.escape(a) + r"(?![A-Za-z0-9_'])", b, text)
        return text

    # ---------------------------------------------------------------------------------------- proving
    def automation(self, nodes: list[Node]) -> None:
        if not self.cfg.get("automation", True) or self.lean is None:
            return
        cands = []
        for n in nodes:
            for p in AUTOMATION:
                cands.append(Cand(n, "prove", p, "automation", self.available_lemmas(n)))
        if self.main in nodes and self.main.kind == "main":
            cands += [Cand(self.main, "vacuity", p, "vacuity-check") for p in VACUITY]
        self.pending.extend(cands)
        self.flush_pending()

    def flush_pending(self) -> None:
        batch_max = int(self.cfg.get("batch_size", 40))
        while self.pending:
            batch, self.pending = self.pending[:batch_max], self.pending[batch_max:]
            batch = [c for c in batch if c.node.status == "open" or c.kind == "vacuity"]
            if not batch:
                continue
            self.check(batch)
            for c in batch:
                self.apply(c)

    def apply(self, c: Cand) -> None:
        n = c.node
        if c.kind == "vacuity":
            if c.verdict == "accepted":
                self.vacuous = True
                self.result["notes"].append(f"the hypotheses of {n.name} are contradictory ({c.proof} proves False)")
            return
        closed = False
        if c.verdict == "accepted" and n.status == "open":
            closed = True
            if c.kind == "prove":
                n.status, n.proof, n.closed_by = "proved", c.proof, c.source
                n.uses = [m.name for m in self.lemma_nodes() if m.name != n.name and gate.mentions(c.proof, m.name)]
                self.log(f"  proved {n.name} ({c.source})" + (f", uses {n.uses}" if n.uses else ""))
            else:
                n.status, n.disproof, n.closed_by = "disproved", c.proof, c.source
                self.log(f"  DISPROVED {n.name} ({c.source})")
                if n.kind == "lemma" and self.main.status == "proved" and n.name in self._closure(self.main.uses):
                    self.main.status, self.main.proof = "open", None
                    self.log(f"  main proof relied on {n.name}; main reopened")
        elif c.verdict in ("rejected",) and c.source != "automation":
            n.failures.append({"proof": c.proof, "error": c.error, "class": classify_failure(c.error)})
            n.failures = n.failures[-6:]
        if closed:
            self.on_closed(n, c)

    def on_closed(self, n: Node, c: Cand) -> None:
        """Hook: a node was just proved or disproved by candidate c (verify mode records it in the ledger)."""

    def _used(self, names: list[str]) -> list[str]:
        """The lemmas a proof really rests on: follow each proved lemma's ``uses`` (not its allowed ``deps``)."""
        seen, stack = [], list(names)
        while stack:
            n = stack.pop()
            if n in seen or n not in self.nodes:
                continue
            seen.append(n)
            if self.nodes[n].status == "proved":
                stack.extend(self.nodes[n].uses)
        return [n for n in self.order if n in seen]

    def needed(self) -> list[Node]:
        if self.main.status in ("disproved",):
            return []
        if self.main.status == "proved":
            return [self.nodes[x] for x in self._used(self.main.uses) if self.nodes[x].status == "open"]
        return ([self.main] if self.main.status == "open" else []) + \
            [n for n in self.lemma_nodes() if n.status == "open"]

    def _conditional_main(self) -> list[str]:
        """Lemmas a 'proved' main theorem rests on that are not proved (empty when the proof is unconditional)."""
        if self.main.status != "proved":
            return []
        return [x for x in self._used(self.main.uses) if self.nodes[x].status != "proved"]

    def pick(self) -> Node | None:
        cap, per = int(self.cfg.get("max_attempts_per_node", 6)), int(self.cfg.get("parallel_per_node", 3))
        opts = [n for n in self.needed() if n.attempts < cap and n.inflight < per]
        if not opts:
            return None
        return min(opts, key=lambda n: (n.attempts + n.inflight, n.kind == "main", self.order.index(n.name)
                                        if n.name in self.order else 0))

    def dispatch(self, n: Node) -> bool:
        avail = [self.nodes[x].stmt.header(x) for x in self.available_lemmas(n)]
        strategy = prompts.STRATEGIES[(n.attempts + n.inflight) % len(prompts.STRATEGIES)]
        if self.refuting and n.kind == "main":
            strategy = f"the claim looks false; prove its negation as `disproof`. {self.evidence}"
        target = n.stmt.header(n.name)
        prompt = prompts.prover(target, avail, self.informal, n.hint, n.failures[-3:], self.context, strategy)
        prompt += self.extra_prompt(n)
        role = self.prover_role(n)
        brief = {"node": n.name, "attempt": n.attempts + n.inflight}
        if self.child_lean:
            allowed = set(self.available_lemmas(n))
            lemmas = [m for m in self.lemma_nodes() if m.status != "disproved"]
            brief["target"] = {"binders": n.stmt.binders, "conclusion": n.stmt.conclusion,
                               "context_decls": [m.stmt.header(m.name) for m in lemmas],
                               "forbidden": [m.name for m in lemmas if m.name not in allowed]}
        cid = self.d.submit(role, self._req(role, prompt, brief), n.name[-20:])
        if cid is None:
            return False
        self._child_node[cid] = n.name
        n.inflight += 1
        n.attempts += 1
        n.total_attempts += 1
        return True

    def extra_prompt(self, n: Node) -> str:
        """Hook: more text for a prover prompt (verify mode adds gotchas, Mathlib names and failure analysis)."""
        return ""

    def prover_role(self, n: Node) -> str:
        return "prover"

    def on_result(self, f) -> None:
        name = self._child_node.pop(f.child_id, None) or self._child_node.pop(f.meta.get("retry_of") or "", None)
        if name is None or name not in self.nodes:
            return
        n = self.nodes[name]
        n.inflight = max(0, n.inflight - 1)
        data = extract_json((f.response or {}).get("text") or "") if f.ok else None
        if not f.ok and (f.meta.get("status") == "not_started" or "account failed at once" in (f.error or "")):
            n.attempts = max(0, n.attempts - 1)     # no model ever saw it: an account problem, not a failed attempt
            n.total_attempts = max(0, n.total_attempts - 1)
        if not isinstance(data, dict) or not data:
            n.failures.append({"proof": "(no proof)", "error": f.error or "unparseable reply"})
            return
        for p in (data.get("proofs") or [])[:4]:
            if isinstance(p, str) and p.strip():
                self.pending.append(Cand(n, "prove", p, f.child_id, self.available_lemmas(n)))
        self.on_reply(n, f, data)
        dp = data.get("disproof")
        if isinstance(dp, str) and dp.strip():
            self.pending.append(Cand(n, "disprove", dp, f.child_id))

    def on_reply(self, n: Node, f, data: dict) -> None:
        """Hook: a prover's parsed reply (verify mode collects the gotchas provers report)."""

    def prove_loop(self) -> None:
        self._child_node: dict[str, str] = {}
        self.automation(self.needed())
        self.flush_pending()              # the planner's main proof is checked before any prover is spent
        self.try_finalize()
        if self.d is None:
            return
        replans = int(self.cfg.get("max_replans", 2))
        unparks = int(self.cfg.get("max_unparks", 4))
        while not self.result.get("final_ok"):
            if self.out_of_time():
                self.result["notes"].append("time budget reached")
                break
            if self.handoff():
                self.result["notes"].append("plan usage threshold reached (handoff)")
                break
            no_route = getattr(self.d, "no_route", None)
            stuck = no_route is not None and no_route("prover")
            if stuck and not self.d.inflight and not self.pending:
                # run 26417cd9: every worker account hit its usage limit. Calls that cannot start are not counted
                # as attempts, so without this the loop re-picked the same nodes ~75 000 times (one stage folder
                # and one record each) until the job's disk was full and the run crashed.
                self.result["notes"].append("every prover account is used up")
                self.log("every prover account is used up; stopping this target")
                break
            while not stuck and self.d.free_slots() > 0:
                n = self.pick()
                if n is None or not self.dispatch(n):
                    break
            for f in self.d.take_orphans() + self.d.poll(timeout=2 if self.pending else 15):
                self.on_result(f)
            if self.pending:
                self.flush_pending()
                self.try_finalize()
            open_needed = self.needed()
            self.progress(0.3 + 0.5 * min(1.0, self.d.spawned / max(1, self.d.max_total)))
            if not self.d.inflight and not self.pending and self.pick() is None:
                if self.main.status == "disproved" or (not open_needed and not self._conditional_main()):
                    break
                go, replans, unparks = self.when_stuck(open_needed, replans, unparks)
                if go:
                    continue
                break
            if self.d.exhausted() and not self.d.inflight and not self.pending:
                self.result["notes"].append("subagent budget exhausted")
                break
        self.d.cancel_all()

    def when_stuck(self, open_needed: list[Node], replans: int, unparks: int) -> tuple[bool, int, int]:
        """Every needed node is out of attempts and nothing is in flight: park them, then replan, then unpark.
        Returns (keep going, replans left, unparks left). Verify mode escalates per node instead."""
        for n in open_needed:
            n.status = "parked"
        if replans > 0 and not self.d.exhausted():
            replans -= 1
            digest = "\n".join(f"- {n.name}: parked after {n.attempts} attempts; last error: "
                               f"{(n.failures[-1]['error'] if n.failures else '')[:300]}" for n in open_needed)
            digest += "".join(f"\n- {n.name} is FALSE (disproved)" for n in self.lemma_nodes()
                              if n.status == "disproved")
            stuck = self._conditional_main()
            if stuck:           # a proof resting on parked lemmas is only conditional: let the replan replace it
                digest += (f"\n- the previous main proof relied on {stuck}, which could not be proved; "
                           f"give a new main proof (it may cite proved lemmas)")
                m = self.main
                m.status, m.proof, m.uses, m.closed_by, m.attempts = "open", None, [], None, 0
                self.log(f"main proof relied on unproved {stuck}; main reopened for the replan")
            if self.main.status == "parked":
                self.main.status, self.main.attempts = "open", 0
            self.log("all open nodes parked; replanning")
            self.plan(digest)
            self.automation([n for n in self.lemma_nodes() if n.status == "open"])
            self.try_finalize()
            if self.result.get("final_ok") or self.pending or self.pick() is not None:
                return True, replans, unparks
            self.log("replan produced no work")
            self.result["notes"].append(f"replan {self.plans} produced no work")
        if unparks > 0 and not self.d.exhausted() and not self.out_of_time():
            unparks -= 1
            parked = [n for n in self.nodes.values() if n.status == "parked"]
            for n in parked:
                n.status, n.attempts = "open", 0
            if self.pick() is not None:
                self.log(f"time left: unparked {len(parked)} nodes with fresh attempt caps")
                return True, replans, unparks
        return False, replans, unparks

    # ------------------------------------------------------------------------------------------ gating
    def try_finalize(self) -> None:
        m = self.main
        if self.result.get("final_ok") or self.lean is None:
            return
        if m.status == "disproved":
            body = f"theorem {m.name}_is_false : ¬ ({m.stmt.prop()}) := {gate.normalize_proof(m.disproof)}\n"
            self._gate(body, f"{m.name}_is_false", "disproved", [])
            return
        if m.status != "proved":
            return
        need = self._used(m.uses)
        if any(self.nodes[x].status != "proved" for x in need):
            return
        body = "".join(f"{self.nodes[x].stmt.header(x)} := {gate.normalize_proof(self.nodes[x].proof)}\n\n" for x in need)
        body += f"{m.stmt.header(m.name)} := {gate.normalize_proof(m.proof)}\n"
        self._gate(body, m.name, "proved", need)

    def _gate(self, body: str, decl: str, verdict: str, lemmas: list[str]) -> None:
        src = (self.lean.header(self.context) + f"namespace {NS}\n\n" + body + f"\nend {NS}\n\n"
               f"#print axioms {NS}.{decl}\n")
        res = self.lean.compile(src, timeout=float(self.cfg.get("lean_timeout", 900)))
        self.compiles += 1
        errors = [m for m in res.messages if m.severity == "error"]
        sorry = [m for m in res.messages if "sorry" in m.text and m.severity == "warning"]
        axioms = None
        for msg in res.messages:
            p = gate.parse_axioms(msg.text)
            if p and p[0].endswith(decl):
                axioms = p[1]
        bad = gate.disallowed_axioms(axioms or []) if axioms is not None else ["(no #print axioms output)"]
        extra = self.gate_checks(body, verdict)
        ok = not res.crashed and not errors and not sorry and not bad and not extra
        g = {"verdict": verdict, "ok": ok, "axioms": axioms, "disallowed_axioms": bad, "lemmas": lemmas,
             "errors": [m.short(400) for m in errors[:5]] + extra, "sorry_warnings": len(sorry),
             "seconds": round(res.seconds, 1)}
        self.result.setdefault("gate_attempts", []).append(g)
        if ok:
            self.final_file = src
            self.result.update(final_ok=True, status=verdict,
                               claim_type="kernel_verified" if verdict == "proved" else "kernel_disproved", gate=g)
            (self.out / "final.lean").write_text(src, encoding="utf-8", newline="\n")
            self.log(f"GATE PASSED: {verdict}; axioms {axioms}")
        else:
            self.log(f"gate failed for {decl}: {g['errors'][:1] or bad}")
            node = self.main
            node.failures.append({"proof": node.proof or node.disproof or "", "error": f"final gate: {g['errors'][:1] or bad}"})
            node.status, node.proof, node.disproof = "open", None, None

    def gate_checks(self, body: str, verdict: str) -> list[str]:
        """Checks beyond the kernel's: no proof search left in the file (a search is not a proof, and a cut-off
        `Try this` suggestion is how the exact? bug got through). Verify mode adds the approved-hash check."""
        left = sorted({m.group(0) for m in SEARCH_TACTIC.finditer(gate.strip_comments(body))})
        return [f"proof search left in the final file: {', '.join(left)}"] if left else []

    # ---------------------------------------------------------------------------------------- critique
    def critique(self) -> None:
        if self.d is None or not self.result.get("final_ok") or not self.cfg.get("critic", True):
            return
        lemmas = [self.nodes[x].stmt.header(x) for x in (self.result.get("gate") or {}).get("lemmas", [])]
        closed = self.main.closed_by or "?"
        prompt = prompts.critic(self.problem, self.main.stmt.header(), self.statement_source, lemmas,
                                self.final_file, closed)
        f = self.d.call("critic", self._req("critic", prompt), "final")
        data = extract_json((f.response or {}).get("text") or "")
        data = data if isinstance(data, dict) else {}
        self.result["critic"] = {"ok": f.ok, "error": f.error, "tier": f.meta.get("tier"), **data}

    def literature_claim(self) -> None:
        if not self.cfg.get("literature", True) or not self.result.get("final_ok"):
            return
        q = (self.problem.strip()[:500] + " " if self.problem else "") + self.main.stmt.conclusion[:300]
        self.lit["claim"] = literature.search(q, int(self.cfg.get("literature_hits", 5)))

    # -------------------------------------------------------------------------------------------- run
    def run(self) -> dict:
        try:
            self.progress(0.05)
            self.result["self_test"] = self.self_test or self.setup_checks()
            self.literature_intake()
            self.progress(0.1)
            self.freeze_statement()
            self.progress(0.2)
            self.counterexample_search()
            self.plan()
            self.progress(0.3)
            self.prove_loop()
            self.progress(0.85)
            self.critique()
            self.literature_claim()
            if not self.result.get("final_ok"):
                self.result["status"] = "unproved" if self.lean is not None else "unchecked"
        except FatalError as exc:
            self.result.update(status="error", error=str(exc)[:3000])
            self.log(f"FATAL: {exc}")
        except Exception as exc:            # noqa: BLE001 - one bad target must not take the run down
            import traceback
            self.result.update(status="error", error=f"internal error: {type(exc).__name__}: {str(exc)[:1000]}",
                               traceback=traceback.format_exc()[-3000:])
            self.log(f"FATAL (internal): {type(exc).__name__}: {exc}")
        finally:
            self.records.close()
            if self.d is not None:
                self.d.cancel_all()
        self.progress(0.95)
        return self.finish()

    def _child_lean_summary(self, ev: list[dict]) -> dict:
        used = [e["lean"] for e in ev if isinstance(e.get("lean"), dict) and e["lean"].get("used")]
        return {"enabled": bool(self.child_lean), "calls": len(used),
                "accepted_or_elaborated": sum(1 for x in used if x.get("status") in ("accepted", "elaborates")),
                "rounds": sum(int(x.get("rounds") or 0) for x in used),
                "not_used": sorted({str(e["lean"].get("reason")) for e in ev if isinstance(e.get("lean"), dict)
                                    and not e["lean"].get("used") and e["lean"].get("reason")})[:5]}

    def finish(self) -> dict:
        r = self.result
        r.update(statement=self.main.stmt.to_dict() if self.main else None, statement_source=self.statement_source,
                 statement_signed=self.statement_source.startswith("human"), vacuous_hypotheses=self.vacuous,
                 closed_by=self.main.closed_by if self.main else None,
                 nodes=[n.summary() for n in self.nodes.values()], plans=self.plans,
                 lean=self.lean.describe() if self.lean else None, lean_compiles=self.compiles,
                 lean_compile_seconds=round(self.compile_seconds, 1), seconds=round(self.elapsed(), 1),
                 literature={k: {"ok": v.get("ok"), "error": v.get("error"), "hits": len(v.get("hits") or [])}
                             for k, v in self.lit.items()})
        if self.d is not None:
            ev = [e for e in self.d.events[self._events0:] if "role" in e and "event" not in e]
            r["subagents"] = {"spawned": self.d.spawned - self._spawned0, "astra_routing": self.d.astra_on,
                              "models": self.d.model_summary(self.d.events[self._events0:]),
                              "lean_in_subagents": self._child_lean_summary(ev),
                              "by_role": {role: sum(1 for e in ev if e["role"] == role) for role in
                                          sorted({e["role"] for e in ev})},
                              "failed": sum(1 for e in ev if e.get("error")),
                              "tokens": sum(int(e.get("tokens") or 0) for e in ev),
                              "cost_usd": round(sum(float(e.get("cost_usd") or 0) for e in ev), 4)}
            with (self.out / "subagents.jsonl").open("w", encoding="utf-8") as fh:
                for e in self.d.events[self._events0:]:
                    fh.write(json.dumps(e, ensure_ascii=False) + "\n")
        if self.lit:
            (self.out / "literature.json").write_text(json.dumps(self.lit, ensure_ascii=False, indent=1),
                                                      encoding="utf-8")
        return r
