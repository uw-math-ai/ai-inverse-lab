"""Read-only campaign catalog fixtures; no live models or compiler execution."""

from pathlib import Path
import json
import tempfile
import unittest

from workflow.dashboard import APIError, DashboardStore
from workflow.q_campaign import atomic_json, initialize_campaign


class CampaignDashboardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.store = DashboardStore(self.root, start_worker=False)
        self.directory = self.root / "q-campaign-fixture"
        self.state = initialize_campaign(self.directory, config={"backend": "openrouter", "model": "openai/gpt-5.1"})

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def save(self):
        atomic_json(self.directory / "campaign.json", self.state)

    def test_parent_visible_without_native_manifest_or_zero_run_fallback(self):
        self.state.update(status="running", iterations_reserved=2, model_calls_reported=3,
                          model_calls_charged=6, verified_targets=["midpoint"], initial_verified_targets=["midpoint"],
                          verification_receipts={"midpoint": {"status": "verified"}},
                          targets=[{"id": "midpoint", "dependencies": [], "status": "verified"},
                                   {"id": "main", "is_main": True, "dependencies": ["midpoint"], "status": "ready"}],
                          attempts=[{"iteration": 1, "target_id": "leaf", "strategy": "initial", "status": "completed",
                                     "model_calls": 3, "roles": ["CA", "SA", "VA"]},
                                    {"iteration": 2, "target_id": "leaf", "strategy": "repair", "status": "running"}])
        self.save()
        data = self.store.run_detail(self.directory.name)
        run = data["run"]
        self.assertEqual(run["pipeline"], "q_campaign")
        self.assertEqual(run["status"], "running")
        self.assertEqual(run["backend"], "openrouter")
        self.assertEqual(run["iteration_count"], 1)
        self.assertEqual(run["iterations_reserved"], 2)
        self.assertEqual(run["model_calls"], 3)
        self.assertEqual(run["target_counts"]["baseline_verified"], 1)
        self.assertFalse(run["has_verified_proof"])
        self.assertFalse(run["main_verified"])
        self.assertIsNone(run["final_score"])
        self.assertEqual(data["available_files"], ["report.md"])

    def test_only_main_success_receipt_has_full_theorem_score(self):
        self.state.update(status="succeeded", stop_reason="main_theorem_lean_verified", verified_targets=["main"],
                          targets=[{"id": "main", "is_main": True, "dependencies": [], "status": "verified"}])
        self.save()
        self.assertIsNone(self.store.run_detail(self.directory.name)["run"]["final_score"])
        self.state["verification_receipts"] = {"main": {"status": "verified"}}
        self.save()
        run = self.store.run_detail(self.directory.name)["run"]
        self.assertEqual(run["final_score"], 3)
        self.assertTrue(run["main_verified"])

    def test_native_attempt_links_confined_and_original_details_unchanged(self):
        native = self.directory / "attempts" / "native-run"
        native.mkdir(parents=True)
        atomic_json(native / "manifest.json", {"run_id": "native-run", "mode": "multi", "backend": "openrouter"})
        self.state["attempts"] = [{"iteration": 1, "target_id": "leaf", "status": "completed", "run_dir": str(native)},
                                  {"iteration": 2, "target_id": "leaf", "status": "failed", "run_dir": str(self.root.parent / "outside")}]
        self.save()
        data = self.store.run_detail(self.directory.name)
        self.assertEqual(data["records"][0]["native_run_id"], "native-run")
        self.assertIsNone(data["records"][1]["native_run_id"])
        self.assertNotIn("run_dir", data["records"][0])
        self.assertEqual(self.store.run_detail("native-run")["run"]["pipeline"], "classic")

    def test_attempt_links_survive_clone_to_another_machine(self):
        for name in ("native-windows", "native-posix"):
            native = self.directory / "attempts" / name
            native.mkdir(parents=True)
            atomic_json(native / "manifest.json", {"run_id": name, "mode": "multi", "backend": "openrouter"})
        self.state["attempts"] = [
            {"iteration": 1, "target_id": "leaf", "status": "completed",
             "run_dir": "C:\\Users\\someone\\elsewhere\\workflow\\runs\\q-campaign-fixture\\attempts\\native-windows"},
            {"iteration": 2, "target_id": "leaf", "status": "completed",
             "run_dir": "/home/someone/elsewhere/workflow/runs/q-campaign-fixture/attempts/native-posix/"},
            {"iteration": 3, "target_id": "leaf", "status": "failed",
             "run_dir": "C:\\Users\\someone\\runs\\q-campaign-fixture\\attempts\\missing"},
            {"iteration": 4, "target_id": "leaf", "status": "failed",
             "run_dir": "C:\\Users\\someone\\runs\\q-campaign-fixture\\attempts\\.."},
        ]
        self.save()
        records = self.store.run_detail(self.directory.name)["records"]
        self.assertEqual([r["native_run_id"] for r in records], ["native-windows", "native-posix", None, None])
        self.assertEqual(self.store.run_detail("native-windows")["run"]["id"], "native-windows")

    def test_dashboard_does_not_publish_configuration_or_raw_campaign_file(self):
        self.state["config"]["unexpected_private_value"] = "fixture-sensitive"
        self.save()
        data = self.store.run_detail(self.directory.name)
        self.assertNotIn("fixture-sensitive", json.dumps(data))
        with self.assertRaises(APIError):
            self.store.run_file(self.directory.name, "campaign.json")
        atomic_json(self.directory / "campaign-ledger.json", {"targets": [], "receipts": {}})
        self.assertEqual(self.store.run_file(self.directory.name, "campaign-ledger.json"), self.directory / "campaign-ledger.json")


if __name__ == "__main__":
    unittest.main()
