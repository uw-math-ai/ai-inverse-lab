"""Provider isolation and continuation regressions. No paid requests."""
from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import httpx
from langchain.chat_models import init_chat_model

from workflow import credentials
from workflow.backends import DemoBackend, OpenRouterBackend
from workflow.benchmarks import load_benchmark
from workflow.runtime import RunConfig, run_workflow
from workflow.schemas import Proposal


class OpenRouterTests(unittest.TestCase):
    def test_protocol_routes_only_to_openrouter_and_records_provider_cost(self):
        packet = load_benchmark("bench-affine-injective")
        messages = [{"role": "user", "content": json.dumps({"benchmark": packet})}]
        proposal = DemoBackend().invoke("Repair", Proposal, messages)["parsed"]
        seen = []
        def respond(request):
            seen.append(request)
            return httpx.Response(200, json={"id": "router-test", "object": "chat.completion", "created": 1,
                "model": "openai/gpt-5.1", "choices": [{"index": 0, "finish_reason": "stop",
                "message": {"role": "assistant", "content": json.dumps(proposal)}}],
                "usage": {"prompt_tokens": 7, "completion_tokens": 5, "total_tokens": 12, "cost": 0.002}})
        with httpx.Client(transport=httpx.MockTransport(respond)) as client:
            def construct(*args, **kwargs):
                return init_chat_model(*args, **kwargs, http_client=client)
            with patch("workflow.backends.openrouter_api_key", return_value="ROUTER_TEST_SECRET"), \
                 patch("workflow.backends.openai_api_key", side_effect=AssertionError("Must not read OpenAI key")), \
                 patch("langchain.chat_models.init_chat_model", side_effect=construct):
                backend = OpenRouterBackend("openai/gpt-5.1", 16000, 1, "high")
                result = backend.invoke("CA", Proposal, messages)
        self.assertEqual(len(seen), 1)
        self.assertEqual(str(seen[0].url), "https://openrouter.ai/api/v1/chat/completions")
        self.assertEqual(seen[0].headers["Authorization"], "Bearer ROUTER_TEST_SECRET")
        body = json.loads(seen[0].content)
        self.assertEqual(body["provider"], {"require_parameters": True})
        self.assertEqual(body["reasoning"], {"effort": "high"})
        self.assertEqual(body["response_format"]["type"], "json_schema")
        self.assertEqual(result["billing"], {"provider": "openrouter", "cost_usd": 0.002})
        self.assertNotIn("ROUTER_TEST_SECRET", json.dumps(result))

    def test_no_fallback_and_sanitized_errors(self):
        with patch("workflow.backends.openrouter_api_key", return_value=None), \
             patch("workflow.backends.openai_api_key", side_effect=AssertionError("Must not read OpenAI key")):
            with self.assertRaisesRegex(ValueError, "fallback is disabled"):
                OpenRouterBackend("openai/gpt-5.1", 16000, 1)
        backend = OpenRouterBackend.__new__(OpenRouterBackend)
        with patch("workflow.backends.OpenAIBackend.invoke", side_effect=RuntimeError("SENSITIVE_PROVIDER_BODY")):
            with self.assertRaises(RuntimeError) as caught:
                backend.invoke("CA", Proposal, [])
            self.assertNotIn("SENSITIVE", str(caught.exception))

    def test_private_key_is_separate_and_never_uses_openai_environment(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(credentials, "OPENROUTER_KEY_FILE", Path(directory) / "secrets" / "openrouter.key"), \
             patch.dict(os.environ, {"OPENAI_API_KEY": "OPENAI_TEST_ONLY", "OPENROUTER_API_KEY": ""}):
            self.assertIsNone(credentials.openrouter_api_key())
            credentials.save_openrouter_key("sk-or-v1-private-test-key")
            self.assertEqual(credentials.openrouter_api_key(), "sk-or-v1-private-test-key")
            self.assertEqual(credentials.OPENROUTER_KEY_FILE.stat().st_mode & 0o777, 0o600)

    def test_continuation_rechecks_checkpoint_and_keeps_provider_histories_separate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            parent, old = run_workflow(RunConfig(rounds=2, budget_policy="iterations", benchmark_id="bench-affine-injective"), root)
            original = (parent / "summary.json").read_bytes()
            path, new = run_workflow(RunConfig(backend="openrouter", model="openai/test-model", verifier_model="openai/test-model",
                rounds=2, budget_policy="iterations", benchmark_id="bench-affine-injective", resume_from=str(parent)), root, DemoBackend())
            self.assertEqual(new["status"], "completed", new["error"])
            self.assertEqual([r["iteration"] for r in new["records"]], [3, 4])
            self.assertEqual([r["role"] for r in new["agent_evaluations"]], ["Repair", "SA", "VA"]*2)
            self.assertEqual(new["continuation"]["run_id"], old["run_id"])
            self.assertEqual(new["verified_proof_run_id"], old["run_id"])
            self.assertEqual(new["model_calls"], 6)
            request = json.loads(new["agent_evaluations"][0]["input"][-1]["content"])
            self.assertEqual(request["proposal"], old["records"][-1]["proposal"])
            self.assertIsNotNone(request["verified_checkpoint"])
            self.assertTrue((path / "verified-proof.lean").exists())
            self.assertEqual((parent / "summary.json").read_bytes(), original)
            # A continuation may not silently reset a total run budget.
            _, over = run_workflow(RunConfig(rounds=45, benchmark_id="bench-affine-injective", resume_from=str(parent)), root, DemoBackend())
            self.assertEqual(over["status"], "failed")
            self.assertEqual(over["model_calls"], 0)


if __name__ == "__main__":
    unittest.main()
