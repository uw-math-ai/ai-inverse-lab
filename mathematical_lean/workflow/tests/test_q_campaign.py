"""The scheduler tests use injected attempts; no live provider or credentials."""

from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch

from workflow.q_campaign import (atomic_json, campaign_lock, initialize_campaign,
                                 run_campaign, write_report)


def targets(count=1):
    return [{"id": f"lemma-{i}", "dependencies": [], "title": f"Lemma {i}"} for i in range(count)] + [
        {"id": "main", "is_main": True, "dependencies": [f"lemma-{i}" for i in range(count)]}]


def empty_provider(count=1):
    return lambda records: {"targets": targets(count), "checks": {}}


def result(**kw):
    return {"status": "completed", "model_calls": 3, "roles": ["CA", "SA", "VA"],
            "summary": "No proof found.", **kw}


class CampaignTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_host_repair_window_preserves_global_iteration_budget(self):
        state = initialize_campaign(self.path, max_iterations=6,
                                    config={'repair_windows': {'lemma-0': 5}})
        state['iterations_reserved'] = 5
        state['attempts'] = [{'iteration': i, 'target_id': 'lemma-0', 'status':'completed',
                              'strategy':'repair', 'model_calls':1, 'model_calls_charged':1}
                             for i in range(1,6)]
        state['blocked_targets'] = {'lemma-0':'Old host-validator failures'}
        atomic_json(self.path/'campaign.json',state)
        requests = []
        completed = run_campaign(self.path, lambda r: requests.append(r) or result(model_calls=1), empty_provider())
        self.assertEqual([r['iteration'] for r in requests], [6])
        self.assertEqual(requests[0]['strategy'], 'reset')
        self.assertEqual(len(requests[0]['previous_attempts']),5)
        self.assertEqual(completed['iterations_reserved'],6)
        self.assertEqual(completed['stop_reason'],'iteration_cap_reached')

    def test_cap_is_reserved_before_external_work_and_cannot_reset_on_resume(self):
        initialize_campaign(self.path, max_iterations=30)
        requests = []

        def attempt(request):
            saved = json.loads((self.path / "campaign.json").read_text())
            self.assertEqual(saved["iterations_reserved"], request["iteration"])
            self.assertEqual(saved["attempts"][-1]["status"], "running")
            self.assertLessEqual(request["remaining_model_calls"], 90)
            self.assertGreater(request["remaining_seconds"], 0)
            requests.append(request)
            return result()

        state = run_campaign(self.path, attempt, empty_provider(8))
        self.assertEqual(len(requests), 30)
        self.assertEqual(state["stop_reason"], "iteration_cap_reached")
        self.assertEqual(state["model_calls_reported"], 90)
        state = run_campaign(self.path, attempt, empty_provider(8))
        self.assertEqual(len(requests), 30)
        with self.assertRaises(ValueError):
            initialize_campaign(self.path, max_iterations=30)

    def test_single_reset_then_independent_ready_target(self):
        initialize_campaign(self.path, max_iterations=10)
        requests = []
        state = run_campaign(self.path, lambda r: requests.append(r) or result(), empty_provider(2))
        self.assertEqual([r["strategy"] for r in requests[:5]], ["initial", "repair", "repair", "reset", "repair"])
        self.assertEqual([r["target_id"] for r in requests], ["lemma-0"] * 5 + ["lemma-1"] * 5)
        self.assertEqual(len(state["blocked_targets"]), 2)

    def test_stops_when_every_independent_task_blocked(self):
        initialize_campaign(self.path)
        state = run_campaign(self.path, lambda r: result(), empty_provider())
        self.assertEqual(state["iterations_reserved"], 5)
        self.assertEqual(state["stop_reason"], "no_unblocked_dependency_ready_target")
        self.assertIn("Representative iterations", (self.path / "report.md").read_text())

    def test_serialized_verified_flags_never_credit_proof(self):
        initialize_campaign(self.path, max_iterations=1)
        proposal = {"certificate": {"target_id": "main", "kind": "lean4", "proof": "rfl"}}
        provider = lambda records: {"targets": targets(0), "checks": {
            "main": {"proposal": proposal, "receipt": {"status": "verified"}}}}
        state = run_campaign(self.path, lambda r: result(verification={"status": "verified"}), provider)
        self.assertEqual(state["verified_targets"], [])
        self.assertNotEqual(state["status"], "succeeded")

    def test_verified_baseline_skipped_and_new_proof_counted_once(self):
        baseline = {"target_id": "lemma-0", "proposal": {"certificate": {"target_id": "lemma-0"}}}
        initialize_campaign(self.path, seed_records=[baseline])

        def provider(records):
            return {"targets": targets(), "checks": {record["target_id"]: {
                "proposal": record["proposal"], "receipt": {"authentic_test_receipt": True}}
                for record in records}}

        calls = []

        def attempt(request):
            calls.append(request["target_id"])
            return result(certificate={"target_id": "main", "proposal": {"certificate": {"target_id": "main"}}})

        # Scheduler transition unit test. Receipt authenticity itself is tested
        # above without mocking and by verification's own focused test suite.
        with patch("workflow.q_campaign.is_verified_receipt", side_effect=lambda p, r: r.get("authentic_test_receipt") is True):
            state = run_campaign(self.path, attempt, provider)
        self.assertEqual(calls, ["main"])
        self.assertEqual(state["status"], "succeeded")
        self.assertEqual(state["initial_verified_targets"], ["lemma-0"])
        self.assertEqual(state["attempts"][0]["newly_verified_targets"], ["main"])

    def test_child_receipt_without_verified_dependencies_is_not_credited(self):
        initialize_campaign(self.path, max_iterations=1)
        provider = lambda records: {"targets": targets(), "checks": {"main": {
            "proposal": {"certificate": {"target_id": "main"}}, "receipt": {"authentic_test_receipt": True}}}}
        with patch("workflow.q_campaign.is_verified_receipt", side_effect=lambda p, r: r.get("authentic_test_receipt") is True):
            state = run_campaign(self.path, lambda r: result(), provider)
        self.assertEqual(state["verified_targets"], [])

    def test_only_exact_checked_proposal_is_supplied_as_dependency(self):
        bad = {"target_id": "lemma-0", "proposal": {"certificate": {"target_id": "lemma-0", "proof": "bad"}}}
        good = {"target_id": "lemma-0", "proposal": {"certificate": {"target_id": "lemma-0", "proof": "good"}}}
        initialize_campaign(self.path, max_iterations=1, seed_records=[bad, good])
        provider = lambda records: {"targets": targets(), "checks": {"lemma-0": {
            "proposal": good["proposal"], "receipt": {"authentic_test_receipt": True}}}}
        requests = []
        with patch("workflow.q_campaign.is_verified_receipt", side_effect=lambda p, r: r.get("authentic_test_receipt") is True):
            run_campaign(self.path, lambda r: requests.append(r) or result(), provider)
        self.assertEqual(requests[0]["verified_certificates"], [good])

    def test_crash_consumes_reservation_and_resume_uses_next_iteration(self):
        initialize_campaign(self.path, max_iterations=2)
        with self.assertRaises(KeyboardInterrupt):
            run_campaign(self.path, lambda r: (_ for _ in ()).throw(KeyboardInterrupt()), empty_provider())
        calls = []
        state = run_campaign(self.path, lambda r: calls.append(r["iteration"]) or result(model_calls=1), empty_provider())
        self.assertEqual(calls, [2])
        self.assertEqual(state["attempts"][0]["status"], "interrupted")
        self.assertEqual(state["model_calls_charged"], 4)
        self.assertEqual(state["model_calls_reported"], 1)

    def test_result_journal_recovers_without_repeating_external_call(self):
        state = initialize_campaign(self.path, max_iterations=1)
        state["iterations_reserved"] = 1
        state["attempts"] = [{"iteration": 1, "target_id": "lemma-0", "strategy": "initial", "status": "running"}]
        atomic_json(self.path / "campaign.json", state)
        atomic_json(self.path / "attempts" / "001.result.json", result(model_calls=2))
        state = run_campaign(self.path, lambda r: self.fail("Reserved iteration was repeated"), empty_provider())
        self.assertEqual(state["model_calls_reported"], 2)
        self.assertEqual(state["attempts"][0]["status"], "completed")

    def test_provider_retry_is_bounded_and_charged(self):
        initialize_campaign(self.path)
        state = run_campaign(self.path, lambda r: result(status="provider_error", model_calls=1), empty_provider())
        self.assertEqual(state["iterations_reserved"], 2)
        self.assertEqual(state["model_calls_reported"], 2)
        self.assertEqual(state["stop_reason"], "repeated_provider_failure")

    def test_expired_deadline_prevents_new_calls_and_survives_resume(self):
        state = initialize_campaign(self.path)
        state["deadline"] = "2000-01-01T00:00:00+00:00"
        atomic_json(self.path / "campaign.json", state)
        state = run_campaign(self.path, lambda r: self.fail("Expired campaign called provider"), empty_provider())
        self.assertEqual(state["iterations_reserved"], 0)
        self.assertEqual(state["stop_reason"], "campaign_deadline_reached")

    def test_graph_error_is_reported_before_calls(self):
        initialize_campaign(self.path)
        provider = lambda records: {"targets": [{"id": "main", "is_main": True, "dependencies": ["main"]}]}
        with self.assertRaises(ValueError):
            run_campaign(self.path, lambda r: self.fail("Cyclic graph called provider"), provider)
        saved = json.loads((self.path / "campaign.json").read_text())
        self.assertEqual(saved["status"], "failed")
        self.assertTrue((self.path / "report.md").exists())

    def test_lock_rejects_concurrent_runner(self):
        with campaign_lock(self.path):
            with self.assertRaises(RuntimeError):
                with campaign_lock(self.path):
                    self.fail("Concurrent campaign lock acquired")

    def test_exception_summary_does_not_leak_raw_provider_error(self):
        initialize_campaign(self.path, max_iterations=1)

        def broken(request):
            raise RuntimeError("sensitive-provider-header")

        state = run_campaign(self.path, broken, empty_provider())
        self.assertEqual(state["model_calls_charged"], 3)
        self.assertNotIn("sensitive-provider-header", (self.path / "campaign.json").read_text())
        self.assertNotIn("sensitive-provider-header", (self.path / "report.md").read_text())

    def test_report_has_actual_agent_workflow_feedback_and_post_run_proof_links(self):
        state = initialize_campaign(self.path)
        native = self.path / "attempts" / "native-first"
        following = self.path / "attempts" / "native-repair"
        native.mkdir(parents=True)
        following.mkdir()
        secret_shape = "sk-or-v1-" + "z" * 32
        proposal = {"claim": "The exact test claim.", "proof": "First unfold the kernel, then simplify.",
                    "certificate": {"proof": "intro N\nsimp"}}
        verification = {"status": "failed", "summary": "Lean did not close the target.",
                        "repair_feedback": {"message": "Use the diagonal identity.", "goal": "x = x", "failing_step": "simp"}}
        first_record = {"proposal": proposal, "verification": verification,
                        "critique": {"assessment": "The local argument needs one missing rewrite. " + secret_shape,
                                     "gaps": [{"gap_id": "diagonal", "severity": "major", "description": "A diagonal rewrite is missing."}]},
                        "verification_advice": {"predicted_status": "not_verified", "diagnostic": "The compiler goal remains open.",
                                                "suggested_next_step": "Rewrite the exact diagonal formula."}}
        atomic_json(native / "summary.json", {"records": [first_record]})
        atomic_json(native / "manifest.json", {"benchmark": {"verification_contract": {"target": "MathAILab.KernelDiagonalGoal"}}})
        (native / "proof.lean").write_text("-- fixture")
        atomic_json(following / "summary.json", {"records": []})
        event = {"kind": "model_request", "stage": "Repair", "messages": [{"role": "user", "content": json.dumps({
            "feedback": {"first_actionable_error": {"message": "Delivered exact diagonal feedback."}}})}]}
        (following / "events.jsonl").write_text(json.dumps(event) + "\n")
        state["attempts"] = [
            {"iteration": 1, "target_id": "leaf", "status": "completed", "strategy": "initial", "roles": ["CA", "SA", "VA"], "run_dir": str(native)},
            {"iteration": 2, "target_id": "leaf", "status": "completed", "strategy": "repair", "roles": ["Repair"], "run_dir": str(following)}]
        exports = self.path / "checked-proofs"
        exports.mkdir()
        (exports / "leaf.lean").write_text("-- checked proof fixture")
        state["post_run_audit"] = {"checked_at": "2026-11-30T23:00:00+00:00", "additional_verified_targets": ["leaf"],
                                   "model_calls_added": 0, "iteration_slots_added": 0, "note": "Rechecked retained candidate.",
                                   "proof_exports": {"leaf": "checked-proofs/leaf.lean"}}
        original_state = json.dumps(state, sort_keys=True)
        saved_campaign = (self.path / "campaign.json").read_bytes()
        write_report(self.path, state)
        report = (self.path / "report.md").read_text(encoding="utf-8")
        for text in ("MathAILab.KernelDiagonalGoal", "CA proposal", "Actual Lean result at this iteration:** `failed`",
                     "Use the diagonal identity.", "SA assessment", "VA prediction", "Delivered exact diagonal feedback.",
                     "Post-run Lean audit", "[leaf](checked-proofs/leaf.lean)", "Model calls added: **0**"):
            self.assertIn(text, report)
        self.assertNotIn(secret_shape, report)
        self.assertEqual(json.dumps(state, sort_keys=True), original_state)
        self.assertEqual((self.path / "campaign.json").read_bytes(), saved_campaign)


if __name__ == "__main__":
    unittest.main()
