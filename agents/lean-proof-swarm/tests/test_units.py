"""Unit tests that need neither Lean nor network nor a model:  python -m unittest discover -s tests"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
AGENT = HERE.parent
sys.path.insert(0, str(AGENT.parent / "shared"))
sys.path.insert(0, str(AGENT))
sys.path.insert(0, str(HERE))

from lps import gate, lean_env, llm, statement  # noqa: E402
from lps.statement import StatementError, parse_statement  # noqa: E402


class StatementTests(unittest.TestCase):
    def test_theorem_form(self):
        s = parse_statement("theorem foo (a b : ℕ) (h : a ≤ b) : a * a ≤ b * b := by sorry")
        self.assertEqual((s.name, s.binders, s.conclusion), ("foo", "(a b : ℕ) (h : a ≤ b)", "a * a ≤ b * b"))
        self.assertEqual(s.prop(), "∀ (a b : ℕ) (h : a ≤ b), a * a ≤ b * b")

    def test_bare_prop_keeps_inner_colons(self):
        s = parse_statement("∀ n : ℕ, n + 0 = n")
        self.assertEqual((s.binders, s.conclusion), ("", "∀ n : ℕ, n + 0 = n"))

    def test_binder_kinds_and_nested(self):
        s = parse_statement("lemma x {α : Type} [Fintype α] (f : α → (ℕ × ℕ)) : Fintype.card α = Fintype.card α")
        self.assertEqual(s.binders, "{α : Type} [Fintype α] (f : α → (ℕ × ℕ))")

    def test_hash_ignores_whitespace(self):
        a = parse_statement("theorem t (n : ℕ) :   n = n")
        b = parse_statement("theorem t (n : ℕ) : n   =   n")
        self.assertEqual(a.sha256(), b.sha256())

    def test_let_and_have_in_conclusion_are_kept(self):
        s = parse_statement("theorem t (n : ℕ) : let m := n + 1\nhave h : m = n + 1 := rfl\nm > n := by sorry")
        self.assertEqual(s.conclusion, "let m := n + 1\nhave h : m = n + 1 := rfl\nm > n")
        s = parse_statement("theorem t (n : ℕ) : let m : ℕ := (n + 1)\nm > n")
        self.assertEqual(s.conclusion, "let m : ℕ := (n + 1)\nm > n")
        s = parse_statement("theorem t (hlet : 1 = 1) (have' : True) : hlet = hlet := by rfl")
        self.assertEqual(s.conclusion, "hlet = hlet")

    def test_header_round_trip_keeps_let_conclusion(self):
        a = statement.Statement("result_R1", "(n : ℕ)", "let D : ℕ := n\n∀ k, k ≤ D → k ≤ n")
        b = parse_statement(a.header())
        self.assertEqual(b.sha256(), a.sha256())

    def test_errors(self):
        for bad in ("", "theorem t (n : ℕ n = n", "theorem t (n : ℕ) n = n"):
            with self.assertRaises(StatementError):
                parse_statement(bad)

    def test_lemma_names(self):
        taken = set()
        self.assertEqual(statement.safe_lemma_name("bound", 0, taken), "L_bound")
        self.assertEqual(statement.safe_lemma_name("bound", 1, taken), "L_bound_2")
        self.assertEqual(statement.safe_lemma_name("x-y!", 2, taken), "L_x_y_")


class GateTests(unittest.TestCase):
    def test_allows_ordinary_proofs(self):
        for p in ("by\n  simp\n  omega", "by\n  exact Nat.mul_le_mul h1 h2", "fun n => rfl",
                  "by\n  rcases h with ⟨x, hx⟩\n  exact ⟨x, by linarith⟩", "by decide +kernel",
                  "by\n  have := Finset.sum_le_sum (fun i _ => h i)  -- sum bound\n  linarith"):
            self.assertEqual(gate.scan(p), [], p)

    def test_rejects_escapes(self):
        bad = ["by sorry", "by native_decide", "by decide +native", "by simp\n#eval IO.println 1",
               "rfl\naxiom cheat : False", "by exact (Lean.ofReduceBool _ _ rfl)", "by\n  run_tac pure ()",
               "rfl\nend LPSRun\ntheorem x : False := sorry", "by admit", "by\n  set_option maxHeartbeats 0 in simp",
               "@[simp] theorem", "rfl /- hidden -/", "by simp\nopen Foo", "by simp‮"]
        for p in bad:
            self.assertNotEqual(gate.scan(p), [], p)

    def test_comment_does_not_hide(self):
        self.assertEqual(gate.scan("by simp -- sorry is fine in a comment"), [])

    def test_string_cannot_hide_text_from_the_scan(self):
        for p in ('by\n  have s := "--"; trivial #eval 1', 'by\n  have s := "--"; sorry',
                  "by\n  have «a--b» := 1; sorry", "by simp -- x #eval 1"):
            compiled = gate.normalize_proof(p)          # what Lean would see
            self.assertNotIn("sorry", compiled)
            self.assertNotIn("#eval", compiled)
        self.assertNotEqual(gate.scan_statement('"--" = "--" #eval 1'), [])
        self.assertEqual(gate.scan_statement("(n : ℕ)\nn - 1 ≤ n"), [])

    def test_axioms(self):
        self.assertEqual(gate.parse_axioms("'good' depends on axioms: [propext]"), ("good", ["propext"]))
        name, ax = gate.parse_axioms("'nd' depends on axioms: [propext, nd._native.native_decide.ax_1_1]")
        self.assertEqual(gate.disallowed_axioms(ax), ["nd._native.native_decide.ax_1_1"])
        self.assertEqual(gate.parse_axioms("'t' does not depend on any axioms"), ("t", []))
        self.assertEqual(gate.disallowed_axioms(["sorryAx"]), ["sorryAx"])

    def test_search_fallbacks_are_dropped(self):
        inline = gate.normalize_proof("by\n  first | exact abs_sub_comm _ _ | exact?\n  linarith")
        block = gate.normalize_proof("by\n  first\n    | exact h\n    | apply?\n  simp")
        nested = gate.normalize_proof("by\n  refine (first | simp | exact?)")
        for p in (inline, block, nested):
            self.assertNotIn("?", p)
        self.assertIn("first | exact abs_sub_comm _ _", inline)
        self.assertIn("| exact h", block)
        self.assertIn("(first | simp)", nested)
        # a search that is the whole proof stays, so the final gate still refuses it
        self.assertEqual(gate.normalize_proof("by exact?"), "by exact?")
        self.assertIn("a | b", gate.normalize_proof("by\n  rcases h with a | b\n  exact a"))

    def test_normalize(self):
        self.assertEqual(gate.normalize_proof("```lean\nby\n  simp\n```"), "by\n      simp")
        self.assertEqual(gate.normalize_proof(":= rfl"), "rfl")
        self.assertTrue(all(not ln or ln.startswith(" ") for ln in gate.normalize_proof("by\nsimp\nring").splitlines()[1:]))

    def test_mentions(self):
        self.assertTrue(gate.mentions("exact L_a x", "L_a"))
        self.assertFalse(gate.mentions("exact L_ab x", "L_a"))
        self.assertFalse(gate.mentions("exact Foo.L_a x", "L_a"))


class LLMTests(unittest.TestCase):
    def test_extract_json(self):
        self.assertEqual(llm.extract_json('noise ```json\n{"a": 1}\n``` more'), {"a": 1})
        self.assertEqual(llm.extract_json('prefix {"a": "}"} suffix'), {"a": "}"})
        self.assertIsNone(llm.extract_json("no json here"))

    def test_mock_roles(self):
        mock = {"proofs": {"L_x": ["p0", "p1"]}, "statements": [{"binders": "", "conclusion": "True"}]}
        out = json.loads(llm.MockLLM("prover", {"node": "L_x", "attempt": 1}, mock).complete("", "").text)
        self.assertEqual(out["proofs"], ["p1", "p0"])
        for role in ("formalizer", "judge", "planner", "critic"):
            self.assertIsInstance(llm.extract_json(llm.MockLLM(role, {}, mock).complete("", "").text), dict)


class ToolchainTests(unittest.TestCase):
    def test_select_and_extract(self):
        with tempfile.TemporaryDirectory() as d:
            z = Path(d) / "lean.zip"
            with zipfile.ZipFile(z, "w") as zf:
                for name in ("lean-x/bin/lean", "lean-x/bin/lake", "lean-x/lib/lean/Init.olean",
                             "lean-x/lib/lean/libleanshared.so", "lean-x/lib/libleancpp.a", "lean-x/src/Init.lean",
                             "lean-x/include/lean/lean.h", "lean-x/lib/lean/Init.ilean"):
                    info = zipfile.ZipInfo(name)
                    info.external_attr = (0o755 if "/bin/" in name else 0o644) << 16
                    zf.writestr(info, b"x")
            lean = lean_env.extract_toolchain(z, Path(d) / "tc", log=lambda *_: None)
            self.assertTrue(lean.is_file())
            got = sorted(str(p.relative_to(Path(d) / "tc")).replace("\\", "/") for p in (Path(d) / "tc").rglob("*")
                         if p.is_file())
            self.assertEqual(got, ["lean-x/bin/lake", "lean-x/bin/lean", "lean-x/lib/lean/Init.olean",
                                   "lean-x/lib/lean/libleanshared.so"])

    def test_dataset_missing_is_none(self):
        old = {k: os.environ.pop(k, None) for k in ("AGENT_DATASETS_DIR", "LPS_BUNDLE_DIR", "LPS_LEAN_BIN")}
        try:
            with tempfile.TemporaryDirectory() as d:
                with self.assertRaises(lean_env.LeanUnavailable):
                    lean_env.provision("dataset", workdir=Path(d), scratch=Path(d))
                self.assertIsNone(lean_env.provision("none", workdir=Path(d), scratch=Path(d)))
        finally:
            os.environ.update({k: v for k, v in old.items() if v is not None})


class SwarmTests(unittest.TestCase):
    """Dispatcher against the fake platform, with mock role calls (no Lean, no model)."""

    def run_calls(self, reject_astra: bool, llm_mode: str):
        from fake_platform import FakePlatform
        with tempfile.TemporaryDirectory() as d:
            fp = FakePlatform(Path(d) / "platform", reject_astra=reject_astra)
            old = dict(os.environ)
            os.environ.update(fp.env())
            try:
                import importlib

                import platform_swarm
                importlib.reload(platform_swarm)
                from lps import swarm as lswarm
                importlib.reload(lswarm)
                with fp:
                    disp = lswarm.Dispatcher(Path(d) / "stage", llm_mode=llm_mode, lead_tier="astra", max_concurrent=3,
                                             max_total=6, log=lambda *_: None)
                    req = {"system": "s", "prompt": "p", "brief": {}, "mock": {"proofs": {"*": ["by simp"]}}}
                    a = disp.submit("prover", req)
                    b = disp.submit("prover", req)
                    done, t0 = [], time.time()
                    while len(done) < 2 and time.time() - t0 < 60:
                        done += disp.poll(5)
                    crit = disp.call("critic", req, timeout=60)
                    return disp, done, crit, fp, (a, b)
            finally:
                os.environ.clear()
                os.environ.update(old)

    def test_rolling_and_call(self):
        disp, done, crit, fp, ids = self.run_calls(False, "mock")
        self.assertEqual(sorted(f.child_id for f in done), sorted(ids))
        self.assertTrue(all(f.ok for f in done), [f.error for f in done])
        self.assertEqual(json.loads(done[0].response["text"])["proofs"], ["by simp"])
        self.assertTrue(crit.ok, crit.error)
        self.assertTrue(all(r.get("connection") == "none" for r in fp.spawn_log))   # mock children get no account

    def test_astra_rejection_falls_back(self):
        # llm=platform routes the critic to astra; the fake platform rejects astra spawns. The retry runs at
        # sol and fails only because there is no real model connection here, which is the expected outcome.
        disp, done, crit, fp, _ = self.run_calls(True, "platform")
        tiers = [r.get("tier") for r in fp.spawn_log if r["id"].startswith("crit")]
        self.assertEqual(tiers, ["astra", "sol"])
        self.assertFalse(disp.astra_on)
        self.assertIn("AGENT_PROVIDER", crit.error or "")



from test_routing_lean import *  # noqa: E402,F401,F403  (model routing, Lean repair loop, cache install)


if __name__ == "__main__":
    unittest.main()
