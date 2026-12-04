"""Research mode without Lean, network or a model:  python -m unittest tests.test_research"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
AGENT = HERE.parent
sys.path[:0] = [str(HERE), str(AGENT), str(AGENT.parent / "shared")]

from fake_platform import FakePlatform  # noqa: E402
from lps import experiments, research, swarm  # noqa: E402

PROGRAM = """
def instances(rng):
    yield from range(500)
def hypotheses(x): return True
def conclusion(x): return x != 100
def control(x): return x != 3
def certify(x): return x == 100
"""


class Sandbox(unittest.TestCase):
    def search(self, program: str, kind: str = "universal", seconds: float = 3) -> dict:
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "job.json").write_text(json.dumps({"kind": kind, "seconds": seconds}), encoding="utf-8")
            (Path(d) / "program.py").write_text(program, encoding="utf-8")
            env = {**os.environ, "AGENT_PARENT_FILES_DIR": d, "AGENT_OUTPUT_DIR": d, "SECRET_KEY": "x"}
            subprocess.run([sys.executable, "run.py"], cwd=AGENT.parent / "lean-proof-sandbox", env=env, check=True,
                           stdout=subprocess.DEVNULL)
            return json.loads((Path(d) / "response.json").read_text(encoding="utf-8"))["result"]

    def test_exact_counterexample(self):
        r = self.search(PROGRAM)
        self.assertEqual((r["verdict"], r["hit"], r["control_found"]), ("hit", "100", "3"))

    def test_uncertified_hits_are_only_suspects(self):
        self.assertEqual(self.search(PROGRAM.replace("return x == 100", "return False"))["verdict"], "suspect")
        for value in ("x / 7", "[{'a': x / 7}]", "__import__('numpy').array([x / 7])"):
            self.assertEqual(self.search(PROGRAM + f"def describe(x): return {value}\n")["verdict"], "suspect", value)

    def test_nothing_found_needs_a_control(self):
        true_claim = PROGRAM.replace("x != 100", "True")
        self.assertEqual(self.search(true_claim)["verdict"], "none")
        self.assertEqual(self.search(true_claim.replace("x != 3", "True"))["verdict"], "no_power")
        self.assertEqual(self.search(true_claim.replace("hypotheses(x): return True", "hypotheses(x): return x < 4"))["verdict"],
                         "no_cases")

    def test_existence_claim(self):
        r = self.search(PROGRAM.replace("x != 100", "x == 100").replace("x != 3", "x == 3"), "existence")
        self.assertEqual((r["verdict"], r["hit"]), ("hit", "100"))

    def test_local_search_reaches_a_hit_the_generator_misses(self):
        r = self.search(PROGRAM.replace("range(500)", "range(1000, 1050)") +
                        "def score(x): return abs(x - 100)\ndef mutate(x, rng): return x + rng.choice([-9, -1, 1, 9])\n")
        self.assertEqual((r["verdict"], r["hit"]), ("hit", "100"))

    def test_broken_programs(self):
        self.assertIn("ZeroDivisionError", self.search(PROGRAM.replace("x != 100", "1 / 0"))["error"])
        self.assertIn("certify", self.search(PROGRAM.replace("def certify", "def other"))["error"])
        self.assertEqual(self.search("raise SystemExit(0)")["verdict"], "error")

    def test_program_sees_no_secrets(self):
        self.assertIn("KeyError", self.search("import os\nos.environ['SECRET_KEY']\n")["error"])

    def test_hanging_program_is_stopped(self):
        with mock.patch.dict(os.environ, LPS_SANDBOX_GRACE="1"):
            r = self.search(PROGRAM.replace("x != 100", "x < 400 or exec('while True: pass')"), seconds=1)
        self.assertIn("time limit", r["note"])


class Swarm(unittest.TestCase):
    def test_every_rejected_astra_call_falls_back(self):
        with tempfile.TemporaryDirectory() as d, FakePlatform(Path(d) / "p", reject_astra=True) as fp, \
                mock.patch.dict(os.environ, fp.env()):
            os.environ.pop("AGENT_PROVIDER", None)      # children fail before any model call
            disp = swarm.Dispatcher(Path(d) / "s", llm_mode="platform", log=lambda *_: None)
            done = disp.gather([("explorer", {"system": "", "prompt": ""}, str(i)) for i in range(3)])
            self.assertEqual([r["tier"] for r in fp.spawn_log], ["astra"] * 3 + ["sol"] * 3)
            self.assertTrue(all("AGENT_PROVIDER" in f.error for f in done), [f.error for f in done])

    def test_gather_stops_at_the_budget(self):
        with tempfile.TemporaryDirectory() as d, FakePlatform(Path(d) / "p") as fp, mock.patch.dict(os.environ, fp.env()):
            disp = swarm.Dispatcher(Path(d) / "s", llm_mode="mock", max_total=2, log=lambda *_: None)
            done = disp.gather([("referee", {"system": "", "prompt": ""}, str(i)) for i in range(4)])
            self.assertEqual([f.ok for f in done], [True, True, False, False])


class Outcomes(unittest.TestCase):
    def test_outcomes(self):
        def o(verdict="none", kind="universal", **kw):
            return research.outcome({"kind": kind, "search": {"verdict": verdict}, **kw})
        proof = {"status": "proof", "accepted": True}
        lean = {"status": "proved", "critic": {"faithful": True}}
        self.assertEqual(o(), "survived_search")
        self.assertEqual(o("hit"), "refuted")
        self.assertEqual(o("hit", "existence"), "constructed")
        self.assertEqual(o("no_power"), "untested")
        self.assertEqual(o(informal=proof), "informal_proof")
        self.assertEqual(o(informal={**proof, "accepted": False}), "survived_search")
        self.assertEqual(o(informal=proof, formal=lean), "kernel_verified")
        self.assertEqual(o(informal={**proof, "status": "partial"}, formal=lean), "partial_kernel_verified")
        self.assertEqual(o(formal={**lean, "critic": {"faithful": False}}), "lean_statement_doubtful")
        self.assertEqual(o(formal={**lean, "vacuous_hypotheses": True}), "lean_statement_doubtful")

    def test_evidence_never_calls_a_weak_search_support(self):
        self.assertIn("inconclusive", experiments.evidence({"verdict": "no_power", "kind": "universal"}))


if __name__ == "__main__":
    unittest.main()
