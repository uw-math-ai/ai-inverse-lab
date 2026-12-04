"""End-to-end runs with real Lean and the fake platform (no model calls). Skipped unless both are set:

    LPS_TEST_BUNDLE=<lean-prelude folder>  LPS_TEST_LEAN=<lean binary>  python -m unittest tests.test_e2e

Each run takes one to two minutes (Lean imports the prelude for every batch).
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
BUNDLE, LEAN = os.environ.get("LPS_TEST_BUNDLE"), os.environ.get("LPS_TEST_LEAN")


@unittest.skipUnless(BUNDLE and LEAN, "set LPS_TEST_BUNDLE and LPS_TEST_LEAN")
class EndToEnd(unittest.TestCase):
    def check(self, target, status, claim):
        from run_local import run
        code, result, out = run(target, Path(BUNDLE), Path(LEAN), quiet=True)
        self.assertEqual((code, result.get("status"), result.get("claim_type")), (0, status, claim), out)
        return result, out

    def test_malformed_proofs_stay_contained(self):
        """A cut-off proof is rejected and does not spoil the next candidate in the same Lean batch."""
        import tempfile
        from unittest import mock
        sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "shared")]
        from lps import lean_env
        from lps.pipeline import Cand, Node, Pipeline
        from lps.statement import Statement
        bad, good = Node("f", Statement("f", "(n : ℕ)", "n + 1 = n")), Node("t", Statement("t", "(n : ℕ)", "n + 0 = n"))
        cases = [(bad, "by exact ("), (good, "by simp"), (bad, "by\n  constructor <;>"), (good, "Nat.add_zero n"),
                 (bad, 'by\n  have s := "'), (good, "by rfl"), (bad, "by"), (good, "by omega"), (bad, ""),
                 (good, "by exact Nat.add_zero n"), (bad, "by omega"), (bad, "by exact?"), (good, "by exact?")]
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, LPS_BUNDLE_DIR=BUNDLE, LPS_LEAN_BIN=LEAN):
            lean = lean_env.provision("dataset", workdir=Path(d) / "w", scratch=Path(d))
            pipe = Pipeline({}, Path(d), lean, None)
            cands = pipe.check([Cand(n, "prove", p, "test") for n, p in cases], with_lemmas=False)
            pipe.records.close()
        for c in cands:
            self.assertEqual(c.verdict, "accepted" if c.node is good else "rejected", (c.proof, c.error))

    def test_gate(self):
        r, _ = self.check("smoke_gate", "proved", "kernel_verified")
        self.assertTrue(all(r["self_test"][k] for k in ("true_accepted", "false_rejected", "sorry_flagged",
                                                         "native_flagged")))

    def test_swarm(self):
        r, out = self.check("smoke_swarm", "proved", "kernel_verified")
        self.assertTrue((out / "final.lean").is_file())
        self.assertGreaterEqual(r["subagents"]["by_role"].get("prover", 0), 1)

    def test_formalize(self):
        r, _ = self.check("smoke_formalize", "proved", "kernel_verified")
        self.assertFalse(r["statement_signed"])

    def test_research(self):
        """Conjecture, computer search, informal proof, Lean proof."""
        r, _ = self.check(str(HERE.parent / "samples" / "research_mock.json"), "completed", "see conjectures")
        self.assertEqual({c["id"]: c["outcome"] for c in r["conjectures"]}, {"C1": "refuted", "C2": "kernel_verified"})

    def test_counterexample_search(self):
        r, _ = self.check(str(HERE.parent / "samples" / "counterexample_mock.json"), "disproved", "kernel_disproved")
        self.assertEqual((r["search"]["verdict"], r["search"]["hit"]), ("hit", "11"))

    def test_adversarial(self):
        r, out = self.check(str(HERE.parent / "samples" / "adversarial_mock.json"), "disproved", "kernel_disproved")
        text = (out / "attempts.jsonl").read_text(encoding="utf-8")
        self.assertNotIn('"verdict": "accepted", "error": "", "proof": "by sorry"', text)


if __name__ == "__main__":
    unittest.main()
