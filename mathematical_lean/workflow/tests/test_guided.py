"""Real compiler checks and adversarial routing/attribution/memory regressions."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from workflow.benchmarks import load_benchmark
from workflow.critique import FIXTURES, calibration_metrics, run_calibration
from workflow.formalization import certificate_fingerprint, check_tutorials, render_plan
from workflow.lemma_memory import LemmaMemory
from workflow.research_suite import frozen_problem, REUSE_BENCHMARK_ID
from workflow.runtime import RunConfig, run_workflow
from workflow.schemas import Formalization, GroundedCritique
from workflow.suite_references import REFERENCE_PROOFS
from workflow.verification import verify


class GuidedBackend:
    def __init__(self, bad=False, harmful=False):
        self.calls = []
        self.bad, self.harmful = bad, harmful

    def invoke(self, stage, schema, messages):
        payload = json.loads(messages[-1]["content"])
        self.calls.append((stage, payload))
        packet = payload["benchmark"]
        if schema is Formalization:
            proof = "unknown_tactic" if self.bad else REFERENCE_PROOFS[packet["id"]]
            steps = ([{"tactic": "exact", "arguments": proof, "indent": 0}] if self.bad else
                     [{"tactic": line.partition(" ")[0], "arguments": line.partition(" ")[2], "indent": 0} for line in proof.splitlines()])
            result = {"steps": steps, "explanation": "Translate the author's argument."}
        elif schema is GroundedCritique:
            result = {"assessment": "Unconfirmed test critique", "target_preserved": True, "assumptions_preserved": True,
                      "gaps": [{"gap_id": "bad-objection", "description": "A uniform witness cannot work.", "severity": "major",
                                "scope": "general_proof", "suggested_repair": "Change the witnesses", "claim_excerpt": "uniform witnesses",
                                "validation_test": "Check characteristic two"}] if self.harmful else [], "simulator_requests": []}
        else:
            result = {"claim": packet["statement"], "assumptions": packet["assumptions"], "proof": "Retain this mathematical argument.",
                      "certificate": {"kind": "lean4", "target_id": packet["id"], "proof": "unknown_tactic"},
                      "repairs": [], "remaining_gaps": [], "milestone_attempts": [], "simulator_requests": []}
        return {"parsed": result, "parsing_error": None, "usage": {"input_tokens": 7, "output_tokens": 3, "total_tokens": 10},
                "raw": {"content": "fixture", "additional_kwargs": {}, "response_metadata": {"finish_reason": "stop"}}}


class GuidedTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def run_case(self, backend=None, **kwargs):
        options = {"pipeline": "guided", "backend": "openai", "rounds": 2,
                   "benchmark_id": "bench-affine-injective", "stop_on_verified": True, **kwargs}
        return run_workflow(RunConfig(**options), self.root, backend or GuidedBackend(), memory_root=self.root / "memory")

    def test_formalizer_success_has_separate_credit_and_immutable_prose(self):
        backend = GuidedBackend()
        path, result = self.run_case(backend)
        self.assertEqual(result["status"], "completed", result["error"])
        self.assertEqual([c[0] for c in backend.calls], ["CA", "FA", "SA"])
        record = result["records"][0]
        self.assertEqual(record["author_proposal"]["proof"], record["proposal"]["proof"])
        self.assertEqual(record["author_verification"]["status"], "rejected")
        self.assertEqual(record["verification"]["status"], "verified")
        self.assertEqual([a["score"]["score"] for a in result["agent_evaluations"]], [1, 3, 1])
        self.assertEqual(result["model_calls"], 3)
        self.assertTrue((path / "verified-proof.lean").exists())
        self.assertIn("interface_guide", backend.calls[1][1])

    def test_false_critique_cannot_overwrite_verified_certificate(self):
        path, result = self.run_case(GuidedBackend(harmful=True))
        self.assertTrue(result["has_verified_proof"])
        self.assertTrue(result["records"][0]["critique"]["gaps"])
        self.assertEqual(result["agent_evaluations"][-1]["score"]["score"], 1)
        self.assertEqual(result["stop_reason"], "formal_target_verified")

    def test_failed_skeptic_retains_checked_iteration_and_checkpoint(self):
        class FailingCritic(GuidedBackend):
            def invoke(self, stage, schema, messages):
                if stage == "SA":
                    raise RuntimeError("Synthetic provider failure")
                return super().invoke(stage, schema, messages)
        path, result = self.run_case(FailingCritic())
        self.assertEqual(result["status"], "failed")
        self.assertTrue(result["has_verified_proof"])
        self.assertEqual(result["records"][0]["verification"]["status"], "verified")
        self.assertTrue((path / "verified-checkpoint.json").exists())
        self.assertIsNone(result["agent_evaluations"][-1]["score"]["score"])

    def test_stagnation_branches_once_then_stops_and_skips_skeptic(self):
        backend = GuidedBackend(bad=True)
        _, result = self.run_case(backend, rounds=5)
        self.assertEqual(result["stop_reason"], "stagnation_after_alternative")
        self.assertEqual(result["model_calls"], 8)
        self.assertEqual([c[0] for c in backend.calls], ["CA", "FA", "Repair", "FA", "Alternative", "FA", "Repair", "FA"])
        self.assertIsNotNone(backend.calls[3][1]["previous_formalization"])
        self.assertEqual(backend.calls[3][1]["previous_checker_feedback"]["status"], "rejected")
        self.assertTrue(all(r["routing"]["skeptic"] == "interface_failure_first" for r in result["records"]))

    def test_formalizer_counts_against_single_author_budget(self):
        _, result = self.run_case(GuidedBackend(bad=True), mode="single", rounds=1)
        self.assertEqual(result["model_calls"], 2)
        self.assertEqual(len(result["records"]), 1)
        self.assertEqual(result["stop_reason"], "model_call_budget_exhausted")

    def test_memory_rechecks_and_excludes_current_target(self):
        packet = load_benchmark("bench-affine-injective")
        proposal = {"claim": packet["statement"], "assumptions": packet["assumptions"],
                    "certificate": {"kind": "lean4", "target_id": packet["id"], "proof": REFERENCE_PROOFS[packet["id"]]}}
        receipt = verify(proposal, packet)
        memory = LemmaMemory(self.root / "memory")
        self.assertFalse(memory.publish(proposal, packet, dict(receipt)))
        self.assertTrue(memory.publish(proposal, packet, receipt))
        self.assertEqual(memory.retrieve(packet), [])
        composition = load_benchmark(REUSE_BENCHMARK_ID)
        retrieved = memory.retrieve(composition)
        self.assertEqual(len(retrieved), 1)
        proof = ("intro K inst a b c d x y ha hc h1\n"
                 "have hcancel : MathAILab.AffineGoal := by\n  " + retrieved[0]["proof"].replace("\n", "\n  ") + "\n"
                 "have hinner : c*x+d = c*y+d := hcancel K a b (c*x+d) (c*y+d) ha h1\n"
                 "exact hcancel K c d x y hc hinner")
        candidate = {"claim": composition["statement"], "assumptions": composition["assumptions"],
                     "certificate": {"kind": "lean4", "target_id": composition["id"], "proof": proof}}
        self.assertEqual(verify(candidate, composition)["status"], "verified")
        file = memory.root / (packet["id"] + ".json")
        saved = json.loads(file.read_text())
        saved["proposal"]["certificate"]["proof"] = "rfl"
        file.write_text(json.dumps(saved))
        self.assertEqual(memory.retrieve(composition), [])

    def test_interface_examples_compile(self):
        result = check_tutorials()
        self.assertTrue(result["passed"], result)

    def test_plan_rejects_hidden_lines_and_malformed_introductions(self):
        for tactic, arguments in [("intro", "K inst, a"), ("exact", "rfl\nimport Evil"), ("grind", "run_tac")]:
            with self.assertRaises(ValueError):
                render_plan([{"tactic": tactic, "arguments": arguments, "indent": 0}])

    def test_verified_prefix_stops_before_surplus_tactics_and_keeps_raw_plan(self):
        class ExtraSteps(GuidedBackend):
            def invoke(self, stage, schema, messages):
                response = super().invoke(stage, schema, messages)
                if schema is Formalization:
                    response["parsed"]["steps"].append({"tactic": "exact", "arguments": "nonexistent", "indent": 1})
                return response
        _, result = self.run_case(ExtraSteps(), mode="single")
        self.assertTrue(result["has_verified_proof"])
        formal = result["records"][0]["formalization"]
        self.assertEqual(formal["accepted_prefix_steps"], 1)
        self.assertEqual(formal["completion_tactic"], "grind")
        self.assertEqual(len(formal["steps"]), 3)
        self.assertEqual(len(result["agent_evaluations"][1]["output"]["steps"]), 3)
        self.assertNotIn("nonexistent", result["records"][0]["proposal"]["certificate"]["proof"])

    def test_nested_witness_block_is_rendered_and_completed_without_weakening_goal(self):
        class NestedWitness(GuidedBackend):
            def invoke(self, stage, schema, messages):
                response = super().invoke(stage, schema, messages)
                if schema is Formalization:
                    response["parsed"]["steps"] = [
                        {"tactic": "intro", "arguments": "K inst", "indent": 0},
                        {"tactic": "have", "arguments": "h1 : ∃ x y u v : K, x+y=u+v ∧ x≠u", "indent": 0},
                        {"tactic": "exact", "arguments": "⟨1, 1, 0, 2, by grind⟩", "indent": 1},
                    ]
                return response
        _, result = self.run_case(NestedWitness(), mode="single", benchmark_id="bench-sum-counterexample")
        self.assertTrue(result["has_verified_proof"], result["error"])
        formal = result["records"][0]["formalization"]
        self.assertEqual(formal["completion_tactic"], "assumption")
        self.assertNotIn(":=", formal["steps"][1]["arguments"])
        self.assertIn(":= by", formal["rendered_certificate"]["proof"])

    def test_fingerprint_ignores_spacing_without_merging_tokens(self):
        def fp(proof):
            return certificate_fingerprint({"certificate": {"target_id": "x", "proof": proof}})
        self.assertEqual(fp("intro K inst\ngrind"), fp("intro  K inst\n  grind"))
        self.assertNotEqual(fp("intro K"), fp("introK"))

    def test_contract_version_two_restores_pdf_scope(self):
        old, new = frozen_problem(1), frozen_problem(2)
        self.assertEqual(old["version"], 1)
        self.assertEqual(new["version"], 2)
        self.assertIn("2T-1", new["observations"])
        self.assertEqual(new["obligations"][-1]["id"], "finite-horizon-error")
        self.assertTrue(all(row["status"] == "open" for row in new["obligations"]))

    def test_calibration_labels_withheld_and_false_objections_measured(self):
        class AllInvalid:
            def invoke(self, stage, schema, messages):
                self.assertion = all("label" not in m["content"] for m in messages)
                return {"parsed": {"verdict": "invalid", "reason": "Synthetic judgment", "disputed_step": "test"}, "usage": {}, "raw": {}}
        backend = AllInvalid()
        path = run_calibration(self.root, "fixture", backend=backend)
        result = json.loads((path / "calibration.json").read_text())
        self.assertTrue(backend.assertion)
        self.assertEqual(result["metrics"]["gap_precision"], 0.5)
        self.assertEqual(result["metrics"]["false_objection_rate"], 1)
        self.assertEqual(result["metrics"]["gap_recall"], 1)


if __name__ == "__main__":
    unittest.main()
