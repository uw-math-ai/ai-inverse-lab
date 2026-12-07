"""Platform-integration checks for agents/ml-research-v3 (no paid model calls).

    cd agents/ml-research-v3 && python -m unittest discover -s tests -v

The test_v3_*.py files are the harness's own V3 suite, unchanged. This file runs run.py end to end:
* the offline v3_example run (entrypoint protocol, artifacts, certified export, read-only source tree);
* a model-driven run against a local fake OpenRouter server: scripted orchestrator actions, an agent-written
  custom_ml arm (NumPy/scikit-learn) through the gate and sandbox, delegation, escalation, a malformed reply,
  without subagents every role call recorded at plan tier sol, ignored per-role model overrides;
* astra routing: with a local fake of the platform's swarm files and an approved astra account, the
  orchestrator and critic calls run as astra subagents (astra_call.py, run for real against the fake server
  with an astra key) while researchers and specialists stay on sol; with no astra account approved, and
  with lead_tier sol, every call runs on sol; AstraDispatcher's retry-on-sol and switch-off rules;
* tier refusal (a non-sol connection exits 3), the handoff signal (clean exit 0), invalid input (exit 2),
  llm platform without a connection (exit 2);
* the GPU variant: without subagents (CPU only), with no GPU server approved, and with a local fake of the
  platform's file-based swarm protocol that runs gpu_job.py for real (needs a local Python with PyTorch;
  the job falls back to the CPU when no GPU is visible).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.dont_write_bytecode = True
AGENT = Path(__file__).resolve().parents[1]

CUSTOM_CODE = '''import numpy as np
from sklearn.linear_model import Ridge


class ShrunkRidge:
    def __init__(self, alpha):
        self.alpha = alpha

    def fit(self, X, y):
        self.model = Ridge(alpha=self.alpha).fit(np.asarray(X), np.asarray(y))
        return self

    def predict(self, X):
        return self.model.predict(np.asarray(X))


def build_model(params, task, seed):
    return ShrunkRidge(params.get("alpha", 0.3))
'''

STUDY = {
    "id": "S-A", "question": "Does agent-written shrunk ridge beat library ridge (alpha=30)?",
    "matching": {"allowed_varying_factors": ["kind", "code", "params", "method", "noise_aug", "noise_scale",
                                             "target_transform"]},
    "arms": [
        {"id": "S-A.control", "role": "control", "required": True, "seed": 17, "fidelity": 1.0,
         "method": {"kind": "library", "method": "ridge", "params": {"alpha": 30.0}}},
        {"id": "S-A.treatment", "role": "treatment", "required": True, "seed": 17, "fidelity": 1.0,
         "method": {"kind": "custom_ml", "code": CUSTOM_CODE, "params": {"alpha": 0.3}}}],
    "diagnostics": [{"id": "S-A.paired", "kind": "paired", "treatment": "S-A.treatment", "control": "S-A.control"}],
    "claims": [{"id": "C-A", "kind": "comparison", "text": "custom beats control", "metric": "rel_l2",
                "treatment": "S-A.treatment", "control": "S-A.control", "operator": "at_least_better", "margin": 0.0,
                "requires_uncertainty": True, "analysis_id": "S-A.paired", "required_diagnostics": ["S-A.paired"]}]}

ACTIONS = [
    {"type": "decompose", "questions": [{"id": "Q-1", "question": "Does custom code help?", "priority": 1}]},
    {"type": "spawn", "persona": "ml", "question": "Q-1"},
    {"type": "propose_study", "owner": "researcher-003", "study": STUDY},
    {"type": "execute", "target": "S-A"},
    {"type": "delegate", "parent_id": "researcher-003", "kind": "analysis",
     "request": {"study_id": "S-A", "kind": "per_target", "question": "where is the error?"}},
    {"type": "escalate", "target": "researcher-003"},
    "not json at all",
    {"type": "stop", "rationale": "scripted test complete"},
]


class FakeOpenRouter(BaseHTTPRequestHandler):
    turn = 0

    def log_message(self, *args):
        pass

    def do_POST(self):
        prompt = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["messages"][0]["content"]
        cls = type(self)
        if "Return {objections" in prompt:
            text = json.dumps({"objections": [{"requirement": "report per-target errors", "blocking": False}]})
        elif "Return {interpretation" in prompt:
            text = json.dumps({"interpretation": "per-target errors are similar", "evidence_ids": []})
        elif "Return {study?" in prompt:
            text = json.dumps({"interpretation": "registered study looks matched"})
        elif "Return {study:" in prompt:
            text = json.dumps({"status": "no study"})
        elif "Allowed types: decompose" in prompt:
            item = ACTIONS[min(cls.turn, len(ACTIONS) - 1)]
            cls.turn += 1
            text = item if isinstance(item, str) else "```json\n" + json.dumps(item) + "\n```"
        else:
            text = json.dumps({"status": "noted"})
        model = "fake/astra-model" if self.headers.get("Authorization") == "Bearer astra-key" else "fake/sol-model"
        payload = json.dumps({"model": model, "choices": [{"message": {"content": text}}],
                              "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def run_agent(inputs: dict, env_extra: dict | None = None, script: Path = AGENT / "run.py", timeout=1200):
    tmp = Path(tempfile.mkdtemp(prefix="mlh3_test_"))
    (tmp / "out").mkdir()
    (tmp / "in.json").write_text(json.dumps(inputs), encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("AGENT_", "OPENROUTER_", "MLH_", "OMP_"))}
    env.update(AGENT_INPUT_PATH=str(tmp / "in.json"), AGENT_OUTPUT_DIR=str(tmp / "out"), OMP_NUM_THREADS="2",
               PYTHONDONTWRITEBYTECODE="1", **(env_extra or {}))
    proc = subprocess.run([sys.executable, str(script)], cwd=script.parent, env=env, capture_output=True, text=True,
                          timeout=timeout)
    result = json.loads((tmp / "out" / "result.json").read_text(encoding="utf-8"))
    return proc, result, tmp


def _tree_state():
    return {str(p.relative_to(AGENT)) for d in (".cache", ".research_memory", "runs") if (AGENT / d).exists()
            for p in [AGENT / d, *(AGENT / d).rglob("*")]}


def run_and_diff(*args, **kwargs):
    """run_agent, plus the paths the run created inside the (read-only on the platform) source tree."""
    before = _tree_state()
    out = run_agent(*args, **kwargs)
    return (*out, sorted(_tree_state() - before))


class OfflineRun(unittest.TestCase):
    def test_v3_example_offline(self):
        proc, result, tmp, created = run_and_diff({"llm": "none"})
        self.assertEqual(proc.returncode, 0, proc.stdout[-2000:] + proc.stderr[-2000:])
        self.assertIn('{"progress": 1.0}', proc.stdout)
        self.assertEqual(result["status"], "ok")
        self.assertTrue(result["final"]["certified"])
        self.assertEqual(result["studies"][0]["verdicts"][0]["outcome"], "supported")
        files = set(os.listdir(tmp / "out"))
        for name in ("report.md", "result.json", "evidence_bundle.json", "model.pkl", "manifest.json", "artifacts.jsonl"):
            self.assertIn(name, files)
        self.assertLessEqual(len(files), 100)
        self.assertEqual(set(result["tier_policy"]["roles"].values()), {"offline"})
        self.assertIsNone(result["tier_routing"])
        self.assertEqual(created, [], "the run wrote into the read-only agent source tree")


class ProviderRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), FakeOpenRouter)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def env(self, tier="sol"):
        return {"AGENT_PROVIDER": "openrouter", "OPENROUTER_BASE_URL": self.url, "OPENROUTER_API_KEY": "test-key",
                "AGENT_PLAN_TIER": tier, "NO_PROXY": "127.0.0.1"}

    def test_model_driven_program(self):
        FakeOpenRouter.turn = 0
        spec = {"program": {"max_actions": 12, "studies": [],
                            "roles": {"orchestrator": {"backend": "claude_code", "model": "claude-fable-5-1"},
                                      "critic_escalated": {"backend": "claude_code", "effort": "high"}}},
                "execution": {"ensemble": False, "bootstrap": 50}}
        proc, result, tmp, created = run_and_diff({"preset": "v3_example", "llm": "platform", "spec": spec}, self.env())
        self.assertEqual(proc.returncode, 0, proc.stdout[-3000:] + proc.stderr[-3000:])
        bundle = json.loads((tmp / "out" / "evidence_bundle.json").read_text(encoding="utf-8"))
        actions = bundle["program"]["actions"]
        self.assertEqual([a["type"] for a in actions][:6],
                         ["decompose", "spawn", "propose_study", "execute", "delegate", "escalate"])
        study = bundle["program"]["studies"]["S-A"]
        self.assertEqual(study["status"], "complete", json.dumps(study.get("completion"))[:1000])
        treatment = next(a for a in study["arms"] if a["id"] == "S-A.treatment")
        self.assertTrue(treatment["gate"]["checks"]["code_safe"])
        self.assertEqual(bundle["arm_results"]["S-A.treatment"]["status"], "ok")
        calls = [e for e in bundle["role_events"] if e.get("call_attempted")]
        self.assertTrue(calls)
        self.assertEqual({e["plan_tier"] for e in calls}, {"sol"})
        self.assertTrue(any(e.get("escalated") and e["tier"] == "researcher_escalated" for e in calls))
        self.assertTrue(any(e.get("fallback_reason") == "invalid_json" for e in bundle["role_events"]))
        self.assertEqual(result["role_plan_tiers"], ["sol"])
        self.assertGreater(result["role_tokens"], 0)
        self.assertTrue(any("program.roles.orchestrator" in n for n in result["platform_notes"]))
        self.assertTrue(any("cannot start subagents" in n for n in result["platform_notes"]))   # no astra here
        self.assertIsNone(result["tier_routing"])
        self.assertTrue(result["final"]["certified"])
        self.assertEqual(created, [])

    def astra_run(self, fake, inputs_extra=None):
        FakeOpenRouter.turn = 0
        spec = {"program": {"max_actions": 12, "studies": []}, "execution": {"ensemble": False, "bootstrap": 50}}
        try:
            return run_and_diff({"preset": "v3_example", "llm": "platform", "spec": spec, **(inputs_extra or {})},
                                {**self.env(), **fake.env()})
        finally:
            fake.stop.set()

    def test_lead_roles_on_astra_subagents(self):
        fake = FakeSwarmPlatform(Path(tempfile.mkdtemp(prefix="mlh3_swarm_")), [sys.executable],
                                 approve_gpu=False, astra_url=self.url)
        proc, result, tmp, created = self.astra_run(fake)
        self.assertEqual(proc.returncode, 0, proc.stdout[-3000:] + proc.stderr[-3000:])
        bundle = json.loads((tmp / "out" / "evidence_bundle.json").read_text(encoding="utf-8"))
        calls = [e for e in bundle["role_events"] if e.get("call_attempted")]
        lead = [e for e in calls if e["tier"].startswith(("orchestrator", "critic"))]
        other = [e for e in calls if not e["tier"].startswith(("orchestrator", "critic"))]
        self.assertTrue(lead and other)
        self.assertTrue(any(e["tier"] == "critic" for e in lead), [e["tier"] for e in lead])
        for e in lead:
            self.assertEqual((e["plan_tier"], e["response_model"]), ("astra", "fake/astra-model"), e)
            self.assertTrue(e["subagent"].startswith("astra-"))
        for e in other:
            self.assertEqual((e["plan_tier"], e["response_model"]), ("sol", "fake/sol-model"), e)
        routing = result["tier_routing"]
        self.assertEqual(routing["by_route"], {"astra_subagent": len(lead)}, routing)
        self.assertFalse(routing["disabled"])
        self.assertEqual(result["role_plan_tiers"], ["astra", "sol"])
        self.assertEqual(result["role_calls_by_tier"]["orchestrator"],
                         {"astra": sum(e["tier"] == "orchestrator" for e in lead)})
        roles = result["tier_policy"]["roles"]
        self.assertEqual({t for t, v in roles.items() if v == "astra"},
                         {"orchestrator", "orchestrator_escalated", "critic", "critic_escalated"})
        self.assertEqual({t for t, v in roles.items() if v == "sol"},
                         {"researcher", "researcher_escalated", "specialist", "specialist_escalated"})
        self.assertTrue(all(r.get("tier") == "astra" and r.get("connection") == "auto" and
                            r.get("agent") == "ml-research-v3" for r in fake.spawned), fake.spawned)
        self.assertTrue(result["final"]["certified"])
        self.assertEqual(created, [])

    def test_astra_not_approved_falls_back_to_sol(self):
        fake = FakeSwarmPlatform(Path(tempfile.mkdtemp(prefix="mlh3_swarm_")), [sys.executable], approve_gpu=False)
        proc, result, tmp, _ = self.astra_run(fake)
        self.assertEqual(proc.returncode, 0, proc.stdout[-3000:])
        routing = result["tier_routing"]
        self.assertTrue(routing["disabled"])
        self.assertIn("rejected", routing["disabled_reason"])
        self.assertEqual(set(routing["by_route"]), {"sol_fallback"})
        self.assertEqual(result["role_plan_tiers"], ["sol"])
        self.assertEqual(len(fake.errors), 1, "after the rejection no further astra spawn is attempted")
        bundle = json.loads((tmp / "out" / "evidence_bundle.json").read_text(encoding="utf-8"))
        lead = [e for e in bundle["role_events"] if e.get("call_attempted") and e["tier"].startswith("orchestrator")]
        self.assertTrue(lead and all(e.get("astra_fallback") for e in lead))

    def test_lead_tier_sol(self):
        fake = FakeSwarmPlatform(Path(tempfile.mkdtemp(prefix="mlh3_swarm_")), [sys.executable],
                                 approve_gpu=False, astra_url=self.url)
        proc, result, _, _ = self.astra_run(fake, {"lead_tier": "sol"})
        self.assertEqual(proc.returncode, 0, proc.stdout[-3000:])
        self.assertEqual(result["role_plan_tiers"], ["sol"])
        self.assertIsNone(result["tier_routing"])
        self.assertEqual(fake.spawned, [])

    def test_non_sol_tier_refused(self):
        proc, result, _ = run_agent({"llm": "platform"}, self.env(tier="astra"))
        self.assertEqual(proc.returncode, 3)
        self.assertEqual(result["status"], "tier_refused")

    def test_handoff_signal(self):
        tmp = Path(tempfile.mkdtemp(prefix="mlh3_handoff_"))
        signal = tmp / "HANDOFF_SIGNAL"
        signal.write_text("1")
        env = {**self.env(), "AGENT_HANDOFF_SIGNAL": str(signal), "AGENT_HANDOFF_FILE": str(tmp / "HANDOFF.md"),
               "AGENT_USAGE_FILE": str(tmp / "usage.json")}
        proc, result, _ = run_agent({"llm": "platform", "spec": {"program": {"studies": []}}}, env)
        self.assertEqual(proc.returncode, 0, proc.stdout[-2000:])
        self.assertEqual(result["status"], "handoff")
        self.assertEqual(result["role_calls"], 0)
        self.assertTrue((tmp / "HANDOFF.md").exists())


class InvalidInput(unittest.TestCase):
    def test_unknown_preset(self):
        proc, result, _ = run_agent({"preset": "nope", "llm": "none"})
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(result["status"], "invalid_input")

    def test_non_v3_pipeline(self):
        proc, result, _ = run_agent({"llm": "none", "spec_yaml": "pipeline: v2\n"})
        self.assertEqual(proc.returncode, 2)

    def test_bad_lead_tier(self):
        proc, result, _ = run_agent({"llm": "none", "lead_tier": "gold"})
        self.assertEqual(proc.returncode, 2)
        self.assertIn("lead_tier", result["error"])

    def test_platform_without_connection(self):
        proc, result, _ = run_agent({"llm": "platform"})
        self.assertEqual(proc.returncode, 2)
        self.assertIn("connection", result["error"])


def _torch_python():
    """A local interpreter with PyTorch, standing in for the GPU image (None: skip the dispatch test)."""
    for argv in ([sys.executable], ["py", "-3.11"], ["py", "-3.12"], ["python3"]):
        try:
            if subprocess.run([*argv, "-c", "import torch, numpy, sklearn, scipy, yaml"], capture_output=True,
                              timeout=180).returncode == 0:
                return argv
        except (OSError, subprocess.TimeoutExpired):
            continue
    return None


class FakeSwarmPlatform:
    """The platform side of agents/shared/platform_swarm.py: request, status, children and results files.

    A spawn request with gpus runs its command (python /run/parent-files/<script>) on a local interpreter, with
    the files folder copied, AGENT_OUTPUT_DIR at results/<id>/output and no provider or proxy variables."""

    def __init__(self, root: Path, python_argv, approve_gpu=True, astra_url=None):
        self.root, self.python = root, python_argv
        self.dirs = {k: root / k for k in ("requests", "children", "results", "files")}
        for d in self.dirs.values():
            d.mkdir(parents=True)
        self.servers = ([{"id": "srv-americano", "label": "americano", "gpus": 2, "mode": "gpu-only"}]
                        if approve_gpu else [])
        self.astra_url = astra_url      # an approved astra account: children call this fake OpenRouter server
        self.errors, self.spawned, self.stop = [], [], threading.Event()
        self._lock = threading.Lock()
        self._write_status()
        threading.Thread(target=self._loop, daemon=True).start()

    def env(self):
        return {"AGENT_SWARM_REQUESTS": str(self.dirs["requests"]), "AGENT_SWARM_CHILDREN": str(self.dirs["children"]),
                "AGENT_SWARM_RESULTS": str(self.dirs["results"]), "AGENT_SWARM_STATUS": str(self.root / "status.json")}

    def _write_status(self):
        with self._lock:
            status = {"children": [r["id"] for r in self.spawned], "counts": {}, "errors": list(self.errors),
                      "servers": self.servers, "connections": []}
            tmp = self.root / "status.json.tmp"
            tmp.write_text(json.dumps(status), encoding="utf-8")
            os.replace(tmp, self.root / "status.json")

    def _loop(self):
        seen = set()
        while not self.stop.is_set():
            for path in sorted(self.dirs["requests"].glob("*.json")):
                if path.name not in seen:
                    seen.add(path.name)
                    request = json.loads(path.read_text(encoding="utf-8"))
                    if request.get("action") == "spawn":
                        threading.Thread(target=self._run_child, args=(request,), daemon=True).start()
            self.stop.wait(0.2)

    def _run_child(self, request):
        cid = request["id"]
        if not request.get("gpus"):
            return self._run_astra_child(request)
        if not self.servers:
            self.errors.append({"id": cid, "error": "server not approved for this run"})
            self._write_status()
            return
        self.spawned.append(request)
        self._write_status()
        files = self.dirs["files"] / cid
        shutil.copytree(request["files"], files)
        out = self.dirs["results"] / cid / "output"
        out.mkdir(parents=True)
        argv = [*self.python, *[a.replace("/run/parent-files", str(files)) for a in request["command"][1:]]]
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("AGENT_", "OPENROUTER_", "MLH_", "OMP_", "HTTP"))}
        env.update(AGENT_OUTPUT_DIR=str(out), AGENT_GPUS=str(request["gpus"]), PYTHONDONTWRITEBYTECODE="1")
        proc = subprocess.run(argv, cwd=str(self.root), env=env, capture_output=True, text=True,
                              timeout=request.get("timeout_seconds"))
        status = "succeeded" if proc.returncode == 0 else "failed"
        error = None if status == "succeeded" else f"exit {proc.returncode}"
        result = {"status": status, "server": "americano", "error": error,
                  "artifacts": sorted(p.name for p in out.iterdir())}
        (self.dirs["results"] / cid / "result.json").write_text(json.dumps(result), encoding="utf-8")
        child = {"id": cid, "status": status, "server": "americano", "delivered": True, "error": error,
                 "log_tail": (proc.stdout + proc.stderr)[-2000:]}
        (self.dirs["children"] / f"{cid}.json").write_text(json.dumps(child), encoding="utf-8")


    def _run_astra_child(self, request):
        """A model-call subagent: python <script> in agents/<agent>, on the approved astra account."""
        cid = request["id"]
        if not self.astra_url or request.get("tier") != "astra":
            self.errors.append({"id": cid, "error": "no approved account on tier astra"})
            self._write_status()
            return
        self.spawned.append(request)
        self._write_status()
        files = self.dirs["files"] / cid
        shutil.copytree(request["files"], files)
        out = self.dirs["results"] / cid / "output"
        out.mkdir(parents=True)
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("AGENT_", "OPENROUTER_", "MLH_", "OMP_", "HTTP"))}
        env.update(AGENT_OUTPUT_DIR=str(out), AGENT_PARENT_FILES_DIR=str(files), AGENT_SWARM_CHILD_ID=cid,
                   AGENT_PROVIDER="openrouter", OPENROUTER_BASE_URL=self.astra_url, OPENROUTER_API_KEY="astra-key",
                   AGENT_PLAN_TIER="astra", NO_PROXY="127.0.0.1", PYTHONDONTWRITEBYTECODE="1")
        proc = subprocess.run([sys.executable, *request["command"][1:]], cwd=str(AGENT.parent / request["agent"]),
                              env=env, capture_output=True, text=True, timeout=request.get("timeout_seconds"))
        status = "succeeded" if proc.returncode == 0 else "failed"
        error = None if status == "succeeded" else f"exit {proc.returncode}"
        (self.dirs["results"] / cid / "result.json").write_text(json.dumps({"status": status, "error": error}),
                                                                encoding="utf-8")
        child = {"id": cid, "status": status, "server": "doppio", "delivered": True, "error": error,
                 "log_tail": (proc.stdout + proc.stderr)[-2000:]}
        (self.dirs["children"] / f"{cid}.json").write_text(json.dumps(child), encoding="utf-8")


class AstraDispatcherRules(unittest.TestCase):
    """In-process checks of astra_swarm.AstraDispatcher with a scripted swarm (no subprocesses)."""

    class Swarm:
        def __init__(self, outcomes):
            self.outcomes, self.spawned, self.root = list(outcomes), [], Path(tempfile.mkdtemp(prefix="mlh3_as_"))

        def available(self):
            return True

        def spawn(self, child_id, **kw):
            self.spawned.append((child_id, kw))

        def wait(self, ids, timeout=None):
            status, payload = self.outcomes.pop(0)
            if payload is not None:
                out = self.root / ids[0]
                out.mkdir(parents=True)
                (out / "response.json").write_text(json.dumps(payload), encoding="utf-8")
            yield {"id": ids[0], "status": status, "error": None if status == "succeeded" else status}

        def output_dir(self, child_id):
            return self.root / child_id

        def cancel(self, child_id):
            pass

    class Sol:
        model, plan_tier, calls = "sol-model", "sol", 0

        def complete(self, system, prompt, timeout=None):
            from mlharness.llm import LLMResponse
            type(self).calls += 1
            return LLMResponse('{"ok": 1}', 0.1, "platform:test", "sol-model", plan_tier="sol")

    def dispatcher(self, outcomes):
        if str(AGENT) not in sys.path:
            sys.path.insert(0, str(AGENT))
        import astra_swarm
        self.Sol.calls = 0
        swarm = self.Swarm(outcomes)
        backends, disp, _ = astra_swarm.make_astra_backends(swarm, Path(tempfile.mkdtemp()), self.Sol(),
                                                             {"critic_escalated"}, log=lambda m: None)
        return swarm, backends, disp

    def test_success_failure_and_switch_off(self):
        ok = ("succeeded", {"text": '{"a": 1}', "model": "astra-model", "plan_tier": "astra", "provider": "claude"})
        bad = ("failed", None)
        swarm, backends, disp = self.dispatcher([ok, bad, ("succeeded", {"error": "HTTP 500"}), bad])
        self.assertNotIn("critic_escalated", backends)      # a role switched off in the spec stays off
        orch = backends["orchestrator"]
        r = orch.complete("s", "p")
        self.assertEqual((r.plan_tier, r.model), ("astra", "astra-model"))
        for _ in range(3):                                   # three failures: each retried on sol, then off
            self.assertEqual(orch.complete("s", "p").plan_tier, "sol")
        self.assertTrue(disp.disabled)
        self.assertEqual(backends["critic"].complete("s", "p").plan_tier, "sol")
        self.assertEqual(len(swarm.spawned), 4)              # nothing spawned once switched off
        self.assertEqual(self.Sol.calls, 4)
        self.assertEqual(disp.summary()["by_route"], {"astra_subagent": 1, "sol_fallback": 4})
        _, kw = swarm.spawned[0]
        self.assertEqual((kw["tier"], kw["connection"], kw["command"]), ("astra", "auto", ["python", "astra_call.py"]))

    def test_named_account_still_requests_astra(self):
        if str(AGENT) not in sys.path:
            sys.path.insert(0, str(AGENT))
        import astra_swarm
        ok = ("succeeded", {"text": '{"a": 1}', "model": "astra-model", "plan_tier": "astra", "provider": "claude"})
        swarm = self.Swarm([ok])
        backends, _, _ = astra_swarm.make_astra_backends(swarm, Path(tempfile.mkdtemp()), self.Sol(), set(),
                                                         connection="lab-claude-1", log=lambda m: None)
        backends["orchestrator"].complete("s", "p")
        _, kw = swarm.spawned[0]
        self.assertEqual((kw["connection"], kw["tier"]), ("lab-claude-1", "astra"))

    def test_rejection_switches_off_at_once(self):
        swarm, backends, disp = self.dispatcher([("rejected", None)])
        self.assertEqual(backends["critic"].complete("s", "p").plan_tier, "sol")
        self.assertTrue(disp.disabled)
        backends["orchestrator"].complete("s", "p")
        self.assertEqual(len(swarm.spawned), 1)


TORCH_STUDY = {
    "id": "S-torch", "question": "Does a small torch MLP beat a heavily regularised ridge?", "priority": 1,
    "matching": {"allowed_varying_factors": ["kind", "method", "params", "features", "scaler", "pca"]},
    "arms": [
        {"id": "S-torch.control", "role": "control", "required": True, "seed": 17, "fidelity": 1.0,
         "method": {"kind": "library", "method": "ridge", "params": {"alpha": 10000.0}, "features": "raw",
                    "scaler": "standard", "pca": 0}},
        {"id": "S-torch.treatment", "role": "treatment", "required": True, "seed": 17, "fidelity": 1.0,
         "method": {"kind": "library", "method": "torch_mlp", "features": "raw", "scaler": "standard", "pca": 0,
                    "params": {"hidden": [64, 64], "epochs": 60, "batch_size": 64, "lr": 0.003}}}],
    "diagnostics": [{"id": "S-torch.paired", "kind": "paired", "treatment": "S-torch.treatment",
                     "control": "S-torch.control", "required": True}],
    "claims": [{"id": "C-torch", "kind": "comparison", "text": "torch MLP beats the control", "metric": "rel_l2",
                "treatment": "S-torch.treatment", "control": "S-torch.control", "operator": "at_least_better",
                "margin": 0.0, "requires_uncertainty": True, "analysis_id": "S-torch.paired",
                "required_diagnostics": ["S-torch.paired"]}]}


class GpuVariant(unittest.TestCase):
    script = AGENT.parent / "ml-research-v3-gpu" / "run.py"

    def test_gpu_wrapper_without_subagents(self):
        proc, result, _ = run_agent({"llm": "none"}, script=self.script)
        self.assertEqual(proc.returncode, 0, proc.stdout[-2000:] + proc.stderr[-2000:])
        self.assertTrue(result["gpu_agent"])
        self.assertEqual(result["status"], "ok")
        self.assertFalse(result["gpu_subagents"]["enabled"])
        self.assertTrue(any("cannot start subagents" in n for n in result["platform_notes"]))

    def test_gpu_server_not_approved(self):
        fake = FakeSwarmPlatform(Path(tempfile.mkdtemp(prefix="mlh3_swarm_")), [sys.executable], approve_gpu=False)
        try:
            proc, result, _ = run_agent({"llm": "none"}, fake.env(), script=self.script)
        finally:
            fake.stop.set()
        self.assertEqual(proc.returncode, 0, proc.stdout[-2000:])
        self.assertFalse(result["gpu_subagents"]["enabled"])
        self.assertTrue(any("tick americano" in n for n in result["platform_notes"]))

    def test_torch_arms_on_fake_gpu_subagents(self):
        python = _torch_python()
        if python is None:
            self.skipTest("no local Python with PyTorch to stand in for the GPU image")
        fake = FakeSwarmPlatform(Path(tempfile.mkdtemp(prefix="mlh3_swarm_")), python)
        spec = {"constraints": {"allowed_methods": ["ridge", "torch_mlp"]},
                "program": {"questions": [{"id": "Q-torch", "question": "torch vs ridge", "priority": 1}],
                            "studies": [TORCH_STUDY]},
                "budget": {"wall_seconds": 900, "experiment_timeout": 120}}
        try:
            proc, result, tmp, created = run_and_diff({"llm": "none", "spec": spec}, fake.env(), script=self.script)
        finally:
            fake.stop.set()
        self.assertEqual(proc.returncode, 0, proc.stdout[-3000:] + proc.stderr[-3000:])
        gpu = result["gpu_subagents"]
        self.assertTrue(gpu["enabled"], result["platform_notes"])
        bundle = json.loads((tmp / "out" / "evidence_bundle.json").read_text(encoding="utf-8"))
        treatment = bundle["arm_results"]["S-torch.treatment"]
        self.assertEqual(treatment["status"], "ok", json.dumps(treatment)[:2000])
        self.assertTrue(str(treatment.get("device", "")).startswith("americano:"), treatment.get("device"))
        self.assertFalse(str(bundle["arm_results"]["S-torch.control"].get("device", "")).startswith("americano"))
        modes = {d["mode"]: d["status"] for d in gpu["dispatches"]}
        self.assertEqual(modes.get("method_eval"), "succeeded", gpu["dispatches"])
        self.assertTrue(all(r.get("gpus") == 1 and r.get("server") == "americano" for r in fake.spawned))
        self.assertTrue(result["final"]["certified"], json.dumps(result["final"])[:1000])
        if "torch_mlp" in " ".join(result["final"]["labels"]):     # a torch winner is exported on the GPU too
            self.assertEqual(modes.get("final_v3"), "succeeded", gpu["dispatches"])
            self.assertIn("model.pkl", os.listdir(tmp / "out"))
        self.assertEqual(created, [])


if __name__ == "__main__":
    unittest.main()
