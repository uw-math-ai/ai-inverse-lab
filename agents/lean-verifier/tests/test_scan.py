"""Scan mode and agents/shared/lean_verify.py. Lean tests need LEAN_BIN."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT.parent / "shared")]
import lean_verify  # noqa: E402
import platform_swarm  # noqa: E402
from leanverifier import scan, toolchain  # noqa: E402

LEAN = os.environ.get("LEAN_BIN")
F = "```lean\n%s\n```\n"
OK, BAD = "theorem t (a b : Nat) : a + b = b + a := by omega", "theorem t (a b : Nat) : a + b = b + a := by rfl"


class Finding(unittest.TestCase):
    def names(self, text, file="a.md"):
        return [(p["kind"], scan.normalize(p["code"])[1]) for p in scan.collect([(file, text)])]

    def test_found(self):
        for text, file, want in [
                (F % OK, "a.md", [("block", ["t"])]), ("~~~lean4\n" + OK + "\n~~~", "a.md", [("block", ["t"])]),
                ("```\n" + OK + "\n```", "a.md", [("block", ["t"])]), ("```lean\n" + OK, "a.md", [("cut_off", ["t"])]),
                ("````markdown\nSee\n" + F % OK + "````\n", "a.md", [("block", ["t"])]),
                ("> ```lean\n> " + OK + "\n> ```\n", "a.md", [("block", ["t"])]),
                ("So we have\n\n" + OK + "\n\nwhich is nice.", "a.md", [("loose", ["t"])]),
                ("\\begin{lstlisting}[language=Lean]\n" + OK + "\n\\end{lstlisting}", "a.tex", [("block", ["t"])]),
                (json.dumps([{"m": {"content": F % OK}}]), "a.json", [("block", ["t"])]),
                ("starting\n" + json.dumps({"c": F % OK}) + "\nplain\n" + F % OK, "a.log", [("block", ["t"])] * 2),
                (OK + "\n\nexample : 1 = 1 := rfl", "a.lean", [("block", ["t", "LVExample1"])]),
                (F % "open Nat in theorem q : 1 = 1 := rfl", "a.md", [("block", ["q"])]),
                (F % "theorem u.{v} (α : Type v) : True := trivial", "a.md", [("block", ["u"])])]:
            self.assertEqual(self.names(text, file), want, text)

    def test_not_found(self):
        for text in ["The theorem of calculus holds.", "theorem of Gauss says so", "```python\nx = 1\n```", "Lemma 3 is used.", ""]:
            self.assertEqual(self.names(text), [], text)

    def test_normalize(self):
        code, names, imports = scan.normalize('/-- says "hi" -/\nlemma a : 1 = 1 := rfl -- sorry\n#print axioms a\nexample : 1 = 1 := rfl')
        self.assertEqual((names, imports), (["a", "LVExample1"], False))
        self.assertNotIn('"', code)
        self.assertNotIn("sorry", code)
        self.assertEqual(scan.strip(code), code)
        self.assertTrue(scan.normalize("import Mathlib\ntheorem a : True := trivial")[2])

    def test_header(self):
        self.assertEqual(scan.header("theorem t (n : Nat := 1) : n = n := rfl", "t"), "(n : Nat := 1) : n = n")
        self.assertEqual(scan.header("theorem t2 : True := trivial", "t"), "")

    def test_large_text_is_fast(self):
        big = ("theorem words without code\n" * 20000) + F % OK
        with self.subTest("scan"):
            self.assertEqual(self.names(big), [("block", ["t"])])
        self.assertTrue(lean_verify.has_lean(big))


class Helper(unittest.TestCase):
    def test_without_swarm(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"AGENT_OUTPUT_DIR": d}):
            os.environ.pop("AGENT_SWARM_REQUESTS", None)
            self.assertEqual(lean_verify.verify_captured()["verdict"], "no_proofs_found")
            self.assertFalse(lean_verify.capture("no formal text here"))
            self.assertFalse(lean_verify.capture(None))
            self.assertTrue(lean_verify.capture(F % OK, "critic"))
            for result in (lean_verify.verify_captured(), lean_verify.verify_text(F % OK), lean_verify.verify_proof("True", "trivial")):
                self.assertEqual(result["verdict"], "unavailable")
                self.assertFalse(lean_verify.proved(result))
            lines = (Path(d) / "lean_proofs" / "captured.jsonl").read_text().splitlines()
            self.assertEqual(json.loads(lines[0]), {"source": "critic", "text": F % OK})

    def test_capture_limit_is_visible(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"AGENT_OUTPUT_DIR": d}), mock.patch.object(lean_verify, "MAX_CAPTURE", 10):
            self.assertFalse(lean_verify.capture(F % OK, "critic"))
            self.assertTrue((Path(d) / "lean_proofs" / "NOT_CAPTURED.txt").is_file())

    def test_never_raises(self):
        env = {k: v for k, v in os.environ.items() if k != "AGENT_OUTPUT_DIR"}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertFalse(lean_verify.capture(F % OK))
            self.assertEqual(lean_verify.verify_captured()["verdict"], "unavailable")

    def fake(self, status, result):
        """Stand-in for the platform that returns a fixed outcome."""
        d = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(d))
        if result is not None:
            (Path(d) / "result.json").write_text(json.dumps(result))
        seen = {}
        for name, value in {"available": lambda: True, "spawn": lambda cid, **k: seen.update(k), "output_dir": lambda c: Path(d),
                            "wait": lambda ids, timeout=None: iter([{"id": ids[0], "status": status, "error": "e"}])}.items():
            p = mock.patch.object(platform_swarm, name, value)
            p.start()
            self.addCleanup(p.stop)
        return seen

    def test_failed_children_prove_nothing(self):
        for status, result in [("rejected", None), ("cancelled", {"verdict": "verified"}), ("failed", {"verdict": "verified"}), ("succeeded", None)]:
            seen = self.fake(status, result)
            out = lean_verify.verify_text(F % OK)
            self.assertEqual(out["verdict"], "unavailable", status)
            self.assertEqual((seen["agent"], seen["connection"]), ("lean-verifier", "none"))


class Entrypoint(unittest.TestCase):
    def test_bad_scan_input(self):
        for inputs in [{"mode": "scan"}, {"mode": "scan", "folder": "x"}, {"mode": "scan", "text": 3}, {"mode": "scan", "text": "a", "max_pieces": 0}]:
            self.assertEqual(run_agent(inputs)[0], 2, inputs)
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "ds").mkdir()
            (Path(d) / "secret").mkdir()
            for folder in ("../secret", ".", "ds/../../secret"):
                self.assertEqual(run_agent({"mode": "scan", "folder": folder}, AGENT_DATASETS_DIR=f"{d}/ds")[0], 2, folder)


def run_agent(inputs, parent=None, output=None, **env):
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "in.json").write_text(json.dumps(inputs))
        out = Path(output or Path(d) / "out")
        out.mkdir(exist_ok=True)
        base = {"PATH": "/usr/bin:/bin", "AGENT_INPUT_PATH": f"{d}/in.json", "AGENT_OUTPUT_DIR": str(out), **env}
        if parent:
            base["AGENT_PARENT_FILES_DIR"] = str(parent)
        p = subprocess.run([sys.executable, "run.py"], cwd=ROOT, env=base, capture_output=True, text=True)
        return p.returncode, json.loads((out / "result.json").read_text())


@unittest.skipUnless(LEAN, "needs LEAN_BIN")
class WithLean(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lean = toolchain.Lean(120)

    @classmethod
    def tearDownClass(cls):
        cls.lean.close()

    def scan(self, text, file="a.md", **k):
        out = scan.check_all(self.lean, [(file, text)], **k)
        return out["verdict"], [p["status"] for p in out["pieces"]]

    def test_verdicts(self):
        vac = "theorem v (n : Nat) (h : n < n) : n = 37 := by omega"
        for text, want in [
                (F % OK, ("verified_needs_review", ["verified"])),
                (F % BAD, ("rejected", ["failed"])),
                (F % BAD + F % OK, ("verified_needs_review", ["superseded", "verified"])),
                # Same name but a weaker statement: the failure must stay visible.
                (F % "theorem t : 1 = 2 := by rfl" + F % "theorem t : 1 = 1 := by rfl", ("rejected", ["failed", "verified"])),
                (F % OK + F % BAD, ("rejected", ["verified", "failed"])),
                (F % "omega", ("partial", ["unclear"])),
                (F % "def d := 1", ("no_proofs_found", ["no_theorem"])),
                ("```lean\ntheorem t : 1 = 1 := by\n  hav", ("partial", ["unclear"])),
                (F % "theorem t (a b : Int) (h : a < b) : a ≤ b := by linarith", ("partial", ["unsupported"])),
                (F % 'theorem t : 1 = 2 := by\n  run_tac dbg_trace "x"', ("partial", ["refused"])),
                (F % vac, ("verified_needs_review", ["verified"])),
                ("nothing", ("no_proofs_found", []))]:
            self.assertEqual(self.scan(text), want, text)
        out = scan.check_all(self.lean, [("a.md", F % vac)])
        self.assertTrue(out["pieces"][0]["theorems"][0]["vacuous"])

    def test_false_things_never_verify(self):
        for code in ["theorem t : 1 = 2 := by decide", "theorem t : False := t", "set_option debug.skipKernelTC true\ntheorem t : 1 = 2 := rfl",
                     "theorem t : 1 = 2 := by native_decide", "unsafe def f : False := f\ntheorem t : False := f", "theorem t : 1 = 2 := by exact?",
                     "variable (h : 1 = 2)\ninclude h in\ntheorem t : 1 = 3 := by contradiction", "partial def f : Nat → False := f\ntheorem t : False := f 0",
                     "theorem Nat.add_comm : 1 = 2 := rfl", "/- -/ theorem t : 1 = 2 := /- \" -/ sorry /- \" -/"]:
            out = scan.check_all(self.lean, [("a.lean", code)])
            for p in out["pieces"]:
                for t in p["theorems"]:
                    self.assertNotIn(t["statement"], ("False", "(1 : Nat) = (2 : Nat)", "(1 : Nat) = (3 : Nat)"), code)

    def test_audit_without_the_gate(self):
        hack = ("import Lean\nopen Lean in\nrun_cmd Lean.Elab.Command.liftCoreM do\n  let env ← getEnv\n"
                "  let d := Declaration.thmDecl { name := `t, levelParams := [], type := mkConst ``False, value := mkConst ``True.intro }\n"
                "  match env.addDeclCore 0 0 d none (doCheck := false) with\n  | .ok e => setEnv e\n  | .error _ => pure ()\n")
        self.lean.compile("LVSpec", scan.SPEC, True)
        for source, why in [(hack, "kernel replay failed"), ("import LVSpec\naxiom t : False\n", "declares axiom"),
                            ("import LVSpec\ntheorem t : 2 + 2 = 4 := by native_decide\n", "axiom")]:
            self.lean.compile("LVSubmission", source, True)
            self.assertTrue((self.lean.dir / "LVSubmission.olean").exists(), source)
            report = self.lean.audit("AuditAll.lean")
            self.assertFalse(report["ok"], report)
            self.assertIn(why, report["reason"])

    def test_limits_are_reported(self):
        self.assertEqual(self.scan(F % OK + F % "theorem u : 1 = 1 := rfl", max_pieces=1), ("partial", ["verified", "not_checked"]))
        self.assertEqual(self.scan(F % OK, budget=-1), ("partial", ["not_checked"]))
        self.assertEqual(scan.check_all(self.lean, [], ["big.md"])["verdict"], "partial")

    def test_timeout_is_inconclusive(self):
        old, self.lean.timeout = self.lean.timeout, 0.01
        try:
            self.assertEqual(self.scan(F % OK), ("partial", ["inconclusive"]))
        finally:
            self.lean.timeout = old

    def test_dataset_folder(self):
        with tempfile.TemporaryDirectory() as d:
            run = Path(d) / "some-run" / "artifacts"
            run.mkdir(parents=True)
            (run / "REPORT.md").write_text(F % OK)
            (run / "data.bin").write_bytes(b"\0")
            code, result = run_agent({"mode": "scan", "folder": "some-run"}, AGENT_DATASETS_DIR=d, LEAN_BIN=LEAN)
            self.assertEqual((code, result["verdict"], result["pieces"][0]["where"]), (0, "verified_needs_review", "artifacts/REPORT.md line 2"))

    def test_from_another_agent(self):
        """The helper's own files go through the real entrypoint, as a subagent would run them."""
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "results"

            def spawn(cid, **k):
                self.assertEqual((k["agent"], k["connection"]), ("lean-verifier", "none"))
                self.code = run_agent({}, parent=k["files"], output=out, LEAN_BIN=LEAN)[0]
            with mock.patch.dict(os.environ, {"AGENT_OUTPUT_DIR": f"{d}"}), mock.patch.multiple(
                    platform_swarm, available=lambda: True, spawn=spawn, output_dir=lambda c: out,
                    wait=lambda ids, timeout=None: iter([{"status": "succeeded" if self.code == 0 else "failed"}])):
                lean_verify.capture(F % OK, "researcher")
                lean_verify.capture("Wait:\n" + F % "theorem wrong : 2 + 2 = 5 := by rfl", "critic")
                result = lean_verify.verify_captured()
                self.assertEqual((result["verdict"], [p["status"] for p in result["pieces"]]), ("rejected", ["verified", "failed"]))
                self.assertIn("wrong: failed", lean_verify.feedback(result))
                self.assertTrue((Path(d) / "lean_proofs" / result["child_id"] / "report.md").is_file())
                good = lean_verify.verify_proof("∀ a b : Nat, a + b = b + a", "intro a b\nomega")
                self.assertTrue(lean_verify.proved(good), good)
                self.assertFalse(lean_verify.proved(lean_verify.verify_proof("∀ a b : Nat, a + b = a", "omega")))


if __name__ == "__main__":
    unittest.main()
