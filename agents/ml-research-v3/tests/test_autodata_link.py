"""The autodata connection of agents/ml-research-v3 (no paid model calls, no network).

    cd agents/ml-research-v3 && python -m unittest tests.test_autodata_link -v

* the plug-in simulator examples/autodata_fpt_simulator.py reproduces autodata's own forward map
  (agents/shared/autodata_core/forward.py) and is bit-identical across batch partitions (the V3 certificate);
* an accepted instance passed as the autodata.item input: V3 runs offline on it and certifies its export;
* the autodata subagent through a local fake of the platform's swarm files: the free autodata-inverse agent,
  and autodata-inverse-llm on a sol account pointed at a local fake OpenRouter server (its replies hold no
  spec, so the agent falls back to its rule-based challenger, which still exercises the connection);
* the orchestrator's data tool (AutodataTool, actions generate_data / benchmark): the offline policy requests a
  development batch, benchmarks the executed arms on it, requests a sealed test batch, has an early stop refused
  (min_wall_fraction), and the exported model is evaluated once on the sealed instances;
* failures: no subagents, no sol account approved, preset autodata_fpt without the input, bad options.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import HTTPServer
from pathlib import Path

sys.dont_write_bytecode = True
AGENT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AGENT))
sys.path.insert(0, str(AGENT / "tests"))
sys.path.insert(0, str(AGENT.parent / "shared"))

import numpy as np  # noqa: E402

from test_platform_agent import FakeOpenRouter, FakeSwarmPlatform, run_and_diff, run_agent  # noqa: E402

CHILD_INPUTS = {"scenario_ids": ["paper9_grid"], "max_rounds": 8}
SMALL = {"data": {"n_train": 400, "n_val": 100, "n_test": 100}, "literature": {"enabled": False},
         "program": {"max_actions": 6, "min_wall_fraction": 0}, "budget": {"wall_seconds": 400, "compute_seconds": 120},
         "execution": {"bootstrap": 50}}
NO_TOOL = {"enabled": False}


def autodata_item() -> dict:
    """One accepted instance, from a real run of the free agents/autodata-inverse (about a second)."""
    tmp = Path(tempfile.mkdtemp(prefix="mlh3_autodata_"))
    (tmp / "out").mkdir()
    (tmp / "in.json").write_text(json.dumps(CHILD_INPUTS), encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("AGENT_", "OPENROUTER_"))}
    env.update(AGENT_INPUT_PATH=str(tmp / "in.json"), AGENT_OUTPUT_DIR=str(tmp / "out"), PYTHONDONTWRITEBYTECODE="1")
    subprocess.run([sys.executable, "run.py"], cwd=AGENT.parent / "autodata-inverse", env=env, check=True,
                   capture_output=True, timeout=300)
    return json.loads((tmp / "out" / "dataset.jsonl").read_text(encoding="utf-8").splitlines()[0])


class FakeAgentSwarm(FakeSwarmPlatform):
    """FakeSwarmPlatform that also runs agents/autodata-inverse[-llm] children with their inputs. The LLM agent
    needs a sol account (connection auto with tier sol, or a named account); ``sol_url`` stands in for it."""

    def __init__(self, root: Path, sol_url=None):
        self.sol_url = sol_url
        super().__init__(root, [sys.executable], approve_gpu=False)

    def _run_child(self, request):
        if not str(request.get("agent", "")).startswith("autodata"):
            return super()._run_child(request)
        cid, agent = request["id"], request["agent"]
        llm = agent == "autodata-inverse-llm"
        if llm and not (self.sol_url and (request.get("tier") == "sol" or request.get("connection") != "auto")):
            self.errors.append({"id": cid, "error": "no approved account on tier sol"})
            self._write_status()
            return
        self.spawned.append(request)
        self._write_status()
        out = self.dirs["results"] / cid / "output"
        out.mkdir(parents=True)
        inputs = self.root / f"{cid}_inputs.json"
        inputs.write_text(json.dumps(request.get("inputs") or {}), encoding="utf-8")
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("AGENT_", "OPENROUTER_", "MLH_", "OMP_", "HTTP"))}
        env.update(AGENT_INPUT_PATH=str(inputs), AGENT_OUTPUT_DIR=str(out), AGENT_SWARM_CHILD_ID=cid,
                   PYTHONDONTWRITEBYTECODE="1")
        if llm:
            env.update(AGENT_PROVIDER="openrouter", OPENROUTER_BASE_URL=self.sol_url, OPENROUTER_API_KEY="sol-key",
                       AGENT_PLAN_TIER="sol", NO_PROXY="127.0.0.1")
        proc = subprocess.run([sys.executable, "run.py"], cwd=AGENT.parent / agent, env=env, capture_output=True,
                              text=True, timeout=request.get("timeout_seconds"))
        status = "succeeded" if proc.returncode == 0 else "failed"
        error = None if status == "succeeded" else f"exit {proc.returncode}"
        (self.dirs["results"] / cid / "result.json").write_text(json.dumps({"status": status, "error": error}),
                                                                encoding="utf-8")
        child = {"id": cid, "status": status, "server": "doppio", "delivered": True, "error": error,
                 "log_tail": (proc.stdout + proc.stderr)[-2000:]}
        (self.dirs["children"] / f"{cid}.json").write_text(json.dumps(child), encoding="utf-8")


class Simulator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import autodata_link
        from mlharness.simulators import get_simulator
        cls.item = autodata_item()
        cls.sim = get_simulator(autodata_link.simulator_config(cls.item, autodata_link.validate({"item": cls.item})))

    def test_matches_autodata_forward(self):
        from autodata_core.forward import InverseProblem, first_passage
        a = self.item["arrays"]
        U = [x for x in range(len(a["mu_true"])) if x not in a["B"]]
        fwd = self.sim.forward_model()
        r = fwd(np.array([[a["mu_true"][x] for x in U]]))[0]
        np.testing.assert_allclose(r, a["r_exact"], rtol=0, atol=1e-14)
        info = self.sim.problem_info()
        prob = InverseProblem(a["W"], a["mu_true"], a["B"], a["q"], a["dt"], a["T"])
        for th in np.random.default_rng(0).uniform(info["lower"], info["upper"], size=(5, len(U))):
            np.testing.assert_allclose(fwd(th[None])[0], first_passage(prob, prob.full_mu(list(th))), rtol=0,
                                       atol=1e-14)

    def test_batch_partition_bit_identical(self):
        info = self.sim.problem_info()
        th = np.random.default_rng(1).uniform(info["lower"], info["upper"], size=(300, len(info["lower"])))
        fwd = self.sim.forward_model()
        whole = fwd(th)
        self.assertTrue(np.array_equal(np.concatenate([fwd(th[:1]), fwd(th[1:37]), fwd(th[37:])]), whole))

    def test_generate(self):
        X, y = self.sim.generate(200, 3)
        a = self.item["arrays"]
        self.assertEqual(X.shape, (200, a["T"] * len(a["B"]) ** 2))
        self.assertEqual(y.shape, (200, len(a["mu_true"]) - len(a["B"])))
        self.assertTrue(np.isfinite(X).all() and (X >= 0).all() and (X <= 1).all())
        info = self.sim.problem_info()
        self.assertTrue((y >= np.array(info["lower"])).all() and (y <= np.array(info["upper"])).all())
        X2, _ = self.sim.generate(200, 3)
        self.assertTrue(np.array_equal(X, X2))


class ItemInput(unittest.TestCase):
    def test_offline_run_on_item(self):
        proc, result, tmp, created = run_and_diff({"llm": "none", "autodata": {"item": autodata_item()},
                                                   "spec": SMALL})
        self.assertEqual(proc.returncode, 0, proc.stdout[-3000:] + proc.stderr[-3000:])
        self.assertEqual((result["status"], result["preset"]), ("ok", "autodata_fpt"))
        self.assertEqual(result["autodata"]["source"], "autodata.item input")
        self.assertTrue(result["autodata"]["item_id"].startswith("paper9_grid__"))
        self.assertTrue(result["final"]["certified"], json.dumps(result["final"]))
        self.assertIn("autodata_item.json", os.listdir(tmp / "out"))
        self.assertTrue(json.loads((tmp / "out" / "spec.json").read_text())["problem"].startswith("Vertex-centrality"))
        self.assertEqual(created, [])


class Subagent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), FakeOpenRouter)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def run_with(self, fake, autodata):
        try:
            return run_and_diff({"llm": "none", "autodata": autodata, "spec": SMALL}, fake.env())
        finally:
            fake.stop.set()

    def test_free_autodata_subagent(self):
        fake = FakeAgentSwarm(Path(tempfile.mkdtemp(prefix="mlh3_swarm_")))
        proc, result, tmp, created = self.run_with(fake, {"agent": "autodata-inverse", "inputs": CHILD_INPUTS,
                                                          "tool": NO_TOOL})
        self.assertEqual(proc.returncode, 0, proc.stdout[-3000:] + proc.stderr[-3000:])
        self.assertEqual(result["status"], "ok")
        (req,) = fake.spawned
        self.assertEqual((req["agent"], req["connection"]), ("autodata-inverse", "none"))
        self.assertEqual(req["inputs"]["scenario_ids"], ["paper9_grid"])
        self.assertLessEqual(req["inputs"]["time_budget_seconds"], 1800)
        ad = result["autodata"]
        self.assertEqual((ad["status"], ad["agent"], ad["items"]), ("succeeded", "autodata-inverse", 1))
        files = set(os.listdir(tmp / "out"))
        for name in ("autodata_report.md", "autodata_result.json", "autodata_dataset.jsonl", "autodata_item.json"):
            self.assertIn(name, files)
        self.assertTrue(result["final"]["certified"])
        self.assertEqual(created, [])

    def test_llm_autodata_subagent_on_sol(self):
        fake = FakeAgentSwarm(Path(tempfile.mkdtemp(prefix="mlh3_swarm_")), sol_url=self.url)
        proc, result, tmp, _ = self.run_with(fake, {"inputs": CHILD_INPUTS, "tool": NO_TOOL})
        self.assertEqual(proc.returncode, 0, proc.stdout[-3000:] + proc.stderr[-3000:])
        (req,) = fake.spawned
        self.assertEqual((req["agent"], req["connection"], req["tier"]), ("autodata-inverse-llm", "auto", "sol"))
        self.assertEqual(result["autodata"]["agent"], "autodata-inverse-llm")
        self.assertGreaterEqual(result["autodata"]["items"], 1)
        child = json.loads((tmp / "out" / "autodata_result.json").read_text(encoding="utf-8"))
        self.assertEqual((child["agent"], child["challenger"]), ("llm", "llm"))     # the model challenger ran
        self.assertTrue(result["final"]["certified"])

    def test_llm_autodata_without_sol_account(self):
        fake = FakeAgentSwarm(Path(tempfile.mkdtemp(prefix="mlh3_swarm_")))
        proc, result, _, _ = self.run_with(fake, {"inputs": CHILD_INPUTS})
        self.assertEqual(proc.returncode, 1, proc.stdout[-2000:])
        self.assertEqual(result["status"], "autodata_failed")
        self.assertIn("sol account", result["error"])


class DataTool(unittest.TestCase):
    def test_orchestrator_generates_benchmarks_and_seals_test_data(self):
        fake = FakeAgentSwarm(Path(tempfile.mkdtemp(prefix="mlh3_swarm_")))
        spec = json.loads(json.dumps(SMALL))
        spec["program"].update(max_actions=14, min_wall_fraction=0.99, max_refused_stops=1)
        try:
            proc, result, tmp, created = run_and_diff(
                {"llm": "none", "spec": spec,
                 "autodata": {"agent": "autodata-inverse", "inputs": CHILD_INPUTS, "tool": {"max_instances": 2}}},
                fake.env())
        finally:
            fake.stop.set()
        self.assertEqual(proc.returncode, 0, proc.stdout[-3000:] + proc.stderr[-3000:])
        self.assertEqual(created, [])
        # the first autodata run picks the primary instance; the orchestrator then starts two more
        self.assertEqual([r["id"] for r in fake.spawned], ["autodata", "autodata-gen-d01", "autodata-gen-d02"])
        for req, seed in zip(fake.spawned[1:], (1000, 2000)):
            self.assertEqual((req["agent"], req["connection"]), ("autodata-inverse", "none"))
            self.assertEqual((req["inputs"]["scenario_ids"], req["inputs"]["seed"]), (["paper9_grid"], seed))
        batches = {b["batch_id"]: b for b in result["data_tool"]["batches"]}
        self.assertEqual({k: (b["purpose"], b["status"]) for k, b in batches.items()},
                         {"D01": ("development", "ready"), "D02": ("test", "ready")})
        trace = json.loads((tmp / "out" / "research_trace_v3.json").read_text(encoding="utf-8"))
        types = [(a["type"], a["status"]) for a in trace["actions"]]
        self.assertIn(("generate_data", "complete"), types)
        self.assertIn(("benchmark", "complete"), types)
        refused = [a for a in trace["actions"] if a["type"] == "stop" and a["status"] == "rejected"]
        self.assertEqual(len(refused), 1)
        self.assertIn("stop refused", refused[0]["error"])
        (bench,) = trace["benchmarks"]
        self.assertEqual(bench["batch_id"], "D01")
        self.assertTrue(bench["results"] and all(r["status"] == "ok" for r in bench["results"]), bench["results"])
        for s in bench["summary"].values():
            self.assertIsNotNone(s["generated_mean"])
        final = json.loads((tmp / "out" / "v3_final.json").read_text(encoding="utf-8"))
        gt = final["generated_test"]
        self.assertNotIn("error", gt)
        rows = [row for b in gt["batches"] for row in b["instances"]]
        self.assertTrue(rows)
        for row in rows:
            self.assertTrue(row["instance_id"].startswith("D02/"))
            self.assertIn("rel_l2", row["export"])
        self.assertTrue(result["final"]["certified"])
        report = (tmp / "out" / "report.md").read_text(encoding="utf-8")
        self.assertIn("## Generated data", report)
        self.assertIn("Sealed generated test", report)
        self.assertTrue((tmp / "out" / "autodata_generated" / "D01" / "report.md").is_file())

    def test_duplicates_of_known_instances_are_dropped(self):
        import autodata_link

        class StubSwarm:
            def __init__(self, root):
                self.root, self.spawned = root, []

            def spawn(self, cid, **kw):
                self.spawned.append((cid, kw))

            def wait(self, ids, timeout=None):
                yield {"id": ids[0], "status": "succeeded", "delivered": True}

            def output_dir(self, cid):
                return self.root / cid

            def cancel(self, cid):
                pass

        root = Path(tempfile.mkdtemp(prefix="mlh3_stub_"))
        primary = autodata_item_stub()
        other = json.loads(json.dumps(primary))
        other["arrays"]["mu_true"] = [1, 2, 1]
        for cid in ("autodata-gen-d01", "autodata-gen-d02"):
            (root / cid).mkdir()
            (root / cid / "dataset.jsonl").write_text(
                "".join(json.dumps(dict(it, item_id=f"i{n}")) + chr(10) for n, it in enumerate((primary, other))),
                encoding="utf-8")
        swarm = StubSwarm(root)
        tool = autodata_link.AutodataTool(swarm, autodata_link.validate({"item": primary}), root / "out",
                                          root / "work", {"n_train": 60, "n_val": 20}, 0, deadline=1e12,
                                          seen=[autodata_link.fingerprint(primary)])
        first = tool.wait(tool.request({"purpose": "development"})["batch_id"], 0)
        self.assertEqual(([i["item_id"] for i in first["instances"]], first["duplicates_dropped"]), (["i1"], 1))
        second = tool.wait(tool.request({"purpose": "test", "inputs": {"seed": 5}})["batch_id"], 0)
        self.assertEqual((second["status"], second["duplicates_dropped"]), ("failed", 2))
        self.assertIn("duplicate", second["error"])
        self.assertEqual([kw["inputs"]["seed"] for _, kw in swarm.spawned], [1000, 5])
        ds = tool.dataset(first["instances"][0]["instance_id"])
        with np.load(ds["data_path"]) as z:
            self.assertEqual((z["X_train"].shape, z["y_val"].shape), ((60, 3), (20, 2)))
        with self.assertRaises(ValueError):
            tool.request({"purpose": "other"})

    def test_tool_options(self):
        import autodata_link
        o = autodata_link.validate({"item": autodata_item_stub()})
        self.assertEqual(o["tool"], autodata_link.TOOL_DEFAULTS)
        self.assertFalse(autodata_link.validate({"tool": False})["tool"]["enabled"])
        for bad in ({"tool": {"max_requests": 0}}, {"tool": {"x": 1}}, {"tool": {"max_concurrent": 9}},
                    {"tool": {"enabled": "yes"}}, {"tool": 3}):
            with self.assertRaises(ValueError, msg=bad):
                autodata_link.validate(bad)


def autodata_item_stub() -> dict:
    W = [[0, 1, 0], [1, 0, 1], [0, 1, 0]]
    return {"arrays": {"W": W, "mu_true": [1, 1, 1], "B": [0], "q": [0, 0, 0], "dt": 0.1, "T": 3, "N": 100}}


class Failures(unittest.TestCase):
    def test_no_subagents(self):
        proc, result, _ = run_agent({"llm": "none", "autodata": {"inputs": CHILD_INPUTS}})
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(result["status"], "autodata_failed")
        self.assertIn("autodata.item", result["error"])

    def test_preset_needs_input(self):
        proc, result, _ = run_agent({"llm": "none", "preset": "autodata_fpt"})
        self.assertEqual(proc.returncode, 2)
        self.assertIn("autodata input", result["error"])

    def test_bad_options(self):
        for bad in ({"agent": "other"}, {"inputs": {"mode": "meta"}}, {"spread": 1.0}, {"item": {"arrays": {}}},
                    {"nope": 1}):
            proc, result, _ = run_agent({"llm": "none", "autodata": bad})
            self.assertEqual(proc.returncode, 2, bad)
            self.assertEqual(result["status"], "invalid_input", bad)


if __name__ == "__main__":
    unittest.main()
