"""Offline tests: fake platform subagents and fake model replies. No network, no cost. Run: python tests/test_swarm.py"""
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

import run  # noqa: E402
from ios import bench, labs, llm, pilot  # noqa: E402
from ios.jobs import Jobs  # noqa: E402

TINY = {"rungs": [20, 20, 20], "sizes": {"screen": 8, "val": 8, "test": 8, "stress": 4, "ceiling": 2}}


class FakeSwarm:
    """platform_swarm, with each subagent run as a local process."""

    def __init__(self):
        self.root, self.seen, self.state = Path(tempfile.mkdtemp()), [], {}

    def available(self):
        return True

    def gpu_servers(self):
        return []

    def spawn(self, name, command, files, timeout_seconds, **kw):
        files = Path(files)
        self.seen.append({"name": name, "kw": kw, "eval": (files / "eval.json").read_text(), "job": json.loads((files / "job.json").read_text())})
        out = self.output_dir(name)
        out.mkdir(parents=True)
        p = subprocess.run([sys.executable, str(files / "job.py")], env={**os.environ, "AGENT_OUTPUT_DIR": str(out)}, capture_output=True, text=True)
        self.state[name] = {"id": name, "status": "failed" if p.returncode else "succeeded", "log_tail": p.stdout[-2000:]}

    def wait(self, names, timeout=None):
        yield from (self.state[n] for n in names)

    def output_dir(self, name):
        return self.root / name


def reply(code, title="idea"):
    return f'```json\n{{"title": "{title}", "hypothesis": "h", "assumption": "a"}}\n```\n```python\n{code}\n```'


class Replies:
    """First idea has a bug, which the repair call fixes."""

    def __init__(self):
        self.roles, self.first = [], True

    def __call__(self, role, prompt):
        self.roles.append(role)
        if role == "orchestrator":
            return '{"weights": {"C": 3, "Z": 9, "E": "x"}, "directives": {"C": "more modes"}, "stop": true, "reason": "r"}'
        if role == "critic":
            return "No gain is supported."
        if self.first:
            self.first = False
            return reply(labs.starter("E").replace("return None", "return undefined_name"))
        return reply(labs.starter("E"))


def launch(inputs, swarm=None, replies=None, env=None):
    out = Path(tempfile.mkdtemp())
    (out / "in.json").write_text(json.dumps(inputs))
    with mock.patch.dict(run.PRESETS["smoke"], TINY), mock.patch.dict(os.environ, {"AGENT_INPUT_PATH": str(out / "in.json"), "AGENT_OUTPUT_DIR": str(out), **(env or {})}):
        with mock.patch.object(run, "swarm", swarm or mock.Mock(available=lambda: False)):
            code = run.main(mock=replies)
    return code, out


class EndToEnd(unittest.TestCase):
    def test_pilot_with_fake_platform(self):
        sw, rep = FakeSwarm(), Replies()
        code, out = launch({"labs": ["C", "E"], "llm": "platform", "max_jobs": 14, "seed": 987654}, sw, rep)
        result = json.loads((out / "result.json").read_text())
        state = json.loads((out / "state.json").read_text())
        self.assertEqual(code, 0)
        self.assertIn("job limit", result["stopped_because"])
        self.assertTrue(result["finalists_on_sealed_test"][0]["test"])
        self.assertTrue(any(c.get("repaired") and c.get("screen") for c in state["candidates"]), "the buggy idea was repaired")
        self.assertEqual(state["orchestrator"]["weights"], {"C": 3.0})                # unknown labs and bad values are dropped
        self.assertEqual(result["critic"], "No gain is supported.")
        for job in sw.seen:                                                          # the answers never leave the parent
            self.assertNotIn("mu_U", job["eval"])
            self.assertNotEqual(job["job"]["seed"], 987654)
            self.assertEqual((job["kw"]["agent"], job["kw"]["connection"]), ("inverse-operator-swarm-worker", "none"))
        tests = [j for j in sw.seen if '"test"' in j["eval"]]
        self.assertEqual(len(tests), len(result["finalists_on_sealed_test"]), "the sealed test set is used once per finalist")
        # resume: the same benchmark and candidates come back, and starters are not run again
        data = Path(tempfile.mkdtemp())
        (data / "old").mkdir()
        (data / "old" / "state.json").write_text((out / "state.json").read_text())
        _, out2 = launch({"labs": ["C", "E"], "llm": "none", "resume_dataset": "old"}, env={"AGENT_DATASETS_DIR": str(data)})
        again = json.loads((out2 / "state.json").read_text())
        self.assertEqual(again["seed"], 987654)
        self.assertEqual([c["id"] for c in again["candidates"]], [c["id"] for c in state["candidates"]])


class Money(unittest.TestCase):
    def test_cap_is_never_passed(self):
        ledger = llm.Ledger(10.0)
        client = llm.LLM(ledger, {"researcher": "claude-opus-5-5"})
        calls = []
        with mock.patch.object(llm, "raw_call", lambda *a: calls.append(1) or {"text": "x", "usd": 0.4, "tokens": 1}):
            with self.assertRaises(llm.BudgetExceeded):
                for _ in range(99):
                    client.call("researcher", "p" * 3000)
            client.call("critic", "p")                                               # money was kept back for the final audit
        self.assertLessEqual(ledger.spent, 10.0)
        self.assertGreater(len(calls), 2)
        self.assertAlmostEqual(ledger.reserved, 0.0)

    def test_codex_tokens_are_priced(self):
        events = [{"type": "item.completed", "item": {"type": "agent_message", "text": "hi"}},
                  {"type": "turn.completed", "usage": {"input_tokens": 1_000_000, "cached_input_tokens": 500_000, "output_tokens": 100_000}}]
        with mock.patch.dict(os.environ, {"AGENT_PROVIDER": "codex", "AGENT_PLAN_TIER": "sol"}), \
                mock.patch.object(llm, "_cli", lambda *a, **k: "\n".join(map(json.dumps, events))):
            r = llm.raw_call("p", None, 5, tempfile.mkdtemp())
        self.assertEqual(r["text"], "hi")
        self.assertAlmostEqual(r["usd"], 0.5 * 2 + 0.1 * 10 + 0.5 * 0.2)

    def test_unknown_models_are_assumed_expensive(self):
        self.assertEqual(llm.price("mystery-model"), llm.UNKNOWN)

    def test_usage_limit_pauses_instead_of_ending(self):
        p = pilot.Pilot.__new__(pilot.Pilot)
        p.llm_errors, p.paused_until, p.stop_reason, p.log = 0, 0, None, lambda t: None
        p.finish(("idea",), mock.Mock(result=mock.Mock(side_effect=llm.LLMError("usage limit"))))
        self.assertEqual((p.llm_errors, p.stop_reason), (0, None))
        self.assertGreater(p.paused_until, 0)


class Scoring(unittest.TestCase):
    def test_bad_predictions_score_badly_but_do_not_crash(self):
        cases = [bench.plain_case((bench.gym.REGIMES[0], s, "")) for s in range(3)]
        truth = [c["inst"]["mu_U"].tolist() for c in cases]
        self.assertEqual(bench.grade(cases, truth)["error"], 0.0)
        self.assertGreater(bench.grade(cases, [truth[0], [None] * len(truth[1]), [1.0]])["error"], 6)
        with self.assertRaises(ValueError):
            bench.grade(cases, truth[:2])

    def test_code_check(self):
        self.assertIn("SyntaxError", pilot.check_code("def fit(:"))
        self.assertIn("predict", pilot.check_code("def fit(ctx): pass"))
        for lab in labs.LABS:
            self.assertIsNone(pilot.check_code(labs.starter(lab)))

    def test_torch_code_is_refused_without_a_gpu(self):
        r = Jobs(FakeSwarm()).run("import nets", {}, seconds=1, seed=1, regimes=[], weights=[])
        self.assertTrue(r["infra"])


class Manifests(unittest.TestCase):
    def test_manifests(self):
        allowed = {"version", "name", "description", "image", "command", "inputs_schema", "connection", "network", "providers", "tier",
                   "timeout_seconds", "cpu", "memory_mb", "gpus", "datasets", "swarm"}
        for name in ("inverse-operator-swarm", "inverse-operator-swarm-worker"):
            text = (ROOT.parent / name / "agent.json").read_text(encoding="utf-8")
            data = json.loads(text)
            self.assertLessEqual(set(data), allowed)
            self.assertLess(len(text.encode()), 16384)
            self.assertTrue(data["network"] != "provider" or data["connection"] == "required", "platform rule")
            self.assertLessEqual(len(data["name"]), 100)
            self.assertLessEqual(len(data["description"]), 2000)
        schema = json.loads((ROOT / "agent.json").read_text(encoding="utf-8"))["inputs_schema"]["properties"]
        for path in (ROOT / "inputs").glob("*.json"):
            self.assertLessEqual(set(json.loads(path.read_text())), set(schema))


if __name__ == "__main__":
    unittest.main(verbosity=2)
