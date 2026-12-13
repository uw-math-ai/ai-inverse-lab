"""V3 orchestrator toolbox: problem variants, transfer evaluation and analysis tools, driven by a
scripted orchestrator (decision_fn). Small software fixture; no scientific claim is tested."""
from __future__ import annotations

import importlib.util
import json
import logging
import tempfile
import unittest
from pathlib import Path

from mlharness.knowledge_v3 import MethodPackageStore
from mlharness.llm import NullLLM
from mlharness.scheduler_v3 import ResearchSchedulerV3
from mlharness.spec import compile_spec

HW = {"cpus": 2, "gpus": [], "accelerator": "cpu", "torch": False, "platform": "fixture", "python": "3"}
HAS_TORCH = importlib.util.find_spec("torch") is not None


def ridge(alpha=1.0):
    return {"kind": "library", "method": "ridge", "params": {"alpha": alpha}, "features": "raw",
            "scaler": "standard", "pca": 0}


class ScriptedOrchestrator:
    def __init__(self, with_gnn):
        self.step = 0
        self.with_gnn = with_gnn

    def __call__(self, view):
        self.step += 1
        researchers = [a["id"] for a in view["agents"].values() if a["role"] == "researcher"]
        arms = [{"id": "A.base", "role": "control", "method": ridge(), "evaluate_on": ["V-noise3", "V-n4"]},
                {"id": "A.noise3", "role": "treatment", "method": ridge(), "variant": "V-noise3"},
                {"id": "A.noise10", "role": "exploratory", "method": ridge(), "variant": "V-noise10"},
                {"id": "A.n4", "role": "exploratory", "method": ridge(), "variant": "V-n4"}]
        if self.with_gnn:
            arms.append({"id": "A.gnn", "role": "exploratory", "required": False, "evaluate_on": ["V-n4"],
                         "method": {"kind": "library", "method": "torch_dtn_gnn",
                                    "params": {"epochs": 50, "width": 16}, "features": "raw", "scaler": "none", "pca": 0}})
        script = [
            {"type": "decompose", "questions": [{"id": "Q-1", "question": "How does error scale?", "priority": 1}]},
            {"type": "spawn", "persona": "experimental", "question": "Q-1"},
            {"type": "define_variant", "id": "V-bad", "overrides": {"params.path": "elsewhere.py"}},
            {"type": "analyze", "tool": "cost_projection", "args": {"overrides": {"params.graph.n": 5}}},
            {"type": "define_variant", "id": "V-noise3", "overrides": {"params.noise": 0.03}},
            {"type": "define_variant", "id": "V-noise10", "overrides": {"params.noise": 0.10}},
            {"type": "define_variant", "id": "V-n4", "overrides": {"params.graph.n": 4}, "n_train": 100, "n_val": 30},
            {"type": "analyze", "tool": "stability_profile", "args": {"variant": "V-n4", "samples": 2}},
            {"type": "propose_study", "owner": researchers[0] if researchers else None, "study": {
                "id": "S-1", "question": "Scaling with noise and size", "arms": arms,
                "matching": {"allowed_varying_factors": ["method", "params"]},
                "claims": [{"id": "C-cross", "kind": "comparison", "text": "noise arm differs from base",
                            "metric": "rel_l2", "treatment": "A.noise3", "control": "A.base",
                            "operator": "at_least_worse", "margin": 0.0,
                            "allowed_varying_factors": ["method", "params"]}]}},
            {"type": "execute", "target": "S-1"},
            {"type": "analyze", "tool": "depth_profile", "args": {"arm": "A.n4"}},
            {"type": "analyze", "tool": "fit_modulus",
             "args": {"arms": ["A.base", "A.noise3", "A.noise10"], "axis": "params.noise"}},
            {"type": "analyze", "tool": "compare_variants",
             "args": {"arms": ["A.base", "A.noise3", "A.n4"], "axes": ["params.noise", "params.graph.n"]}},
            {"type": "stop", "rationale": "scripted fixture complete"}]
        return script[min(self.step, len(script)) - 1]


def _close_logs():
    """Release the run's log file so Windows can delete the temporary run directory."""
    for name in ("mlharness", ""):
        logger = logging.getLogger(name)
        for handler in list(logger.handlers):
            if isinstance(handler, logging.FileHandler):
                handler.close()
                logger.removeHandler(handler)


class ToolboxTests(unittest.TestCase):
    def test_scripted_orchestrator_uses_variants_transfer_and_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec = compile_spec({"name": "toolbox_fixture", "pipeline": "v3",
                "simulator": {"name": "resistor_dtn", "params": {"graph": {"family": "square", "n": 3},
                                                                 "noise": 0.01, "layout": "triu"}},
                "data": {"n_train": 100, "n_val": 30, "n_test": 30, "seed": 5},
                "hardware": {"workers": 1, "threads_per_worker": 1},
                "constraints": {"allowed_methods": "all", "allow_forward_model": True},
                "budget": {"compute_seconds": 900, "experiment_timeout": 300},
                "llm": {"backend": "none"}, "memory": {"enabled": False}, "literature": {"enabled": False},
                "execution": {"ensemble": False, "bootstrap": 20},
                "evaluation": {"shift_sets": [], "exposure_registry": str(root / "exposure.sqlite")},
                "program": {"max_actions": 16}}, hardware=HW)
            run = root / "run"
            sched = ResearchSchedulerV3(spec, run, llm=NullLLM(), verbose=False,
                                        decision_fn=ScriptedOrchestrator(HAS_TORCH))
            sched.package_store = MethodPackageStore(root / "packages")
            try:
                out = sched.run()
            finally:
                _close_logs()
            actions = {a["id"]: a for a in sched.program["actions"]}
            by_type = [(a["type"], a["status"]) for a in sched.program["actions"]]
            self.assertIn(("define_variant", "rejected"), by_type)            # code location is never a variant key
            self.assertEqual(set(sched.program["variants"]), {"V-noise3", "V-noise10", "V-n4"})
            for rec in sched.program["variants"].values():
                self.assertTrue(Path(rec["data_path"]).exists())
            # variant arms ran on their own problems and never share row identity with the base problem
            r = sched.arm_results
            self.assertEqual(r["A.noise3"]["variant"], "V-noise3")
            self.assertNotEqual(r["A.noise3"]["row_hash"], r["A.base"]["row_hash"])
            self.assertEqual(r["A.n4"]["val_group_rel_l2"].keys(), {"depth_0", "depth_1", "depth_2"})
            # transfer: same-size noise variant evaluates; a different size needs a structure-aware model
            self.assertEqual(r["A.base"]["transfer"]["V-noise3"]["status"], "ok")
            self.assertEqual(r["A.base"]["transfer"]["V-n4"]["status"], "not_transferable")
            if HAS_TORCH:      # a structure-aware model is re-pointed at the larger network
                self.assertEqual(r["A.gnn"]["status"], "ok", r["A.gnn"].get("error"))
                self.assertEqual(r["A.gnn"]["transfer"]["V-n4"]["status"], "ok")
                self.assertIn("depth_2", r["A.gnn"]["transfer"]["V-n4"]["group_rel_l2"])
            # a cross-problem comparison cannot be supported
            verdicts = sched.program["studies"]["S-1"]["verdicts"]
            self.assertTrue(verdicts and all(v["outcome"] != "supported" for v in verdicts))
            # analysis tools ran and became program evidence
            tools = {a["tool"]: a["result"] for a in actions.values() if a["type"] == "analyze"}
            self.assertEqual(tools["cost_projection"]["status"], "complete")
            self.assertEqual(tools["stability_profile"]["profile"]["jacobian"], "exact")
            self.assertIn("error_growth_factor_per_layer", tools["depth_profile"]["profile"])
            self.assertTrue(tools["fit_modulus"]["fit"]["available"])
            self.assertEqual(len(tools["compare_variants"]["rows"]), 3)
            self.assertTrue(all(t["artifact_id"] in sched.program["evidence"] for t in tools.values()))
            # final export only ever uses base-problem arms
            manifest = json.loads((run / "final" / "manifest.json").read_text())
            self.assertTrue(out["final"]["certificate"]["certified"])
            exportable = {i.get("arm_id") for i in sched.ranked(1.0)}
            self.assertIn("A.base", exportable)
            self.assertFalse(exportable & {"A.noise3", "A.noise10", "A.n4"})
            self.assertIn("depth_0", manifest.get("test_group_rel_l2", {}))
            guide = sched._interface_guide()
            self.assertIn("define_variant", guide["actions"])
            self.assertIn("fit_modulus", guide["analysis_tools"])
            self.assertTrue(guide["problem_variants"]["enabled"])


if __name__ == "__main__":
    unittest.main()
