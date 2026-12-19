"""The research-focused harness: ledger, discovery without Lean, the verification backend, prover tools.

    python -m unittest tests.test_ledger_verify

No network and no model. Most tests use a scripted Lean and dispatcher; the end-to-end tests at the bottom run
the real agent with mock subagents and core Lean (``LPS_TEST_LEAN`` or ``lean`` on PATH, any 4.x), and are skipped
without it.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
AGENT = HERE.parent
sys.path[:0] = [str(HERE), str(AGENT), str(AGENT.parent / "shared")]

from lps import ledger as ledger_mod, mathsearch, routing  # noqa: E402
from lps.lean_env import CompileResult, Message  # noqa: E402
from lps.ledger import Ledger, LedgerError  # noqa: E402
from lps.pipeline import classify_failure  # noqa: E402
from lps.swarm import Finished  # noqa: E402

QUIET = lambda *_: None  # noqa: E731


# ------------------------------------------------------------------------------------------------- fakes
class FakeLean:
    """Lean stand-in: a line containing BAD is an unknown-identifier error, MATHS an unsolved goal, and `: False :=` or
    `(1 : ℕ) = 2` cannot be proved. `#print axioms X` reports the standard axioms (sorry/native canaries excepted)."""
    mode, version, notes, shared, prelude = "fake", "fake 4.36", [], False, ["Mathlib"]

    def __init__(self):
        self.compiles = 0

    def header(self, context: str = "", imports=None) -> str:
        return "import Mathlib\n\nset_option autoImplicit false\n\n" + (context.rstrip() + "\n\n" if context.strip() else "")

    def compile(self, source: str, timeout: float = 600) -> CompileResult:
        self.compiles += 1
        res = CompileResult(returncode=0, seconds=0.01)
        for i, line in enumerate(source.splitlines(), 1):
            if "BAD" in line:
                res.messages.append(Message("error", i, 0, i, 1, "unknown identifier 'BAD_name'"))
            elif "MATHS" in line:
                res.messages.append(Message("error", i, 0, i, 1, "unsolved goals\n⊢ n * 1 = n"))
            elif (": False :=" in line or "(1 : ℕ) = 2 :=" in line) and line.lstrip().startswith(("example", "theorem")):
                res.messages.append(Message("error", i, 0, i, 1, "linarith failed"))
            elif line.startswith("#print axioms "):
                name = line.split()[-1]
                axioms = ["sorryAx"] if "sorry" in name else (["propext", "x._native.native_decide.ax_1_1"]
                                                               if "native" in name else ["propext"])
                res.messages.append(Message("info", i, 0, i, 1, f"'{name}' depends on axioms: [{', '.join(axioms)}]"))
        if any(m.severity == "error" for m in res.messages):
            res.returncode = 1
        return res

    def child_spec(self):
        return None

    def using_full_mathlib(self):
        return True

    def describe(self):
        return {"mode": self.mode, "version": self.version, "prelude": self.prelude, "notes": []}


class FakeD:
    """A synchronous dispatcher: ``answer(role, request)`` returns the reply object (or None for a failed call)."""

    def __init__(self, answer, max_total: int = 200):
        self.answer, self.max_total = answer, max_total
        self.spawned, self.events, self.inflight, self.calls = 0, [], {}, []
        self.astra_on = False

    def _run(self, role, req, cid) -> Finished:
        self.calls.append((role, req.get("brief") or {}))
        self.events.append({"role": role, "child": cid})
        out = self.answer(role, req)
        if out is None:
            return Finished(cid, role, False, None, "no reply", {"status": "succeeded"})
        return Finished(cid, role, True, {"text": json.dumps(out)}, None, {})

    def submit(self, role, req, tag=""):
        if self.exhausted():
            return None
        self.spawned += 1
        cid = f"{role[:4]}-{self.spawned:04d}-{tag}".lower()
        self.inflight[cid] = (role, req)
        return cid

    def poll(self, timeout=0):
        done = [self._run(role, req, cid) for cid, (role, req) in self.inflight.items()]
        self.inflight = {}
        return done

    def call(self, role, req, tag="", timeout=None):
        if self.exhausted():
            return Finished("-", role, False, None, "child budget exhausted")
        self.spawned += 1
        return self._run(role, req, f"{role[:4]}-{self.spawned:04d}")

    def gather(self, calls):
        return [self.call(role, req, tag) for role, req, tag in calls]

    def free_slots(self):
        return max(0, min(4 - len(self.inflight), self.max_total - self.spawned))

    def exhausted(self):
        return self.spawned >= self.max_total

    def no_route(self, role):
        return False

    def take_orphans(self):
        return []

    def cancel_all(self):
        self.inflight = {}

    def model_summary(self, events=None):
        return {}


def roles(d: FakeD) -> list[str]:
    return [r for r, _ in d.calls]


# ------------------------------------------------------------------------------------------------ ledger
class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="lps_ledger_"))
        self.led = Ledger("study-1", self.tmp, log=QUIET)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_add_skips_duplicates_and_near_duplicates(self):
        a, new_a = self.led.add("For every tree T on n vertices, the first-passage data determine T.", title="trees")
        b, new_b = self.led.add("for every tree  T on n vertices,  the first-passage data determine T")
        c, new_c = self.led.add("For every tree T on n vertices, the first-passage data determine the tree T.")
        d, new_d = self.led.add("Every cycle of length at least 5 is determined by its spectrum.")
        self.assertEqual((a, new_a, b, new_b, new_c, new_d), ("R1", True, "R1", False, False, True))
        self.assertEqual(c, "R1")
        self.assertEqual(d, "R2")

    def test_fixed_target_upgrades_an_existing_entry(self):
        rid, _ = self.led.add("Theorem A holds.")
        self.led.add("Theorem A holds.", fixed=True, lean_statement="theorem A : True")
        r = self.led.get(rid)
        self.assertTrue(r["fixed"])
        self.assertEqual(r["priority"], 100)
        self.assertEqual(r["lean"]["given_statement"], "theorem A : True")

    def test_states_move_forward_only(self):
        rid, _ = self.led.add("claim one")
        self.assertTrue(self.led.advance(rid, "referee_accepted", "ok"))
        self.assertFalse(self.led.advance(rid, "informal_proof", "older news"))
        self.assertEqual(self.led.get(rid)["state"], "referee_accepted")
        self.led.advance(rid, "kernel_verified", "gate")
        self.led.advance(rid, "refuted", "a later search")          # a kernel-checked result is not undone
        self.assertEqual(self.led.get(rid)["state"], "kernel_verified")
        self.assertEqual([h["state"] for h in self.led.get(rid)["history"]],
                         ["conjecture", "referee_accepted", "kernel_verified"])
        with self.assertRaises(LedgerError):
            self.led.advance(rid, "nonsense")

    def test_two_jobs_share_one_ledger(self):
        other = Ledger("study-1", self.tmp, log=QUIET)
        self.led.add("claim from discovery")
        other.add("claim from another job")
        self.led.add_gotcha("`Real.sqrt_le_sqrt` takes the inequality explicitly in this Mathlib", "test")
        self.assertEqual(len(Ledger("study-1", self.tmp, log=QUIET).results()), 2)
        self.assertIn("claim from discovery", other.digest())
        self.assertEqual(len(other.reload()["gotchas"]), len(ledger_mod.DEFAULT_GOTCHAS) + 1)

    def test_concurrent_updates_are_not_lost(self):
        def work(k):
            led = Ledger("study-1", self.tmp, log=QUIET)
            for i in range(5):
                led.add(f"claim {k}-{i} about the object {chr(65 + k)}{i}")
        threads = [threading.Thread(target=work, args=(k,)) for k in range(3)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(Ledger("study-1", self.tmp, log=QUIET).results()), 15)

    def test_library_orders_dependencies_and_renames_clashes(self):
        self.led.record_lemma("L_b", "(n : ℕ)", "n ≤ n + 1", "h-b", "proved", "by exact L_a n", ["L_a"], "R1")
        self.led.record_lemma("L_a", "(n : ℕ)", "n ≤ n", "h-a", "proved", "by exact le_refl n", [], "R1")
        same = self.led.record_lemma("L_a", "(n : ℕ)", "n ≤ n", "h-a", "proved", "by simp", [], "R2")
        other = self.led.record_lemma("L_a", "(m : ℕ)", "0 ≤ m", "h-c", "proved", "by simp", [], "R2")
        self.assertEqual((same, other), ("L_a", "L_a_R2"))
        self.assertEqual([e["name"] for e in self.led.proved_lemmas()], ["L_a", "L_a_R2", "L_b"])
        self.assertEqual(self.led.library()["L_a"]["results"], ["R1", "R2"])
        text = self.led.library_lean()
        self.assertLess(text.index("theorem L_a "), text.index("theorem L_b "))

    def test_gotchas_grow_without_repeats(self):
        n = len(self.led.gotchas())
        self.assertTrue(self.led.add_gotcha("Use `Finset.sum_le_sum` with an explicit membership hypothesis", "x"))
        self.assertFalse(self.led.add_gotcha("use `Finset.sum_le_sum` with an explicit membership hypothesis.", "y"))
        self.assertFalse(self.led.add_gotcha("short", "z"))
        self.assertEqual(len(self.led.gotchas()), n + 1)

    def test_queue_order_and_approval(self):
        a, _ = self.led.add("claim a")
        b, _ = self.led.add("claim b", fixed=True)
        c, _ = self.led.add("claim c")
        self.led.advance(a, "analysis_checked", "", promoted=True, relevance=4, priority=42)
        self.assertEqual([r["id"] for r in self.led.queue()], [b, a])           # c is not promoted
        self.led.set_fields(a, lean={"audit": {"candidates": [{"name": "t", "binders": "", "conclusion": "True",
                                                              "sha256": "f" * 64, "lean": "theorem t : True"}]}})
        with self.assertRaises(LedgerError):
            self.led.approve(a, "0" * 64)
        self.assertIn("frozen", self.led.approve(a, "f" * 64))
        r = self.led.get(a)
        self.assertEqual((r["state"], r["lean"]["approved_sha"]), ("statement_frozen", "f" * 64))
        self.assertIn("audit", r["lean"])                                       # merged, not replaced

    def test_export_merge_and_cli(self):
        rid, _ = self.led.add("exported claim")
        self.led.advance(rid, "analysis_checked", "", promoted=True)
        self.led.set_fields(rid, lean={"audit": {"candidates": [{"name": "t", "binders": "", "conclusion": "True",
                                                                "sha256": "a" * 64, "lean": "theorem t : True"}]}})
        self.led.record_lemma("L_x", "", "True", "h-x", "proved", "by trivial", [], rid)
        out = self.led.export(self.tmp / "export")
        for name in ("ledger.json", "Library.lean", "gotchas.md", "summary.md"):
            self.assertTrue((out / name).is_file(), name)
        self.assertIn("awaiting approval", (out / "summary.md").read_text(encoding="utf-8"))
        # a fresh study seeded with the export
        seeded = Ledger.open("study-2", self.tmp, seed=json.loads((out / "ledger.json").read_text(encoding="utf-8")),
                             log=QUIET)
        self.assertEqual(len(seeded.results()), 1)
        self.assertIn("L_x", seeded.library())
        # the CLI approves on the exported copy and prints the input for the next verify run
        from tools import ledger_cli
        with mock.patch("sys.stdout") as so:
            self.assertEqual(ledger_cli.main(["approve", str(out / "ledger.json"), rid, "a" * 64]), 0)
        printed = "".join(c.args[0] for c in so.write.call_args_list)
        self.assertIn('"approve"', printed)
        self.assertEqual(json.loads((out / "ledger.json").read_text(encoding="utf-8"))["results"][rid]["state"],
                         "statement_frozen")

    def test_study_names_are_checked(self):
        with self.assertRaises(LedgerError):
            Ledger("../escape", self.tmp, log=QUIET)


# -------------------------------------------------------------------------------------- small helpers
class Helpers(unittest.TestCase):
    def test_failure_classes(self):
        self.assertEqual(classify_failure("error at line 3: unknown identifier 'Matrix.norm'"), "engineering")
        self.assertEqual(classify_failure("failed to synthesize\n  Norm (Matrix (Fin n) (Fin n) ℝ)"), "engineering")
        self.assertEqual(classify_failure("error: unsolved goals\n⊢ x ≤ y"), "maths")
        self.assertEqual(classify_failure("linarith failed to find a contradiction"), "maths")
        self.assertEqual(classify_failure("pre-scan: forbidden word 'sorry'"), "other")

    def test_diverse_rotates_parallel_calls_over_the_chain(self):
        r = routing.Router({"prover": [{"connection": "a"}, {"connection": "b"}], "planner": [{"connection": "a"},
                                                                                             {"connection": "b"}]})
        r.rotate = set(routing.SWARM_ROLES)
        self.assertEqual([r.pick("prover")[0].connection for _ in range(4)], ["a", "b", "a", "b"])
        self.assertEqual([r.pick("planner")[0].connection for _ in range(2)], ["a", "a"])     # lead roles do not rotate
        r.mark(r.chain("prover")[1][1], routing.USAGE, "limit")
        self.assertEqual([r.pick("prover")[0].connection for _ in range(2)], ["a", "a"])     # a used-up entry is skipped

    def test_new_roles_route_to_their_groups(self):
        r = routing.Router({"lead": [{"connection": "strong"}], "worker": [{"connection": "cheap"}]})
        self.assertEqual({role: r.pick(role)[0].connection for role in
                          ("director", "librarian", "analyst", "decomposer", "prover_strong", "refuter", "implementer")},
                         {"director": "strong", "librarian": "strong", "analyst": "strong", "decomposer": "strong",
                          "prover_strong": "strong", "refuter": "cheap", "implementer": "cheap"})

    def test_mathlib_search_parses_and_caches(self):
        reply = {"hits": [{"name": "Nat.mul_le_mul", "type": "a ≤ b → c ≤ d → a * c ≤ b * d", "module": "Init"}]}
        mathsearch._cache.clear()
        with mock.patch.object(mathsearch, "_get", return_value=reply) as get:
            self.assertEqual(mathsearch.search("mul_le_mul")[0]["name"], "Nat.mul_le_mul")
            mathsearch.search("mul_le_mul")
            self.assertEqual(get.call_count, 1)
        with mock.patch.object(mathsearch, "_get", side_effect=OSError("offline")):
            self.assertEqual(mathsearch.search("other_name"), [])

    def test_experimenter_that_declines_is_asked_again_with_guidance(self):
        from lps import experiments

        def answer(role, req):
            if role == "experimenter":
                return {"program": "src"} if req["brief"]["attempt"] else {"program": "", "notes": "no control"}
            return None
        d = FakeD(answer)
        orig = d._run
        d._run = lambda role, req, cid: (Finished(cid, role, True, {"result": {"verdict": "none", "cases_tested": 50}},
                                                  None, {}) if role == "sandbox" else orig(role, req, cid))
        rec = experiments.run(d, [{"id": "C1", "title": "t", "statement": "n^3 <= 3^n for n >= 3", "kind": "universal"}],
                              lambda role, prompt, brief: {"prompt": prompt, "brief": brief}, 5, QUIET)
        self.assertEqual(rec["C1"]["verdict"], "none")
        self.assertEqual(roles(d), ["experimenter", "experimenter"])
        # the guidance went into the second prompt
        self.assertEqual([b.get("attempt") for r, b in d.calls if r == "experimenter"], [0, 1])

    def test_numerics_sandbox(self):
        program = ("def experiment(rng, seconds):\n"
                   "    return {'err': [0.0, 0.01, 0.1], 'noise': [0, 0.01, 0.1]}\n"
                   "def checks(r):\n"
                   "    return [{'claim': 'error grows at most linearly', 'holds': r['err'][2] <= 10 * r['noise'][2] + 1e-9},\n"
                   "            {'claim': 'exact data gives exact output', 'holds': r['err'][0] == 0}]\n"
                   "def observations(r):\n    return ['error is about the noise level']\n")
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "job.json").write_text(json.dumps({"kind": "numerics", "seconds": 5}), encoding="utf-8")
            (Path(d) / "program.py").write_text(program, encoding="utf-8")
            env = {**os.environ, "AGENT_PARENT_FILES_DIR": d, "AGENT_OUTPUT_DIR": d}
            subprocess.run([sys.executable, "run.py"], cwd=AGENT.parent / "lean-proof-sandbox", env=env, check=True,
                           stdout=subprocess.DEVNULL)
            r = json.loads((Path(d) / "response.json").read_text(encoding="utf-8"))["result"]
        self.assertEqual(r["verdict"], "ok")
        self.assertEqual(r["metrics"]["err"], [0.0, 0.01, 0.1])
        self.assertEqual(r["observations"], ["error is about the noise level"])


# --------------------------------------------------------------------------------------------------- REPL
FAKE_REPL = r'''
import json, sys
env = 0
buf = []
for line in sys.stdin:
    if line.strip():
        buf.append(line)
        continue
    if not buf:
        continue
    cmd = json.loads("".join(buf)); buf = []
    msgs = []
    for i, l in enumerate(cmd["cmd"].splitlines(), 1):
        if "BAD" in l:
            msgs.append({"severity": "error", "pos": {"line": i, "column": 0}, "endPos": {"line": i, "column": 3},
                         "data": "unknown identifier 'BAD'"})
        if "HANG" in l:
            import time; time.sleep(60)
    out = {"env": env, "messages": msgs} if "env" in cmd else {"env": env}
    env += 1
    print(json.dumps(out, indent=2)); print(""); sys.stdout.flush()
'''


class Repl(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="lps_repl_"))
        script = self.tmp / "fake_repl.py"
        script.write_text(FAKE_REPL, encoding="utf-8")
        if os.name == "nt":
            exe = self.tmp / "repl.cmd"
            exe.write_text(f'@"{sys.executable}" "{script}"\n', encoding="utf-8")
        else:
            exe = self.tmp / "repl"
            exe.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}"\n', encoding="utf-8")
            exe.chmod(0o755)
        self.exe = exe

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def env(self):
        from lps.lean_env import LeanEnv
        return LeanEnv("system", Path(sys.executable), [], ["Mathlib"], "fake", self.tmp / "work")

    def test_batches_go_through_the_repl_with_file_line_numbers(self):
        lean = self.env()
        with mock.patch.dict(os.environ, LPS_REPL_BIN=str(self.exe)):
            self.assertIn("REPL started", lean.start_repl())
        try:
            head = lean.header()
            res = lean.compile(head + "example : True := trivial\nexample : BAD := x\n", timeout=30)
            self.assertEqual([(m.severity, m.line) for m in res.messages], [("error", head.count("\n") + 2)])
            self.assertEqual(lean.repl_stats["commands"], 1)
            self.assertFalse(res.crashed)
            ok = lean.compile(head + "example : True := trivial\n", timeout=30)
            self.assertEqual((ok.messages, ok.returncode), ([], 0))
        finally:
            lean.stop_repl()

    def test_a_hanging_command_times_out_and_the_repl_restarts(self):
        lean = self.env()
        with mock.patch.dict(os.environ, LPS_REPL_BIN=str(self.exe)):
            lean.start_repl()
        try:
            head = lean.header()
            res = lean.compile(head + "HANG\n", timeout=2)
            self.assertTrue(res.timed_out)
            again = lean.compile(head + "example : BAD := x\n", timeout=30)
            self.assertEqual(len(again.messages), 1)
            self.assertEqual(lean.repl.restarts, 2)
        finally:
            lean.stop_repl()

    def test_without_a_binary_nothing_changes(self):
        lean = self.env()
        with mock.patch.dict(os.environ, LPS_REPL_BIN=""):
            self.assertEqual(lean.start_repl(), "")
        self.assertIsNone(lean.repl)


# ------------------------------------------------------------------------------------------- verify worker
PLAN = {"informal_proof": "n times one is n; split it.", "main_proof": "by\n  exact L_hard n",
        "lemmas": [{"name": "L_hard", "binders": "(n : ℕ)", "conclusion": "n * 1 * 1 = n", "deps": [], "hint": ""}]}


class Script:
    """Replies per role for the fake dispatcher; tests change the tables."""

    def __init__(self, **tables):
        self.t = {"plan": PLAN, "statements": [{"binders": "(n : ℕ)", "conclusion": "n * 1 = n"}], "proofs": {},
                  "strong": {}, "decompose": {}, "disproofs": {}, **tables}

    def __call__(self, role, req):
        b = req.get("brief") or {}
        if role == "formalizer":
            return {"candidates": self.t["statements"]}
        if role == "judge":
            return {"choice": 0, "faithful": True}
        if role == "planner":
            return self.t["plan"]
        if role in ("prover", "prover_strong"):
            node = b.get("node", "")
            table = self.t["strong"] if role == "prover_strong" and node in self.t["strong"] else self.t["proofs"]
            return {"proofs": list(table.get(node) or ["by MATHS"]), "disproof": self.t["disproofs"].get(node),
                    "gotcha": self.t.get("gotcha")}
        if role == "decomposer":
            return self.t["decompose"].get(b.get("node", "")) or {"lemmas": [], "proof": None}
        if role == "critic":
            return {"faithful": True, "vacuous": False, "objections": [], "summary": "ok"}
        return None


class VerifyWorker(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="lps_verify_"))
        self.led = Ledger("s", self.tmp / "ledgers", log=QUIET)
        mathsearch._cache.clear()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def cfg(self, **kw):
        return {"time_budget_seconds": 600, "verify_slice_seconds": 300, "split_after": 2, "automation": False,
                "critic": True, "literature": False, "max_replans": 1, "call_timeout": 60, "mathlib_search": False,
                "formalizer_repairs": 1, "audit_formalizers": 2, "audit_equiv_provers": 0, **kw}

    def run_verify(self, script, n=0, max_total=200, **kw):
        from lps.verify import Verifier
        d = FakeD(script, max_total)
        out = self.tmp / f"out{n}"
        out.mkdir()
        r = Verifier(self.cfg(**kw), out, FakeLean(), d, Ledger("s", self.tmp / "ledgers", log=QUIET), log=QUIET).run()
        return r, d

    def promoted(self, claim="For every natural number n, n * 1 = n.") -> str:
        rid, _ = self.led.add(claim)
        self.led.advance(rid, "analysis_checked", "", promoted=True, informal={"proof": "trivial"})
        return rid

    def test_audit_waits_for_a_person_then_the_approved_statement_is_proved(self):
        rid = self.promoted()
        script = Script(proofs={"L_hard": ["by simp"]})
        r, d = self.run_verify(script)
        self.assertEqual(roles(d), ["formalizer", "formalizer"])          # no proof work before approval
        self.assertEqual(r["pending_approval"][0]["equivalence"], "identical")
        sha = r["pending_approval"][0]["candidates"][0]["sha256"]
        self.assertEqual(self.led.reload()["results"][rid]["state"], "analysis_checked")
        r2, d2 = self.run_verify(script, 1, approve=[{"id": rid, "sha256": sha}])
        e = self.led.reload()["results"][rid]
        self.assertEqual(e["state"], "kernel_verified", r2["notes"])
        self.assertEqual(e["lean"]["progress"]["proved"], e["lean"]["progress"]["total"])
        self.assertIn("L_hard", self.led.library())
        self.assertIn(f"result_{rid}", self.led.library())
        self.assertTrue((self.led.dir / "results" / rid / "final.lean").is_file())
        self.assertEqual(r2["pending_approval"], [])

    def test_different_formalizations_go_through_the_equivalence_check(self):
        rid = self.promoted()
        r, _ = self.run_verify(Script(statements=[{"binders": "(n : ℕ)", "conclusion": "n * 1 = n"},
                                                  {"binders": "(m : ℕ)", "conclusion": "1 * m = m"}]))
        # the fake formalizers each return both; every formalizer's first usable candidate counts
        self.assertEqual(r["pending_approval"][0]["equivalence"], "identical")
        rid2 = self.promoted("Another claim about multiplication by one on the left side, for naturals.")

        class Two(Script):
            k = 0

            def __call__(s, role, req):
                if role == "formalizer":
                    Two.k += 1
                    return {"candidates": [[{"binders": "(n : ℕ)", "conclusion": "n * 1 = n"}],
                                           [{"binders": "(m : ℕ)", "conclusion": "1 * m = m"}]][Two.k % 2]}
                return super().__call__(role, req)
        r2, _ = self.run_verify(Two(), 1)
        pend = {p["id"]: p for p in r2["pending_approval"]}
        self.assertEqual(pend[rid2]["equivalence"], "proved")                # the fake Lean accepts `Iff.rfl`
        self.assertEqual(len(pend[rid2]["candidates"]), 2)

    def test_human_signed_target_is_frozen_and_work_resumes_across_jobs(self):
        rid, _ = self.led.add("n * 1 = n for naturals", fixed=True, lean_statement="theorem t (n : ℕ) : n * 1 = n")
        script = Script(proofs={"L_hard": ["by MATHS"]})
        r, d = self.run_verify(script, max_total=4)                         # runs out of subagents mid-way
        e = self.led.reload()["results"][rid]
        self.assertEqual(e["state"], "lemmas_in_progress")
        nodes = {n["name"]: n for n in e["lean"]["blueprint"]["nodes"]}
        self.assertGreaterEqual(nodes["L_hard"]["total_attempts"], 1)
        self.assertEqual(roles(d).count("planner"), 1)
        script.t["proofs"]["L_hard"] = ["by simp"]
        r2, d2 = self.run_verify(script, 1)
        self.assertNotIn("planner", roles(d2))                              # the blueprint was restored
        self.assertEqual(self.led.reload()["results"][rid]["state"], "kernel_verified", r2["notes"])

    def test_stuck_lemma_is_decomposed(self):
        rid, _ = self.led.add("claim", fixed=True, lean_statement="theorem t (n : ℕ) : n * 1 = n")
        script = Script(proofs={"L_hard": ["by MATHS"], "L_one": ["by simp"]},
                        decompose={"L_hard": {"lemmas": [{"name": "L_one", "binders": "(n : ℕ)", "conclusion": "n * 1 = n * 1"}],
                                              "proof": "by\n  exact L_one n ▸ rfl"}})
        r, d = self.run_verify(script)
        e = self.led.reload()["results"][rid]
        self.assertEqual(e["state"], "kernel_verified", r["notes"])
        self.assertIn("decomposer", roles(d))
        nodes = {n["name"]: n for n in e["lean"]["blueprint"]["nodes"]}
        self.assertEqual(nodes["L_one"]["depth"], 1)
        self.assertIn("L_one", nodes["L_hard"]["deps"])
        self.assertEqual(nodes["L_hard"]["closed_by"], "decomposer-L_hard")
        self.assertEqual(nodes["L_hard"]["failures"][-1]["class"], "maths")

    def test_escalation_reaches_the_strong_model_then_a_person(self):
        rid, _ = self.led.add("claim", fixed=True, lean_statement="theorem t (n : ℕ) : n * 1 = n")
        r, d = self.run_verify(Script(plan={**PLAN, "main_proof": None}))
        e = self.led.reload()["results"][rid]
        self.assertIn("prover_strong", roles(d))
        self.assertIn("decomposer", roles(d))
        self.assertTrue(any(f["kind"] == "needs_human" and "L_hard" in f["text"] for f in e["flags"]))
        self.assertIn("L_hard", e["lean"]["progress"]["escalated"])
        self.assertEqual(e["state"], "lemmas_in_progress")
        nodes = {n["name"]: n for n in e["lean"]["blueprint"]["nodes"]}
        self.assertEqual(nodes["L_hard"]["status"], "escalated")
        # a later job spends nothing on the escalated lemma: it waits for a person
        r2, d2 = self.run_verify(Script(plan={**PLAN, "main_proof": None}), 1)
        self.assertNotIn("L_hard", [b.get("node") for role, b in d2.calls if role in ("prover", "prover_strong",
                                                                                      "decomposer")])
        # input reopen gives it fresh attempts (after a harness fix), and a working proof then proves it
        r3, d3 = self.run_verify(Script(plan={**PLAN, "main_proof": None}, proofs={"L_hard": ["by simp"]}), 2,
                                 reopen=[rid])
        self.assertIn("L_hard", [b.get("node") for role, b in d3.calls if role == "prover"])
        nodes = {n["name"]: n for n in self.led.reload()["results"][rid]["lean"]["blueprint"]["nodes"]}
        self.assertEqual(nodes["L_hard"]["status"], "proved")

    def test_disproved_lemma_flags_the_informal_proof(self):
        rid, _ = self.led.add("claim", fixed=True, lean_statement="theorem t (n : ℕ) : n * 1 = n")
        plan = {**PLAN, "lemmas": PLAN["lemmas"] + [{"name": "L_wrong", "binders": "(n : ℕ)", "conclusion": "n * 2 = n",
                                                     "deps": [], "hint": ""}],
                "main_proof": "by\n  exact L_wrong n ▸ L_hard n"}
        self.run_verify(Script(plan=plan, proofs={"L_hard": ["by simp"], "L_wrong": ["by MATHS"]},
                               disproofs={"L_wrong": "by\n  intro h\n  exact absurd (h 1) (by decide)"}))
        e = self.led.reload()["results"][rid]
        self.assertTrue(any(f["kind"] == "informal_flagged" and "L_wrong" in f["text"] for f in e["flags"]), e["flags"])
        self.assertEqual(self.led.library()["L_wrong"]["status"], "disproved")

    def test_library_lemmas_are_reused(self):
        self.led.record_lemma("L_lib", "(n : ℕ)", "n * 1 * 1 = n",
                              ledger_mod.statement_hash("(n : ℕ)", "n * 1 * 1 = n"), "proved", "by simp", [], "R0")
        rid, _ = self.led.add("claim", fixed=True, lean_statement="theorem t (n : ℕ) : n * 1 = n")
        r, d = self.run_verify(Script())                                   # provers would fail (by MATHS)
        self.assertEqual(self.led.reload()["results"][rid]["state"], "kernel_verified", r["notes"])
        self.assertNotIn("prover", roles(d))

    def test_gotchas_and_unknown_names_are_learned(self):
        self.led.add("claim", fixed=True, lean_statement="theorem t (n : ℕ) : n * 1 = n")
        calls = {"n": 0}

        class S(Script):
            def __call__(s, role, req):
                if role in ("prover", "prover_strong"):
                    calls["n"] += 1
                    s.t["proofs"]["L_hard"] = [f"by exact BAD_name n {calls['n']}"] if calls["n"] < 3 else ["by simp"]
                    s.t["gotcha"] = "`Nat.mul_one` closes `n * 1 = n`; no need for ring" if calls["n"] >= 3 else None
                    if calls["n"] >= 3:
                        self.assertIn("unknown", req["prompt"])            # mathlib search shown for BAD_name
                        self.assertIn("Lean engineering", req["prompt"])
                return super().__call__(role, req)
        with mock.patch.object(mathsearch, "_get", return_value={"hits": [{"name": "Nat.mul_one", "type": "n * 1 = n"}]}):
            r, d = self.run_verify(S(), mathlib_search=True)
        self.led.reload()
        gotchas = " ".join(self.led.gotchas())
        self.assertIn("BAD_name", gotchas)
        self.assertIn("Nat.mul_one", gotchas)

    def test_hash_mismatch_is_refused(self):
        rid, _ = self.led.add("claim", fixed=True, lean_statement="theorem t (n : ℕ) : n * 1 = n")
        self.run_verify(Script(proofs={"L_hard": ["by simp"]}), max_total=1)
        self.led.set_fields(rid, lean={"approved_sha": "0" * 64})
        r, d = self.run_verify(Script(proofs={"L_hard": ["by simp"]}), 1)
        self.assertEqual(r["slices"][0]["status"], "error")
        self.assertIn("approved hash", r["slices"][0]["error"])
        self.assertNotEqual(self.led.reload()["results"][rid]["state"], "kernel_verified")

    def test_gate_rejects_leftover_proof_search(self):
        from lps.pipeline import Pipeline
        p = Pipeline({"literature": False}, self.tmp, FakeLean(), None, log=QUIET)
        p.records.close()
        self.assertTrue(p.gate_checks("theorem x : True := by exact?", "proved"))
        self.assertEqual(p.gate_checks("theorem x : True := by exact trivial -- exact? found it", "proved"), [])


# ------------------------------------------------------------------------------------------ discovery
class Discovery(unittest.TestCase):
    """Research mode with the fake dispatcher: ledger, director, librarian, analyst, refuters, promotion."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="lps_disc_"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def research(self, answer, ledger, **kw):
        from lps import research
        cfg = {"topic": "Reconstruct weights of a path graph from first-passage moments.", "background": "",
               "research_rounds": 1, "explorers": 1, "conjectures_per_round": 4, "research_targets": 2,
               "proof_revisions": 1, "search_seconds": 5, "time_budget_seconds": 600, "call_timeout": 60,
               "literature": False, "literature_hits": 3, "refuters": 1, "implementers": 1, "verification": "queue",
               **kw}
        out = self.tmp / f"out{len(list(self.tmp.iterdir()))}"
        out.mkdir()
        d = FakeD(answer)
        return research.Research(cfg, out, None, d, log=QUIET, ledger=ledger), d

    def answer(self, conjectures, analyst_ok=True, refuter_hit=None, constructive=None):
        def sandbox_result(req):
            prog = req["program"]
            return {"verdict": "hit" if "HIT" in prog else "none", "hit": "7" if "HIT" in prog else None,
                    "kind": req["job"]["kind"], "cases_tested": 100}

        def a(role, req):
            b = req.get("brief") or {}
            if role == "director":
                return {"directions": ["moments of excursions"], "journal": "start from the moment problem"}
            if role == "explorer":
                return {"conjectures": conjectures}
            if role == "experimenter":
                return {"program": "HIT" if "false" in req["prompt"] else "fine"}
            if role == "sandbox":
                return None
            if role == "librarian":
                return {"checks": [{"id": i, "status": "known" if "Lanczos" in t else "no_match_found",
                                    "references": ["Jacobi/Lanczos"] if "Lanczos" in t else []}
                                   for i, t in zip(b["ids"], b["titles"])]}
            if role == "selector":
                return {"ranking": [{"id": i, "novelty": "no_match_found", "interest": 3,
                                     "constructive": (constructive or {}).get(i, 4), "provable": 3} for i in b["ids"]]}
            if role == "implementer":
                return {"program": "numerics"}
            if role == "mathematician":
                return {"status": "proof", "proof": "step 1 ...", "proved_statement": ""}
            if role == "referee":
                return {"accept": True, "summary": "fine"}
            if role == "analyst":
                return {"ok": analyst_ok(b) if callable(analyst_ok) else analyst_ok, "issues": [], "summary": "checked"}
            if role == "refuter":
                return {"program": "HIT" if refuter_hit and refuter_hit in req["prompt"] else "fine"}
            return None
        return a, sandbox_result

    def patch_sandbox(self, d, sandbox_result):
        orig = d._run

        def run(role, req, cid):
            if role == "sandbox":
                d.calls.append((role, {}))
                res = sandbox_result(req) if req["job"]["kind"] != "numerics" else {
                    "verdict": "ok", "metrics": {"err": [0, 0.1]}, "checks": [{"claim": "stable", "holds": True}]}
                return Finished(cid, role, True, {"result": res}, None, {})
            return orig(role, req, cid)
        d._run = run

    def test_discovery_writes_the_ledger_and_promotes_only_what_passes(self):
        led = Ledger("study", self.tmp / "ledgers", log=QUIET)
        conj = [{"title": "good", "statement": "The moments determine the weights uniquely for paths."},
                {"title": "false", "statement": "Every false-looking claim about paths holds."},
                {"title": "Lanczos", "statement": "The Lanczos recursion recovers the Jacobi matrix."},
                {"title": "weak", "statement": "The moments bound the largest weight from above."}]
        answer, sb = self.answer(conj, constructive={"C4": 1})
        r, d = self.research(answer, led)
        self.patch_sandbox(d, sb)
        res = r.run()
        self.assertEqual(roles(d)[0], "director")
        self.assertIn("start from the moment problem", led.reload()["journal"][-1]["text"])
        states = {x["title"]: x["state"] for x in led.results()}
        self.assertEqual(states["false"], "refuted")
        self.assertEqual(states["Lanczos"], "known")
        self.assertEqual(states["good"], "analysis_checked")
        promoted = [x for x in led.results() if x.get("promoted")]
        self.assertEqual([x["title"] for x in promoted], ["good"])          # weak: relevance 1 < 3
        self.assertEqual(promoted[0]["relevance"], 4.0)
        weak = next(c for c in res["conjectures"] if c["title"] == "weak")
        self.assertIn("relevance 1", " ".join(weak["promotion"]["reasons"]))
        self.assertEqual(res["refutation"]["claims"], 2)
        self.assertIn("numerics", next(x for x in led.results() if x["title"] == "good")["evidence"])
        self.assertNotIn("prover", roles(d))                               # no Lean work in discovery
        # a second run on the same study does not search the same conjectures again
        r2, d2 = self.research(answer, led)
        self.patch_sandbox(d2, sb)
        res2 = r2.run()
        self.assertEqual(len(res2["duplicates_skipped"]), 4)
        self.assertNotIn("experimenter", roles(d2))
        self.assertIn("director", roles(d2))

    def test_analyst_objections_go_back_and_refuters_break_a_proof(self):
        led = Ledger("study", self.tmp / "ledgers", log=QUIET)
        conj = [{"title": "gap", "statement": "Claim with a gap in its first proof about path moments."},
                {"title": "broken", "statement": "Claim that refuters break although the proof was accepted."}]
        answer, sb = self.answer(conj, analyst_ok=lambda b: not (b.get("title") == "gap" and b.get("attempt") == 0),
                                 refuter_hit="refuters break")
        r, d = self.research(answer, led)
        self.patch_sandbox(d, sb)
        res = r.run()
        by = {c["title"]: c for c in res["conjectures"]}
        self.assertEqual(roles(d).count("mathematician"), 3)               # gap needed a second revision
        self.assertTrue(by["gap"]["informal"]["accepted"])
        self.assertEqual(by["broken"]["outcome"], "refuted")
        self.assertEqual(res["refutation"]["refuted"], 1)
        e = next(x for x in led.results() if x["title"] == "broken")
        self.assertEqual(e["state"], "refuted")
        self.assertTrue(any(f["kind"] == "refuted_after_proof" for f in e["flags"]))

    def test_fixed_targets_are_always_worked_on(self):
        led = Ledger("study", self.tmp / "ledgers", log=QUIET)
        answer, sb = self.answer([])
        r, d = self.research(answer, led, targets=[{"title": "Theorem A", "statement": "Theorem A: the explicit D = 1 case.",
                                                    "lean_statement": "theorem A : True"}], research_targets=0)
        self.patch_sandbox(d, sb)
        res = r.run()
        self.assertEqual(res["fixed_targets"], ["T1"])
        e = led.results()[0]
        self.assertTrue(e["fixed"] and e["promoted"])
        self.assertEqual(e["lean"]["given_statement"], "theorem A : True")
        self.assertEqual(res["promoted"], [{"id": "T1", "ledger_id": e["id"]}])


# ---------------------------------------------------------------------------------- real Lean end to end
def _core_lean() -> str | None:
    """A toolchain's own lean binary (elan's shim has no lib/lean next to it, so the prelude check fails)."""
    exe = os.environ.get("LPS_TEST_LEAN")
    if exe:
        return exe
    home = Path.home() / ".elan" / "toolchains"
    found = sorted(p for p in home.glob("leanprover--lean4---v4.*/bin/*") if p.name in ("lean", "lean.exe"))         if home.is_dir() else []
    if found:
        return str(found[-1])
    exe = shutil.which("lean")
    return exe if exe and (Path(exe).resolve().parent.parent / "lib" / "lean").is_dir() else None


@unittest.skipUnless(_core_lean(), "no lean binary (set LPS_TEST_LEAN)")
class EndToEndCoreLean(unittest.TestCase):
    """run.py with mock subagents and core Lean (Init only, with ℕ as notation for Nat)."""
    BASE = {"lean": "system", "prelude": ["Init"], "context_lean": 'notation "ℕ" => Nat', "llm": "mock",
            "mode": "verify", "study": "e2e", "automation": False, "max_concurrent": 2, "max_children": 20,
            "verify_slice_seconds": 300, "time_budget_seconds": 900}

    def run_agent(self, inputs: dict, name: str):
        sys.path.insert(0, str(HERE))
        import run_local
        path = Path(self.tmp) / f"{name}.json"
        path.write_text(json.dumps(inputs), encoding="utf-8")
        return run_local.run(str(path), None, Path(_core_lean()), quiet=True)

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="lps_e2e_")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_audit_approve_prove(self):
        ledger_dir = str(Path(self.tmp) / "ledgers")
        plan = {"informal_proof": "monotone", "main_proof": "by\n  exact L_mul_mono a b a b h h",
                "lemmas": [{"name": "L_mul_mono", "binders": "(a b c d : ℕ) (h1 : a ≤ b) (h2 : c ≤ d)",
                            "conclusion": "a * c ≤ b * d", "deps": []}]}
        mock_replies = {"statements": [{"binders": "(a b : ℕ) (h : a ≤ b)", "conclusion": "a * a ≤ b * b"}],
                        "plan": plan, "proofs": {"L_mul_mono": ["by omega", "by\n  exact Nat.mul_le_mul h1 h2"]}}
        target = {"title": "squares", "statement": "If a ≤ b are natural numbers then a*a ≤ b*b."}
        code, r1, out1 = self.run_agent({**self.BASE, "ledger_dir": ledger_dir, "targets": [target], "mock": mock_replies},
                                        "audit")
        self.assertEqual(code, 0, (out1 / "_stdout.log").read_text(encoding="utf-8")[-3000:])
        pend = r1["pending_approval"]
        self.assertEqual(len(pend), 1)
        self.assertIn("waiting for your approval", (out1 / "report.md").read_text(encoding="utf-8"))
        approve = [{"id": pend[0]["id"], "sha256": pend[0]["candidates"][0]["sha256"]}]
        code, r2, out2 = self.run_agent({**self.BASE, "ledger_dir": ledger_dir, "approve": approve, "mock": mock_replies},
                                        "prove")
        self.assertEqual(code, 0, (out2 / "_stdout.log").read_text(encoding="utf-8")[-3000:])
        row = next(x for x in r2["results"] if x["id"] == pend[0]["id"])
        self.assertEqual(row["state"], "kernel_verified", r2["notes"])
        lib = out2 / "ledger" / "Library.lean"
        check = subprocess.run([_core_lean(), str(lib)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)

    def test_smoke_verify_preset(self):
        code, r, out = self.run_agent({"preset": "smoke_verify", "lean": "system", "prelude": ["Init"],
                                       "context_lean": 'notation "ℕ" => Nat'}, "smoke")
        self.assertEqual(code, 0, (out / "_stdout.log").read_text(encoding="utf-8")[-3000:])
        self.assertEqual(r["results"][0]["state"], "kernel_verified")


if __name__ == "__main__":
    unittest.main()
