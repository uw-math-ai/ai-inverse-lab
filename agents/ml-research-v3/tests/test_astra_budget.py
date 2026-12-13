"""Astra model choice, list-price cost of OpenAI API calls, the astra spending cap, and measured-runtime
calibration of the structured-arm cost estimate. Offline: a fake swarm module stands in for the platform.

    python tests/test_astra_budget.py
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

import astra_swarm  # noqa: E402
from mlharness import methods_v2 as M2  # noqa: E402
from mlharness.llm import LLMBackend, LLMResponse, list_cost, list_price  # noqa: E402


class FakeSol(LLMBackend):
    name, model, plan_tier = "fake-sol", "fake/sol", "sol"

    def __init__(self):
        self.calls = 0

    def complete(self, system, prompt, timeout=None):
        self.calls += 1
        return LLMResponse("sol reply", 0.1, self.name, self.model)


class FakeSwarm:
    """spawn() records its arguments; wait() reports success; the child's response.json costs `cost`."""

    def __init__(self, root: Path, cost: float | None):
        self.root, self.cost, self.spawns = root, cost, []

    def available(self):
        return True

    def spawn(self, child, **kw):
        self.spawns.append(dict(kw, child=child))
        out = self.root / child
        out.mkdir(parents=True)
        (out / "response.json").write_text(json.dumps(
            {"text": "astra reply", "model": kw.get("model") or "acct-default", "plan_tier": "astra",
             "provider": "openai", "cost_usd": self.cost, "input_tokens": 1000, "output_tokens": 100}))
        return child

    def wait(self, ids, timeout=None):
        return [{"id": i, "status": "succeeded"} for i in ids]

    def output_dir(self, child):
        return self.root / child

    def cancel(self, child):
        pass


class AstraBudget(unittest.TestCase):
    def dispatcher(self, cost, **kw):
        root = Path(tempfile.mkdtemp(prefix="astra_budget_"))
        swarm, sol = FakeSwarm(root / "out", cost), FakeSol()
        return astra_swarm.AstraDispatcher(swarm, root / "stage", sol, log=lambda *_: None, **kw), swarm, sol

    def test_model_and_effort_reach_the_subagent(self):
        d, swarm, sol = self.dispatcher(0.5, model="gpt-6.3-astra", effort="high", connection="Owen's Chat API")
        r = d.complete("orchestrator", "sys", "prompt")
        self.assertEqual(r.model, "gpt-6.3-astra")
        self.assertEqual(swarm.spawns[0]["model"], "gpt-6.3-astra")
        self.assertEqual(swarm.spawns[0]["connection"], "Owen's Chat API")
        self.assertEqual(swarm.spawns[0]["tier"], "astra")
        self.assertEqual(sol.calls, 0)

    def test_cap_moves_lead_calls_to_sol(self):
        # worst case for a short prompt: 30k input + 32k output at astra list price = 0.24 + 1.28 = $1.52
        d, swarm, sol = self.dispatcher(1.0, model="gpt-6.3-astra", max_usd=3.0)
        for _ in range(4):
            d.complete("critic", "sys", "prompt")
        self.assertEqual(len(swarm.spawns), 2, "after $2 spent the next worst case ($1.52) would pass $3")
        self.assertEqual(sol.calls, 2)
        s = d.summary()
        self.assertAlmostEqual(s["spent_usd_list_price"], 2.0)
        self.assertTrue(s["disabled"] and "cap" in s["disabled_reason"])
        self.assertEqual(s["by_route"], {"astra_subagent": 2, "sol_fallback": 2})

    def test_no_cap_and_subscription_cost(self):
        d, swarm, sol = self.dispatcher(None)
        for _ in range(3):
            d.complete("orchestrator", "s", "p")
        self.assertEqual(len(swarm.spawns), 3)
        self.assertEqual(d.summary()["spent_usd_list_price"], 0.0)
        self.assertNotIn("model", {k for s in swarm.spawns for k, v in s.items() if v is not None})


class ListPrice(unittest.TestCase):
    def test_prices(self):
        self.assertEqual(list_price("gpt-6.3-astra"), (8.0, 40.0, 0.8))
        self.assertEqual(list_price("gpt-6.2-sol"), (2.0, 10.0, 0.2))
        self.assertEqual(list_price(None, "astra"), (8.0, 40.0, 0.8))
        # 1M input of which 400k cached, 100k output: 0.6*8 + 0.4*0.8 + 0.1*40
        self.assertAlmostEqual(list_cost("gpt-6.3-astra", None, 1_000_000, 100_000, 400_000), 4.8 + 0.32 + 4.0)


class RuntimeCalibration(unittest.TestCase):
    def setUp(self):
        M2.OBSERVED_RUNTIME.clear()

    def tearDown(self):
        M2.OBSERVED_RUNTIME.clear()
        M2.set_accelerator(False)

    def test_measured_rate_replaces_assumed_speedup(self):
        M2.set_accelerator(True)
        ms = {"kind": "library", "method": "torch_dtn_gnn", "params": {"epochs": 100}}
        prior = M2.estimate_seconds(ms, 1000, 8000, 144, None)
        units = M2._structured_units(ms, 8000, 144)
        # measured: 4x slower than the assumed GPU speedup, plus 60 s of dispatch overhead
        fit = 4 * prior
        self.assertTrue(M2.observe_runtime(ms, 8000, 144, fit, fit + 60))
        self.assertAlmostEqual(M2.estimate_seconds(ms, 1000, 8000, 144, None), fit + 60, places=6)
        cal = M2.runtime_calibration()["torch_dtn_gnn"]
        self.assertEqual(cal["n_observed"], 1)
        self.assertAlmostEqual(cal["measured_seconds_per_unit"], fit / units)
        # other methods keep the prior; short fits and non-structured methods are not used
        self.assertEqual(M2.runtime_calibration()["torch_dtn_operator"]["n_observed"], 0)
        self.assertFalse(M2.observe_runtime(ms, 8000, 144, 1.0, 50.0))
        self.assertFalse(M2.observe_runtime({"kind": "library", "method": "ridge"}, 8000, 144, 30, 40))


class GPUTransferStaging(unittest.TestCase):
    def test_transfer_target_datasets_are_staged_for_gpu_subagents(self):
        import gpu_swarm
        root = Path(tempfile.mkdtemp(prefix="gpu_stage_"))
        base, var = root / "base.npz", root / "n12.npz"
        base.write_bytes(b"base")
        var.write_bytes(b"variant")
        job = {"mode": "method_eval", "exp_id": "e1", "job_dir": str(root / "job"), "final_dir": None,
               "data_path": str(base), "method": {"kind": "library", "method": "torch_dtn_gnn"},
               "transfer_targets": [{"name": "n12", "data_path": str(var), "simulator": {"name": "resistor_dtn"}},
                                    {"name": "base", "data_path": str(base), "simulator": {"name": "resistor_dtn"}}]}
        runner = gpu_swarm.SwarmGPURunner(None, root / "stage")
        folder = root / "stage" / "child"
        runner._stage(job, folder, 60)
        staged = json.loads((folder / "job.json").read_text(encoding="utf-8"))
        paths = [t["data_path"] for t in staged["transfer_targets"]]
        self.assertTrue(all(p.startswith("@@IN@@/files/") for p in paths), paths)
        self.assertEqual(paths[1], staged["data_path"], "the base dataset is staged once")
        self.assertEqual((folder / paths[0][len("@@IN@@/"):]).read_bytes(), b"variant")


if __name__ == "__main__":
    unittest.main(verbosity=2)
