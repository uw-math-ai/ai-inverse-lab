import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pydantic import ValidationError
from workflow.conjecture_statements import (ConjectureProof, application_obligations,
    probe_obligations, proof_schema)
from workflow.discovery import DiscoverySession, create_session
from workflow.repair_experiment import ComparisonSession
from workflow.repair_feedback import brief, diagnostics, failure_key, assess
from workflow.tests.test_discovery import FakeDiscovery, frozen


def record(iteration, candidate="c001", message="Unknown identifier `missing`"):
    result = {"status": "failed", "compiler": {"output": json.dumps({"severity": "error", "data": message, "pos": {"line": iteration}})}}
    return {"iteration": iteration, "candidate_id": candidate,
            "author_output": {"steps": [{"tactic": "exact", "arguments": "missing", "indent": 0}]},
            "author_verification": result, "verification": result, "formalization": None}


class RepairFeedbackTests(unittest.TestCase):
    def test_raw_control_preserves_feedback_without_controller_or_probes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = create_session(Path(tmp), "fixture", "fixture", 2, 12, "test")
            with ComparisonSession(path, FakeDiscovery(bad=True)) as session:
                session.state["feedback_condition"] = "raw_feedback"
                session.propose()
                session.freeze("c001", "assistant", "Test review")
                with patch.object(session, "check_plan", wraps=session.check_plan) as checker:
                    session.prove("c001", attempts=2)
                    self.assertEqual(checker.call_count, 4)
                calls = [c for c in session.state["calls"] if c["stage"] == "CA"]
                payload = json.loads(calls[-1]["input"][1]["content"])
                self.assertNotIn("repair_brief", payload)
                self.assertIn("verification", payload["previous_attempt"])
                self.assertEqual(session.state["records"][-1]["repair_brief"]["route"], "raw_feedback")

    def test_diagnostics_ignore_printed_proofs_and_positions(self):
        a, b = record(1), record(9)
        a["verification"]["compiler"]["output"] += '\n' + json.dumps({"severity": "information", "data": "large printed proof"})
        self.assertEqual(failure_key(a["verification"]), failure_key(b["verification"]))
        self.assertEqual(len(diagnostics(a["verification"])), 1)

    def test_repeated_errors_reset_without_cross_candidate_contamination(self):
        self.assertEqual(brief([record(1)], "c001")["route"], "local_repair")
        self.assertEqual(brief([record(1), record(2)], "c001")["route"], "change_strategy")
        self.assertEqual(brief([record(1), record(2, "c002")], "c001")["route"], "local_repair")
        self.assertEqual(brief([record(1)], "new")["route"], "initial_attempt")

    def test_change_does_not_count_as_verified_progress(self):
        old = record(1)
        assessment = assess({"steps": [{"tactic": "rfl", "arguments": "", "indent": 0}]}, {"status": "failed", "gaps": ["different"]}, old)
        self.assertTrue(assessment["plan_changed"])
        self.assertTrue(assessment["diagnostic_changed"])
        self.assertFalse(assessment["author_verified"])

    def test_signature_schema_rejects_wrong_arity_and_qualified_result_name(self):
        schema = proof_schema(ConjectureProof, frozen().packet())
        value = {"argument": "test", "steps": [], "unresolved": [], "claimed_lemma_use": "test",
                 "repair_intent": {"diagnostic": "test", "cause": "test", "change": "test", "expected_check": "test"},
                 "applications": [{"result_name": "hresult", "after_step": 1,
                                   "scalar_arguments": ["a", "b", "x", "y"], "hypothesis_proofs": ["h1", "h2"]}]}
        schema.model_validate(value)
        value["applications"][0]["result_name"] = "MathAILab.lemma0"
        with self.assertRaises(ValidationError):
            schema.model_validate(value)
        value["applications"][0]["result_name"] = "hresult"
        value["applications"][0]["scalar_arguments"].pop()
        with self.assertRaises(ValidationError):
            schema.model_validate(value)

    def test_substitution_is_simultaneous_and_probes_do_not_verify_bad_reference(self):
        parent = frozen()
        child = frozen(True, parent.fingerprint)
        applications = [{"result_name": "hinner", "after_step": 1,
                         "scalar_arguments": ["a", "b", "c*x+d", "c*y+d"],
                         "hypothesis_proofs": ["does_not_exist", "also_missing"]}]
        obligations = application_obligations(applications, parent)
        self.assertIn("c * x", obligations[0]["obligations"][1]["expected_type"])
        checked = probe_obligations(obligations, child)
        self.assertTrue(all(x["probe"]["status"] == "verified" for x in checked[0]["obligations"]))
        self.assertIn("does not validate", checked[0]["obligations"][0]["probe"]["scope"])
        applications[0]["scalar_arguments"][0] = "0"
        bad = probe_obligations(application_obligations(applications, parent), child, limit=1)
        self.assertNotEqual(bad[0]["obligations"][0]["probe"]["status"], "verified")
        self.assertEqual(bad[0]["obligations"][1]["probe"]["status"], "not_checked")

    def test_same_failed_plan_is_not_recompiled(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = create_session(Path(tmp), "fixture", "fixture", 3, 12, "test")
            with DiscoverySession(path, FakeDiscovery(bad=True)) as session:
                session.propose()
                session.freeze("c001", "assistant", "Test review")
                with patch.object(session, "check_plan", wraps=session.check_plan) as checker:
                    session.prove("c001", attempts=3)
                    self.assertEqual(checker.call_count, 1)
                self.assertEqual(session.state["records"][-1]["repair_brief"]["route"], "change_strategy")
                last_input = json.loads(session.state["calls"][-2]["input"][1]["content"])
                self.assertIsNone(last_input["previous_attempt"])
                self.assertEqual(session.state["loops_started"], 3)

    def test_fixture_can_repair_from_feedback_and_lean_checks_it(self):
        class Repairing(FakeDiscovery):
            def invoke(self, role, schema, messages):
                payload = json.loads(messages[1]["content"])
                if "repair_brief" in payload:
                    self.bad = payload["repair_brief"]["route"] == "initial_attempt"
                return super().invoke(role, schema, messages)
        with tempfile.TemporaryDirectory() as tmp:
            path = create_session(Path(tmp), "fixture", "fixture", 3, 12, "test")
            with DiscoverySession(path, Repairing()) as session:
                session.propose()
                session.freeze("c001", "assistant", "Test review")
                session.prove("c001", attempts=3)
                records = session.state["records"]
                self.assertEqual(len(records), 2)
                self.assertEqual(records[-1]["repair_brief"]["route"], "local_repair")
                self.assertTrue(records[-1]["repair_assessment"]["author_verified"])
                self.assertTrue(records[-1]["repair_assessment"]["plan_changed"])


if __name__ == "__main__":
    unittest.main()
