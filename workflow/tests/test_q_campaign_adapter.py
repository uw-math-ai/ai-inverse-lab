"""Offline agent transport with the real runtime, Lean, and dependency checker."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import unittest

from workflow.benchmarks import load_benchmark
from workflow.q_campaign_adapter import ProofProvider, TaskProposal, create_callbacks, completion_budget
from workflow.q_dependency import CheckedDependencyContext
from workflow.verification import _compile, is_verified_receipt, lean_status


KERNEL_PROOF = "intro N K inst w q x\nsimp [firstHit, kernel]"
LINEAR_PROOF = """intro A K inst xs f g a
induction xs with
| nil =>
  simp [sum]
  grind
| cons x xs ih =>
  simp [sum] at *
  grind"""


def candidate(identifier, proof):
    packet = load_benchmark(identifier)
    return {"claim": packet["statement"], "assumptions": packet["assumptions"],
            "proof": "An elementary definition or finite-list induction argument used as an offline integration fixture.",
            "certificate": {"kind": "lean4", "target_id": identifier, "proof": proof, "steps": None},
            "milestone_attempts": [], "simulator_requests": [], "repairs": [], "remaining_gaps": []}


class FakeBackend:
    def __init__(self, proof=KERNEL_PROOF):
        self.proof = proof
        self.calls = []

    def invoke(self, stage, schema, messages):
        payload = json.loads(messages[1]["content"])
        self.calls.append((stage, payload))
        if stage in ("CA", "Repair"):
            output = candidate(payload["benchmark"]["id"], self.proof)
        elif stage == "SA":
            output = {"assessment": "The exact elementary goal is supported by the supplied Lean result.",
                      "target_preserved": True, "assumptions_preserved": True,
                      "gaps": [], "simulator_requests": []}
        else:
            output = {"assessment": "Inspect the actual Lean receipt; this is a component only.",
                      "predicted_status": "verified", "diagnostic": "No additional mathematical claim.",
                      "suggested_next_step": "Continue to the next dependency-ready goal."}
        parsed = schema.model_validate(output).model_dump()
        return {"parsed": parsed, "parsing_error": None,
                "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2}, "raw": {}}


class CampaignAdapterTests(unittest.TestCase):
    def test_output_cap_retry_is_bounded_and_history_sensitive(self):
        self.assertEqual(completion_budget({}, {'previous_attempts':[]}),16000)
        history={'previous_attempts':[{'summary':'CA exceeded its output cap; partial response was preserved.'}]}
        self.assertEqual(completion_budget({},history),32000)
        self.assertEqual(completion_budget({}, {'previous_attempts':[{'summary':'Lean did not close the fixed goal.'}]}),16000)

    def setUp(self):
        if not lean_status()["available"]:
            self.skipTest("Pinned Lean is required for the real-checker integration tests.")
        self.tmp = tempfile.TemporaryDirectory()
        self.directory = Path(self.tmp.name)

    def tearDown(self):
        if hasattr(self, "tmp"):
            self.tmp.cleanup()

    def request(self, identifier="q-kernel-diagonal", **changes):
        return {"iteration": 1, "target_id": identifier, "strategy": "initial", "previous_attempts": [],
                "verified_certificates": [], "campaign_dir": str(self.directory), "max_model_calls": 3,
                "remaining_model_calls": 90, "remaining_seconds": 3600,
                "deadline": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(), **changes}

    def test_original_roles_real_lean_native_artifacts_and_authentic_recheck(self):
        backend = FakeBackend()
        attempt, provider = create_callbacks({"model": "openai/test-fixture"}, self.directory, backend=backend)
        outcome = attempt(self.request())
        self.assertEqual(outcome["status"], "completed", outcome)
        self.assertEqual(outcome["roles"], ["CA", "SA", "VA"])
        self.assertEqual(outcome["model_calls"], 3)
        self.assertEqual(outcome["verification"]["status"], "verified", outcome)
        path = Path(outcome["run_dir"])
        self.assertTrue(path.is_relative_to(self.directory / "attempts"))
        for name in ("manifest.json", "summary.json", "iterations.jsonl", "events.jsonl", "report.md",
                     "lean-verification.json", "verified-checkpoint.json", "verified-proof.lean"):
            self.assertTrue((path / name).is_file(), name)
        self.assertEqual(outcome["certificate"]["target_id"], "q-kernel-diagonal")
        self.assertEqual(outcome["certificate"]["source_run"], str(path))
        self.assertEqual(outcome["certificate"]["campaign_iteration"], 1)
        check = provider([outcome["certificate"]])["checks"]["q-kernel-diagonal"]
        self.assertTrue(is_verified_receipt(check["proposal"], check["receipt"]))
        sa_payload = backend.calls[1][1]
        self.assertEqual(sa_payload["proof_feedback"]["verification"]["status"], "verified")
        self.assertEqual(backend.calls[2][1]["proof_feedback"]["verification"]["status"], "verified")

    def test_forged_saved_verification_flags_do_not_promote_invalid_candidate(self):
        provider = ProofProvider()
        record = {"target_id": "q-kernel-diagonal", "proposal": candidate("q-kernel-diagonal", "rfl"),
                  "status": "verified", "verification": {"status": "verified", "independently_verified": True}}
        self.assertNotIn("q-kernel-diagonal", provider([record])["checks"])
        record["proposal"]["certificate"]["proof"] = KERNEL_PROOF
        check = provider([record])["checks"]["q-kernel-diagonal"]
        self.assertTrue(is_verified_receipt(check["proposal"], check["receipt"]))
        saved = json.loads(json.dumps(check))
        self.assertFalse(is_verified_receipt(saved["proposal"], saved["receipt"]))

    def test_verified_dependency_is_redeclared_as_a_real_lean_theorem(self):
        record = {"target_id": "q-finite-sum-linear", "proposal": candidate("q-finite-sum-linear", LINEAR_PROOF)}
        checks = ProofProvider()([record])["checks"]
        self.assertIn("q-finite-sum-linear", checks)
        packet = load_benchmark("q-finite-sum-swap")
        context = CheckedDependencyContext(packet, checks)
        self.assertTrue(context.valid_for(packet))
        self.assertEqual(context.names, ["MathAILab.CheckedFiniteSumLinear"])
        source = context.source + "\nexample : MathAILab.FiniteSumLinearGoal := MathAILab.CheckedFiniteSumLinear\n"
        compiled = _compile(source, lean_status()["executable"])
        self.assertEqual(compiled["return_code"], 0, compiled["output"])
        serialized_checks = json.loads(json.dumps(checks))
        with self.assertRaises(ValueError):
            CheckedDependencyContext(packet, serialized_checks)

    def test_syntax_failure_is_repaired_before_paid_reviewer_calls(self):
        backend = FakeBackend("unsupported_fixture_tactic")
        attempt, provider = create_callbacks({}, self.directory, backend=backend)
        outcome = attempt(self.request())
        self.assertEqual(outcome["roles"], ["CA"])
        self.assertEqual(outcome["model_calls"], 1)
        self.assertEqual(outcome["verification"]["status"], "rejected")
        self.assertNotIn("q-kernel-diagonal", provider([outcome["certificate"]])["checks"])

    def test_proposal_arrays_have_structured_output_item_types(self):
        schema = TaskProposal.model_json_schema()
        for key in ("milestone_attempts", "simulator_requests"):
            self.assertTrue(schema["properties"][key].get("items"), key)
            self.assertEqual(schema["properties"][key]["maxItems"], 0)


if __name__ == "__main__":
    unittest.main()
