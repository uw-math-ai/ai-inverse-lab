"""python -m unittest discover -s tests   (set LEAN_BIN to the pinned Lean to run the Lean tests)"""
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from leanverifier import proof, toolchain, workflow as W  # noqa: E402


class Gate(unittest.TestCase):
    def test_rejects(self):
        for text in ["sorry", "exact foo\naxiom x : False", "run_cmd x", "set_option maxHeartbeats 0", "#eval 1", "# eval 1",
                     "native_decide", "decide +native", "@[implemented_by f] def x := 1", "open Lean Elab", "Lean.Elab.foo",
                     'have := \'"\'; sorry', "«sorry»", "/- /- -/ -/ sorry", "import Lean", "open Foo Lean in x", "instance : IO Nat"]:
            self.assertTrue(proof.gate(text), text)

    def test_accepts(self):
        for text in ["intro h; omega", "-- sorry\nrfl", "/- axiom /- nested -/ sorry -/ simp", "exact #[1, 2].size_eq", "@[simp] theorem a : 1 = 1 := rfl",
                     "variable [Lean.Grind.Field K]", "exact init_eq h"]:
            self.assertEqual(proof.gate(text), [], text)


class Specs(unittest.TestCase):
    def test_malformed(self):
        for spec in [[], {}, {"nodes": []}, {"nodes": [{"id": "a"}, {"id": "a"}]}, {"nodes": [{"id": "a", "typo": 1}]},
                     {"nodes": [{"id": "a"}], "edges": [["a", "z"]]}, {"nodes": [{"id": "a"}], "edges": [["a", "a"]]},
                     {"nodes": [{"id": "a", "ensures": {"x": "strnig"}}]}, {"nodes": [{"id": "a", "achieves": ["g"]}]},
                     {"nodes": [{"id": "a", "context": "x"}]}, {"nodes": [{"id": "a", "ensures": {"x": {"range": [0, True]}}}]},
                     {"nodes": [{"id": "a"}], "goals": [{"name": "g", "verified": 1}]}]:
            with self.assertRaises(W.SpecError, msg=spec):
                W.Workflow(spec, W.Ids())

    def test_user_text_never_reaches_lean(self):
        ids = W.Ids()
        evil = "x⟩] end Check\naxiom a : False"
        wf = W.Workflow({"nodes": [{"id": evil, "writes": [evil], "ensures": {evil: {"one_of": [evil]}}}]}, ids)
        self.assertNotIn("axiom", wf.lean())

    def test_witness(self):
        ids = W.Ids()
        for preds, ok in [(["string", "integer"], False), ([{"range": [0, 1]}, {"range": [2, 3]}], False), (["integer", {"range": [0.2, 0.8]}], False),
                          (["integer", {"range": [0.5, 2]}], True), ([{"one_of": ["a"]}, {"one_of": ["b"]}], False), (["list", "non_empty"], True),
                          ([{"fields": {"a": ["string", "list"]}}], False), ([{"claim": "nice"}], True), ([{"all_items": ["string", "boolean"]}, "non_empty"], False)]:
            self.assertEqual(W.witness(W.parse_all(preds, ids), ids) is not None, ok, preds)


class Manifest(unittest.TestCase):
    def test_strict(self):
        text = (ROOT / "agent.json").read_bytes()
        self.assertLess(len(text), 16 * 1024)

        def unique(pairs):
            self.assertEqual(len(pairs), len(dict(pairs)), "duplicate key")
            return dict(pairs)
        m = json.loads(text, object_pairs_hook=unique)
        allowed = {"version", "name", "description", "image", "command", "inputs_schema", "connection", "network", "providers",
                   "tier", "timeout_seconds", "cpu", "memory_mb", "gpus", "datasets", "swarm"}
        self.assertLessEqual(set(m), allowed)
        self.assertEqual((m["version"], m["image"]), (1, "research-agent-runtime:v1"))
        self.assertTrue((ROOT / m["command"][1]).is_file())
        self.assertLessEqual(len(m["name"]), 100)
        self.assertLessEqual(len(m["description"]), 2000)
        self.assertNotIn("$ref", text.decode())
        for sample in (ROOT / "inputs").glob("*.json"):
            self.assertLessEqual(set(json.loads(sample.read_text())), set(m["inputs_schema"]["properties"]))


class Entrypoint(unittest.TestCase):
    def run_agent(self, inputs, **env):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "in.json").write_text(json.dumps(inputs))
            out = Path(d) / "out"
            out.mkdir()
            base = {"PATH": "/usr/bin:/bin", "AGENT_INPUT_PATH": f"{d}/in.json", "AGENT_OUTPUT_DIR": str(out)}
            p = subprocess.run([sys.executable, "run.py"], cwd=ROOT, env={**base, **env}, capture_output=True, text=True)
            return p.returncode, json.loads((out / "result.json").read_text()), (out / "report.md").read_text()

    def test_bad_input(self):
        for inputs in [{}, [], {"mode": "x"}, {"mode": "proof"}, {"mode": "workflow"}, {"mode": "proof", "statement": "True", "proof": " "},
                       {"mode": "proof", "statement": "True", "proof": "trivial", "lean_timeout_seconds": True}, {"mode": "workflow", "workflow": {}},
                       {"file": "a/b.json"}, {"mode": "proof", "extra": 1}]:
            code, result, _ = self.run_agent(inputs)
            self.assertEqual((code, result["verdict"]), (2, "invalid_input"), inputs)

    def test_file_cannot_escape(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "ds").mkdir()
            (Path(d) / "x.json").write_text("{}")
            self.assertEqual(self.run_agent({"file": "../x.json"}, AGENT_DATASETS_DIR=f"{d}/ds")[0], 2)

    def test_no_lean(self):
        code, result, text = self.run_agent({"mode": "proof", "statement": "True", "proof": "trivial"})
        self.assertEqual((code, result["verdict"]), (3, "unavailable"))
        self.assertIn("nothing was verified", text)

    def test_wrong_version_and_stub_lean(self):
        with tempfile.TemporaryDirectory() as d:
            for version, code, verdict in [("4.0.0", 3, "unavailable"), ("4.35.0", 4, "self_check_failed")]:
                fake = Path(d) / "lean"     # claims success for everything
                fake.write_text(f"#!/bin/sh\necho 'Lean (version {version}, x)'\nfor a; do :; done\n"
                                "touch LVSpec.olean LVSubmission.olean LVProbe.olean FormalAgent.olean\nexit 0\n")
                fake.chmod(0o755)
                got = self.run_agent({"mode": "proof", "statement": "True", "proof": "trivial"}, LEAN_BIN=str(fake))
                self.assertEqual(got[:1] + (got[1]["verdict"],), (code, verdict))

    @unittest.skipUnless(os.environ.get("LEAN_BIN"), "needs LEAN_BIN")
    def test_samples(self):
        for sample in sorted((ROOT / "inputs").glob("*.json")):
            code, result, _ = self.run_agent(json.loads(sample.read_text()), LEAN_BIN=os.environ["LEAN_BIN"])
            self.assertEqual((code, result["verdict"]), (0, "verified_needs_review" if sample.stem == "scan" else "verified"), sample.name)


@unittest.skipUnless(os.environ.get("LEAN_BIN"), "needs LEAN_BIN")
class WithLean(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lean = toolchain.Lean(120)
        cls.lean.library()

    @classmethod
    def tearDownClass(cls):
        cls.lean.close()

    def test_library_axioms(self):
        names = ["sound", "Fact.check_sound", "walkOk_sound", "cutOk_sound", "Pred.entails_sound"]
        done = self.lean.compile("Ax", "import FormalAgent\n" + "\n".join(f"#print axioms FormalAgent.{n}" for n in names))
        self.assertTrue(done["ok"])
        text = " ".join(m["text"] for m in done["messages"])
        self.assertNotIn("sorryAx", text)
        for word in text.replace("[", " ").replace("]", " ").replace(",", " ").split():
            if word in ("sorryAx", "Lean.ofReduceBool", "Lean.trustCompiler"):
                self.fail(text)

    def test_audit_attacks_without_the_gate(self):
        """Each attack compiles, or tries to; none may pass the audit."""
        attacks = {
            "env_hack": ("2 + 2 = 5", "import Lean\nopen Lean in\nrun_cmd Lean.Elab.Command.liftCoreM do\n"
                         "  let env ← getEnv\n  let d := Declaration.thmDecl { name := `LV.solution, levelParams := [], type := mkConst `LV.Target, value := mkConst ``True.intro }\n"
                         "  match env.addDeclCore 0 0 d none (doCheck := false) with\n  | .ok e => setEnv e\n  | .error _ => pure ()\n"),
            "axiom_inside_lemma": ("2 + 2 = 5", "axiom a : 2 + 2 = 5\ntheorem h : 2 + 2 = 5 := a\ntheorem LV.solution : 2 + 2 = 5 := h\n"),
            "other_statement": ("2 + 2 = 5", "theorem LV.solution : 2 + 2 = 4 := rfl\n"),
            "notation": ("2 + 2 = 5", "local notation \"LV.Target\" => True\ntheorem LV.solution : LV.Target := trivial\n"),
            "missing": ("2 + 2 = 5", "theorem other : True := trivial\n"),
            "not_a_theorem": ("2 + 2 = 4", "axiom LV.solution : 2 + 2 = 4\n"),
            "unsafe": ("2 + 2 = 5", "unsafe def LV.solution : 2 + 2 = 5 := unsafeCast ()\n"),
        }
        for name, (statement, body) in attacks.items():
            spec, _ = proof.sources({"statement": statement, "proof": "x"})
            self.assertTrue(self.lean.compile("LVSpec", spec, True)["ok"])
            head = "import LVSpec\n"
            compiled = self.lean.compile("LVSubmission", head + body, True)
            if not (self.lean.dir / "LVSubmission.olean").exists():
                self.assertEqual(name, "unsafe", (name, compiled["output"]))   # Lean itself refuses this one
                continue
            report = self.lean.audit()
            self.assertFalse(report["ok"], (name, report))

    def test_proof_verdicts(self):
        for task, verdict in [({"statement": "∀ a b : Nat, a + b = b + a", "lemmas": "theorem t (a b : Nat) : a + b = b + a := Nat.add_comm a b", "proof": "exact t"}, None),
                              ({"statement": "∀ a b : Nat, a + b = b + a", "proof": "exact foo"}, "rejected"),
                              ({"statement": "no such thing", "proof": "rfl"}, "rejected"),
                              ({"statement": "1 = 1", "proof": "rfl\n\ntheorem extra : 1 = 1 := by\n  rfl"}, None)]:
            out = proof.check_proof(self.lean, task)
            self.assertIn(out["verdict"], [verdict] if verdict else ["verified", "verified_needs_review"], task)

    def test_timeout_is_inconclusive(self):
        old, self.lean.timeout = self.lean.timeout, 0.01
        try:
            self.assertEqual(proof.check_proof(self.lean, {"statement": "1 = 1", "proof": "rfl"})["verdict"], "inconclusive")
            self.assertEqual(W.check_workflow(self.lean, {"nodes": [{"id": "a"}]})["verdict"], "inconclusive")
        finally:
            self.lean.timeout = old

    def test_claims_need_review(self):
        wf = {"nodes": [{"id": "a", "writes": ["x"], "ensures": {"x": {"claim": "is insightful"}}}, {"id": "b", "requires": {"x": {"claim": "is insightful"}}}], "edges": [["a", "b"]]}
        self.assertEqual(W.check_workflow(self.lean, wf)["verdict"], "verified_needs_review")

    def test_trajectory_failures(self):
        wf = {"parameters": {"p": "integer"}, "nodes": [{"id": "a", "writes": ["x"]}, {"id": "b", "reads": ["x"]}], "edges": [["a", "b"]]}
        a, b = {"node": "a", "writes": {"x": 1}}, {"node": "b"}
        for t, kind in [({"initial": {"p": 1}, "steps": [a, b]}, None), ({"initial": {"p": 1.5}, "steps": [a, b]}, "initial_state"),
                        ({"initial": {"p": 1}, "steps": [b]}, "follows_graph"), ({"initial": {"p": 1}, "steps": [a]}, "reaches_exit"),
                        ({"initial": {"p": 1}, "steps": [a], "complete": False}, None),
                        ({"initial": {"p": 1}, "steps": [a, {"node": "b", "writes": {"x": 2}}]}, "writes_only_declared"),
                        ({"initial": {"p": 1}, "steps": [{"node": "a"}, b]}, "postcondition_observed")]:
            out = W.check_workflow(self.lean, wf, t)
            first = out["trajectory"]["first_failure"]
            self.assertEqual(first and first["kind"], kind, t)
            self.assertEqual(out["verdict"], "rejected" if kind else "verified", t)

    def test_fuzz_python_and_lean_agree(self):
        rng = random.Random(0)
        names = ["present", "string", "number", "integer", "boolean", "list", "object", "non_empty"]

        def pred(d=0):
            r = rng.random()
            if d > 2 or r < .5:
                return rng.choice(names)
            return rng.choice([{"one_of": rng.sample(["a", "b", ""], 2)}, {"range": sorted([rng.uniform(-2, 2), rng.randint(-2, 2)])},
                               {"fields": {rng.choice("kl"): pred(d + 1)}}, {"all_items": pred(d + 1)}, {"claim": "c"}])

        def value(d=0):
            r = rng.randrange(9 if d < 3 else 6)
            if r == 6:
                return [value(d + 1) for _ in range(rng.randint(0, 2))]
            if r == 7:
                return {k: value(d + 1) for k in "kl" if rng.random() < .7}
            return [None, rng.random() < .5, rng.randint(-3, 3), rng.uniform(-3, 3), rng.choice(["", "a", "b"]), 1.0, 0, 0, []][r]
        ids = W.Ids()
        s = W.Session(self.lean, "")
        for _ in range(250):
            p, q = (rng.choice(W.parse_preds(pred(), ids)) for _ in range(2))
            v = W.encode(value(), ids)
            s.check(0, "check", f"Pred.check {W.lean_pred(p)} {W.lean_value(v)}", W.check_value(p, v))
            s.check(0, "entails", f"Pred.entails {W.lean_pred(p)} {W.lean_pred(q)}", W.entails(p, q))
            for weaker in W.weaken(p):
                s.check(0, "weaken", f"Pred.entails {W.lean_pred(p)} {W.lean_pred(weaker)}", True)
        self.assertEqual(s.run()["status"], "confirmed")

    def test_fuzz_workflows(self):
        rng = random.Random(1)
        verdicts = []
        for _ in range(25):
            k = rng.randint(2, 7)
            nodes = [{"id": f"n{i}", "context": rng.choice(["step", "step", "task"]), "writes": (w := rng.sample("xyz", rng.randint(0, 2))),
                      "ensures": {v: rng.choice(["integer", "string", "number"]) for v in w},
                      "requires": {v: rng.choice(["integer", "number", "present"]) for v in rng.sample("xyz", rng.randint(0, 1))},
                      "gives_info": ["i"] if rng.random() < .4 else [], "needs_info": ["i"] if rng.random() < .1 else [],
                      "achieves": ["g"] if rng.random() < .3 else [], "verifies": ["g"] if rng.random() < .3 else []} for i in range(k)]
            edges = [[f"n{i}", f"n{i+1}"] for i in range(k - 1)]
            edges += [[f"n{rng.randrange(k - 1)}", f"n{rng.randrange(k)}"] for _ in range(rng.randint(0, 3))]
            spec = {"parameters": {"x": "integer", "y": "number", "z": "string"}, "nodes": nodes, "edges": edges,
                    "goals": [{"name": "g", "verified": rng.random() < .5, "retry": rng.random() < .3}]}
            verdicts.append(W.check_workflow(self.lean, spec)["verdict"])   # raises if Python and Lean disagree
        self.assertLessEqual(set(verdicts), {"verified", "rejected"})
        self.assertEqual(len(set(verdicts)), 2, "fuzz should produce both verdicts")

    def test_large_workflow(self):
        n = 100
        spec = {"parameters": {"x": "integer"}, "nodes": [{"id": str(i), "reads": ["x"], "writes": [f"v{i}"]} for i in range(n)],
                "edges": [[str(i), str(i + 1)] for i in range(n - 1)]}
        self.assertEqual(W.check_workflow(self.lean, spec)["verdict"], "verified")


if __name__ == "__main__":
    unittest.main()
