"""Model routing with fallbacks, the Lean repair loops and the shared Lean + Mathlib install.

No Lean, network or model: a fake Lean marks every declaration line containing BAD (or proving False) as an error,
and mock subagents run through tests/fake_platform.py. Run with the other unit tests:
    python -m unittest tests.test_units tests.test_research
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
AGENT = HERE.parent
for p in (str(HERE), str(AGENT), str(AGENT.parent / "shared")):
    if p not in sys.path:
        sys.path.insert(0, p)

from fake_platform import FakePlatform  # noqa: E402
from lps import lean_env, llm, routing  # noqa: E402
from lps.lean_env import CompileResult, Message  # noqa: E402
from lps.llm import LLMError, LLMResponse  # noqa: E402
from lps.routing import Route, Router  # noqa: E402

QUIET = lambda *_: None  # noqa: E731


# ------------------------------------------------------------------------------------------ fakes
class FakeLean:
    """Stands in for LeanEnv: a declaration line containing BAD, or proving False, is an error."""
    mode, version, notes, shared, prelude = "fake", "fake 4.36", [], False, ["Mathlib"]

    def __init__(self, crash: bool = False):
        self.sources: list[str] = []
        self.crash = crash

    def header(self, context: str = "", imports=None) -> str:
        return "import Mathlib\n\nset_option autoImplicit false\n\n" + (context.rstrip() + "\n\n" if context.strip() else "")

    def compile(self, source: str, timeout: float = 600) -> CompileResult:
        self.sources.append(source)
        if self.crash:
            return CompileResult(returncode=137, raw_tail="Killed")
        res = CompileResult(returncode=0, seconds=0.01)
        for i, line in enumerate(source.splitlines(), 1):
            if ("example" in line or "theorem" in line) and ("BAD" in line or ": False :=" in line):
                res.messages.append(Message("error", i, 0, i, 1, "fake error: BAD is not defined"))
        if res.messages:
            res.returncode = 1
        return res

    def child_spec(self):
        return None

    def using_full_mathlib(self):
        return True

    def describe(self):
        return {"mode": self.mode, "version": self.version, "prelude": self.prelude, "notes": []}


class Scripted:
    """An LLM that returns the given replies in order (the last one repeats)."""

    def __init__(self, replies: list, fail_after: int | None = None):
        self.replies, self.prompts, self.fail_after = replies, [], fail_after

    def complete(self, system, prompt, timeout=0):
        self.prompts.append(prompt)
        if self.fail_after is not None and len(self.prompts) > self.fail_after:
            raise LLMError("plan used up", "usage_limit")
        r = self.replies[min(len(self.prompts) - 1, len(self.replies) - 1)]
        return LLMResponse(json.dumps(r) if not isinstance(r, str) else r, "m-test", "test", 0.0, 0.01, 10, 5)


def fake_builder(calls: list, delay: float = 0.3, modules=("Mathlib",)):
    def build(tmp: Path, log=print, *, version, rev):
        calls.append(time.time())
        time.sleep(delay)
        lean = tmp / "toolchain" / "bin" / "lean"
        lean.parent.mkdir(parents=True)
        lean.write_bytes(b"not really lean")
        os.chmod(lean, 0o755)
        lib = tmp / "project" / ".lake" / "packages" / "mathlib" / ".lake" / "build" / "lib" / "lean"
        for m in modules:
            f = lib / (m.replace(".", "/") + ".olean")
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b"olean")
        return {"lean_bin": "toolchain/bin/lean", "lean_path": [str(lib.relative_to(tmp)).replace(os.sep, "/")]}
    return build


# ---------------------------------------------------------------------------------------- routing
class Classify(unittest.TestCase):
    def test_used_up_accounts_leave_no_route(self):
        r = Router({"worker": [{"connection": "a"}, {"connection": "b"}]})
        r.mark(r.pick("prover")[0], "usage_limit", "a used up")
        self.assertIsNotNone(r.pick("prover")[0])
        r.mark(r.pick("prover")[0], "rate_limit", "b busy")
        route, _, wait, _ = r.pick("prover")
        self.assertIsNone(route)
        self.assertIsNotNone(wait)                  # cooling down only: not "no route"
        r.mark(r.chain("prover")[1][1], "usage_limit", "b used up")
        route, _, wait, _ = r.pick("prover")
        self.assertTrue(route is None and wait is None)

    def test_instant_cli_exit_is_an_account_problem(self):
        q = routing.quick_cli_failure
        self.assertTrue(q("LLMError: codex CLI exited with code 1", 3.27))
        self.assertFalse(q("LLMError: codex CLI exited with code 1", 400))     # a long call that failed: the prompt
        self.assertFalse(q("LLMError: codex CLI exited with code 1", None))
        self.assertFalse(q("claude timed out after 900s", 2))

    def test_kinds(self):
        c = routing.classify
        self.assertEqual(c("usage_limit: the plan is used up"), "usage_limit")
        self.assertEqual(c("Claude AI usage limit reached|1765000000"), "usage_limit")
        self.assertEqual(c("You've hit your usage limit. Upgrade to Pro"), "usage_limit")
        self.assertEqual(c('{"error": {"code": "insufficient_quota"}}'), "usage_limit")
        self.assertEqual(c("codex HTTP 429"), "rate_limit")
        self.assertEqual(c("Rate limit exceeded, retry later"), "rate_limit")
        self.assertEqual(c("The model `gpt-9` does not exist or you do not have access to it."), "model_unavailable")
        self.assertEqual(c("model_unavailable: openrouter HTTP 400"), "model_unavailable")
        self.assertEqual(c("invalid model name"), "model_unavailable")
        for other in ("LLMError: codex CLI exited with code 1", "claude timed out after 900s", "", None,
                      "LLMError: this job has no model connection (AGENT_PROVIDER is unset)", "no response (failed)"):
            self.assertIsNone(c(other), other)

    def test_llm_error_carries_the_kind(self):
        e = LLMError("claude reported an error result", "usage_limit")
        self.assertTrue(str(e).startswith("usage_limit: ") and e.kind == "usage_limit")
        self.assertIsNone(LLMError("plain").kind)

    def test_capability_rejections(self):
        self.assertEqual(routing.capability_rejection("Invalid caches: Extra inputs are not permitted"), "caches")
        self.assertEqual(routing.capability_rejection("Invalid model: Extra inputs are not permitted"), "model")
        self.assertEqual(routing.capability_rejection("Invalid memory_mb: Input should be less than or equal to 4096"),
                         "memory_mb")
        self.assertEqual(routing.capability_rejection("memory_mb may not exceed the agent manifest (4096)"), "memory_mb")
        self.assertIsNone(routing.capability_rejection('Account "x" is not approved for this swarm'))


class Chains(unittest.TestCase):
    def test_legacy_inputs_map_to_the_old_routing(self):
        r = Router(None, lead_tier="astra", astra_connection="acct-astra", worker_connection="acct-w")
        name, chain = r.chain("planner")
        self.assertEqual(name, "legacy-lead")
        self.assertEqual([x.key for x in chain], [("acct-astra", None, "astra"), ("acct-w", None, "sol")])
        self.assertTrue(all(x.legacy for x in chain))
        self.assertEqual([x.key for x in r.chain("prover")[1]], [("acct-w", None, "sol")])
        self.assertEqual([x.key for x in Router(None, lead_tier="sol").chain("critic")[1]], [("auto", None, "sol")])
        self.assertTrue(Router(None).astra_on())
        self.assertFalse(Router(None, lead_tier="sol").astra_on())

    def test_resolution_order(self):
        models = {"default": [{"connection": "d"}], "lead": [{"connection": "l", "model": "big"}],
                  "planner": [{"connection": "p", "model": "plan-model", "tier": "astra"}]}
        r = Router(models)
        self.assertEqual(r.chain("planner")[1][0].key, ("p", "plan-model", "astra"))
        self.assertEqual(r.chain("critic")[1][0].key, ("l", "big", None))
        self.assertEqual(r.chain("prover")[1][0].key, ("d", None, None))
        r2 = Router({"worker": [{"connection": "w"}]}, lead_tier="astra")
        self.assertEqual(r2.chain("judge")[0], "legacy-lead")       # no lead/default chain: legacy inputs
        self.assertEqual(r2.chain("formalizer")[0], "worker")

    def test_parse_errors(self):
        for bad in ([], {"Lead": [{"connection": "a"}]}, {"lead": []}, {"lead": [{"connection": "a", "x": 1}]},
                    {"lead": [{"connection": ""}]}, {"lead": [{"model": 5}]}, {"lead": [{}] * 9}):
            with self.assertRaises(ValueError, msg=bad):
                routing.parse_models(bad)
        self.assertEqual(routing.parse_models({"lead": [{"model": "m"}]})["lead"][0].connection, "auto")
        self.assertIsNone(routing.parse_models({"lead": [{"connection": "parent"}]})["lead"][0].connection)

    def test_marking(self):
        now = [1000.0]
        r = Router({"lead": [{"connection": "a", "model": "m1"}, {"connection": "b"}],
                    "worker": [{"connection": "a", "model": "m2"}, {"connection": "auto", "tier": "sol"},
                               {"connection": "c"}]}, cooldown=600, clock=lambda: now[0])
        # a usage limit on named account a removes it from every chain
        r.mark(r.pick("planner")[0], "usage_limit", "plan used up")
        self.assertEqual(r.pick("planner")[0].connection, "b")
        self.assertEqual(r.pick("prover")[0].connection, "auto")
        # a rate limit on auto cools it down for 10 minutes
        r.mark(r.pick("prover")[0], "rate_limit", "429")
        self.assertEqual(r.pick("prover")[0].connection, "c")
        now[0] += 601
        self.assertEqual(r.pick("prover")[0].connection, "auto")
        # an unknown model removes only that (connection, model) entry
        r.mark(Route("c", None, None), "model_unavailable", "no such model")
        r.mark(r.pick("prover")[0], "usage_limit", "auto plan used up")        # auto: cooldown, not death
        route, _, wait, _ = r.pick("prover")
        self.assertIsNone(route)
        self.assertAlmostEqual(wait, 600, delta=1)
        r.mark(Route("b", None, None), "rejected", "not approved")
        route, _, wait, _ = r.pick("planner")
        self.assertEqual((route, wait), (None, None))
        self.assertIn("used up", r.exhausted_reason("planner"))


    def test_busy_accounts_hand_new_calls_to_idle_backups(self):
        r = Router({"worker": [{"connection": "harrison"}, {"connection": "kushal"}, {"connection": "lucy"}]})
        self.assertEqual(r.pick("prover", {"harrison"})[0].connection, "kushal")
        self.assertEqual(r.pick("prover", {"harrison", "kushal"})[0].connection, "lucy")
        # every usable account busy: the first one is used and the call waits its turn there
        route, index, wait, _ = r.pick("prover", {"harrison", "kushal", "lucy"})
        self.assertEqual((route.connection, index, wait), ("harrison", 0, None))
        # a used-up account is skipped even when it is idle
        r.mark(Route("kushal", None, None), "usage_limit", "plan used up")
        self.assertEqual(r.pick("prover", {"harrison"})[0].connection, "lucy")
        self.assertEqual(r.pick("prover")[0].connection, "harrison")


class DispatcherFallback(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _disp(self, fp, **kw):
        from lps import swarm as lswarm
        return lswarm.Dispatcher(self.d / "stage", log=QUIET, **kw)

    def test_usage_limit_moves_to_the_next_entry_and_stays_there(self):
        models = {"worker": [{"connection": "acct-a", "model": "m-limited"}, {"connection": "acct-b", "model": "m-ok"}]}
        req = {"system": "", "prompt": "", "brief": {}, "mock": {"errors": {"m-limited": "usage_limit: plan used up"},
                                                                 "proofs": {"*": ["by simp"]}}}
        with FakePlatform(self.d / "p") as fp, mock.patch.dict(os.environ, fp.env()):
            disp = self._disp(fp, llm_mode="mock", models=models, max_total=6)
            f = disp.call("prover", req, timeout=90)
            self.assertTrue(f.ok, f.error)
            self.assertEqual((f.meta["model"], f.meta["served_model"]), ("m-ok", "m-ok"))
            self.assertEqual(f.meta["fallbacks"][0]["kind"], "usage_limit")
            self.assertEqual(f.meta["retry_of"], f.child_id.rsplit("-r", 1)[0])
            g = disp.call("prover", req, timeout=90)            # later calls skip the used-up entry
            self.assertEqual(g.meta["model"], "m-ok")
            self.assertEqual(len(fp.spawn_log), 3)
            self.assertTrue(all(r.get("connection") == "none" for r in fp.spawn_log))     # mock: never an account
            self.assertTrue(all("model" not in r for r in fp.spawn_log))   # platform support was not detected
            summary = disp.model_summary()
            self.assertEqual(summary["fallbacks"], 1)
            self.assertEqual(summary["calls_by_route"]["acct-b/m-ok"]["calls"], 2)

    def test_every_entry_used_up_fails_the_call_clearly(self):
        models = {"lead": [{"connection": "a", "model": "m1"}]}
        req = {"system": "", "prompt": "", "brief": {}, "mock": {"errors": {"m1": "insufficient_quota"}}}
        with FakePlatform(self.d / "p") as fp, mock.patch.dict(os.environ, fp.env()):
            disp = self._disp(fp, llm_mode="mock", models=models, max_total=6)
            f = disp.call("critic", req, timeout=90)
            self.assertFalse(f.ok)
            self.assertIn("every model route for critic", f.error)
            self.assertEqual(len(fp.spawn_log), 1)

    def test_rejected_account_falls_back_and_request_carries_the_model(self):
        models = {"lead": [{"connection": "acct-a", "tier": "astra"}, {"connection": "acct-b", "model": "x-model"}]}
        reject = lambda r: 'Account "acct-a" is not approved for this swarm' if r.get("connection") == "acct-a" else None  # noqa: E731
        with FakePlatform(self.d / "p", reject=reject) as fp, mock.patch.dict(os.environ, fp.env()):
            os.environ.pop("AGENT_PROVIDER", None)
            disp = self._disp(fp, llm_mode="platform", models=models, max_total=6)
            f = disp.call("critic", {"system": "", "prompt": ""}, timeout=90)
            self.assertEqual([r.get("connection") for r in fp.spawn_log], ["acct-a", "acct-b"])
            self.assertEqual(fp.spawn_log[0].get("tier"), "astra")
            self.assertNotIn("tier", fp.spawn_log[1])                 # named account, no tier given: none sent
            # the parent's datasets (a growing study folder) are never uploaded to a model child
            self.assertTrue(all(r.get("datasets") == [] for r in fp.spawn_log))
            self.assertIn("AGENT_PROVIDER", f.error)                  # no real connection in this test
            self.assertEqual(f.response["requested_model"], "x-model")
            self.assertEqual(f.meta["fallbacks"][0]["kind"], "rejected")

    def test_older_platform_rejecting_caches_is_retried_without_them(self):
        program = ("def instances(rng):\n    yield from range(50)\ndef hypotheses(x): return True\n"
                   "def conclusion(x): return True\ndef control(x): return x != 3\ndef certify(x): return False\n")
        reject = lambda r: "Invalid caches: Extra inputs are not permitted" if "caches" in r else None  # noqa: E731
        with FakePlatform(self.d / "p", reject=reject) as fp, \
                mock.patch.dict(os.environ, {**fp.env(), "AGENT_CACHE_DIR": str(self.d)}):
            disp = self._disp(fp, llm_mode="mock", max_total=6)
            [f] = disp.gather([("sandbox", {"job": {"kind": "universal", "seconds": 2}, "program": program}, "s")])
            self.assertEqual(fp.spawn_log[0].get("caches"), [])
            self.assertNotIn("caches", fp.spawn_log[1])
            self.assertFalse(disp.caps["caches"])
            self.assertEqual((f.response or {}).get("result", {}).get("verdict"), "none", f.error)


class RequestModel(unittest.TestCase):
    def test_request_model_wins(self):
        env = {"AGENT_PROVIDER": "claude", "AGENT_MODEL": "env-model", "CLAUDE_MODEL": "claude-var"}
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, env):
            self.assertEqual(llm.make_platform_llm(Path(d), model="req-model").model, "req-model")
            self.assertEqual(llm.make_platform_llm(Path(d), model="").model, "env-model")
            os.environ.pop("AGENT_MODEL")
            self.assertEqual(llm.make_platform_llm(Path(d)).model, "claude-var")

    def test_role_call_passes_the_model(self):
        import role_call
        rec = role_call.run_call({"role": "critic", "llm": "mock", "system": "", "prompt": "", "model": "picked"},
                                 log=QUIET)
        self.assertEqual((rec["model"], rec["requested_model"], rec["error"]), ("picked", "picked", None))
        rec = role_call.run_call({"role": "critic", "llm": "mock", "system": "", "prompt": "", "model": "gone",
                                  "mock": {"errors": {"gone": "model not found"}}}, log=QUIET)
        self.assertEqual(rec["error_kind"], "model_unavailable")
        self.assertTrue(rec["error"].startswith("model_unavailable:"))


# ------------------------------------------------------------------------------------ repair loops
class ChildRepair(unittest.TestCase):
    TARGET = {"binders": "(n : ℕ)", "conclusion": "n + 0 = n", "context_decls": ["theorem L_a (n : ℕ) : n = n"],
              "forbidden": ["L_a"]}

    def checker(self, lean=None):
        from lps.repair import ChildLean
        return ChildLean(lean or FakeLean(), "", 200000, 60)

    def test_prover_repairs_until_lean_accepts(self):
        from lps.repair import repair_loop
        lean = FakeLean()
        model = Scripted([{"proofs": ["by BAD", "by sorry", "by exact L_a n"]}, {"proofs": ["by simp"]}])
        out = repair_loop(model, {"role": "prover", "system": "s", "prompt": "P", "brief": {"target": self.TARGET}},
                          self.checker(lean), rounds=4, log=QUIET)
        self.assertEqual((out["lean"]["status"], out["lean"]["rounds"]), ("accepted", 2))
        self.assertEqual(json.loads(out["text"])["proofs"][0], "by simp")
        self.assertIn("fake error", model.prompts[1])
        self.assertIn("pre-scan", model.prompts[1])
        self.assertIn("may not use", model.prompts[1])
        compiled = "\n".join(lean.sources)
        self.assertNotIn("n + 0 = n := by sorry", compiled)          # scanned out, never compiled
        self.assertNotIn("L_a n", compiled)
        self.assertEqual(out["usage"]["tokens"], 30)

    def test_rounds_are_capped_and_the_last_reply_is_returned(self):
        from lps.repair import repair_loop
        model = Scripted([{"proofs": ["by BAD"]}])
        out = repair_loop(model, {"role": "prover", "system": "", "prompt": "", "brief": {"target": self.TARGET}},
                          self.checker(), rounds=3, log=QUIET)
        self.assertEqual((len(model.prompts), out["lean"]["status"]), (3, "not_accepted"))
        self.assertEqual(json.loads(out["text"])["proofs"], ["by BAD"])

    def test_formalizer_keeps_the_candidates_that_elaborate(self):
        from lps.repair import repair_loop
        model = Scripted([{"candidates": [{"binders": "(x : ℝ)", "conclusion": "BAD x"}]},
                          {"candidates": [{"binders": "(x : ℝ)", "conclusion": "x = x"},
                                          {"binders": "(x : ℝ)", "conclusion": "BAD2"}]}])
        out = repair_loop(model, {"role": "formalizer", "system": "", "prompt": "", "brief": {"theorem_name": "t"}},
                          self.checker(), rounds=4, log=QUIET)
        self.assertEqual(out["lean"]["status"], "elaborates")
        self.assertEqual(json.loads(out["text"])["candidates"], [{"binders": "(x : ℝ)", "conclusion": "x = x"}])

    def test_crashing_lean_stops_the_loop(self):
        from lps.repair import repair_loop
        model = Scripted([{"proofs": ["by simp"]}])
        out = repair_loop(model, {"role": "prover", "system": "", "prompt": "", "brief": {"target": self.TARGET}},
                          self.checker(FakeLean(crash=True)), rounds=4, log=QUIET)
        self.assertEqual((out["lean"]["status"], len(model.prompts)), ("lean_failed", 1))
        self.assertEqual(json.loads(out["text"])["proofs"], ["by simp"])     # the reply still goes to the parent

    def test_limit_in_a_later_round_keeps_the_earlier_reply(self):
        from lps.repair import repair_loop
        model = Scripted([{"proofs": ["by BAD"]}], fail_after=1)
        out = repair_loop(model, {"role": "prover", "system": "", "prompt": "", "brief": {"target": self.TARGET}},
                          self.checker(), rounds=4, log=QUIET)
        self.assertIn("usage_limit", out["lean"]["stopped"])
        with self.assertRaises(LLMError):
            repair_loop(Scripted([{}], fail_after=0), {"role": "prover", "system": "", "prompt": "", "brief": {}},
                        self.checker(), rounds=4, log=QUIET)

    def test_role_call_without_a_mounted_install_behaves_as_before(self):
        import role_call
        rec = role_call.run_call({"role": "prover", "llm": "mock", "system": "", "prompt": "", "brief": {"node": "x"},
                                  "lean": {"lean_bin": "/nonexistent/bin/lean", "lean_path": ["/nonexistent"],
                                           "imports": ["Mathlib"]}}, log=QUIET)
        self.assertIsNone(rec["error"])
        self.assertFalse(rec["lean"]["used"])
        self.assertIn("not mounted", rec["lean"]["reason"])


class FakeD:
    """Just enough of the Dispatcher for Pipeline._formalize."""

    def __init__(self, rounds: list[list[dict]]):
        self.rounds, self.prompts, self.events, self.spawned, self.max_total, self.inflight = rounds, [], [], 0, 99, {}

    def gather(self, calls):
        from lps.swarm import Finished
        out = []
        for role, req, tag in calls:
            self.prompts.append(req["prompt"])
            cands = self.rounds[min(req["brief"]["round"], len(self.rounds) - 1)]
            out.append(Finished(tag, role, True, {"text": json.dumps({"candidates": cands})}, None, {}))
        return out

    def call(self, role, req, tag="", timeout=None):
        from lps.swarm import Finished
        return Finished(tag, role, True, {"text": '{"choice": 0}'}, None, {})

    def exhausted(self):
        return False

    def cancel_all(self):
        pass


class ParentFormalizerRepair(unittest.TestCase):
    def pipe(self, d, rounds, repairs):
        from lps.pipeline import Pipeline
        cfg = {"problem": "x equals itself", "formalizer_candidates": 1, "formalizer_repairs": repairs,
               "theorem_name": "t", "literature": False}
        return Pipeline(cfg, Path(d), FakeLean(), FakeD(rounds), log=QUIET)

    def test_errors_go_back_to_the_formalizers(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.pipe(d, [[{"binders": "(x : ℝ)", "conclusion": "BAD x"}], [{"binders": "(x : ℝ)", "conclusion": "x = x"}]], 2)
            stmt = p._formalize()
            p.records.close()
            self.assertEqual(stmt.conclusion, "x = x")
            self.assertEqual(p.result["formalization"]["rounds"], 2)
            self.assertIn("did not elaborate", p.d.prompts[1])
            self.assertIn("fake error", p.d.prompts[1])

    def test_without_repairs_it_still_fails(self):
        from lps.pipeline import FatalError
        with tempfile.TemporaryDirectory() as d:
            p = self.pipe(d, [[{"binders": "(x : ℝ)", "conclusion": "BAD x"}]], 0)
            with self.assertRaises(FatalError):
                p._formalize()
            p.records.close()
            self.assertEqual(len(p.d.prompts), 1)


class ReplanAfterConditionalMainProof(unittest.TestCase):
    """Run 67439828: the main theorem had a proof resting on lemmas that were later parked; the replan's new main
    proof was dropped (main still 'proved'), needed() was empty and the loop exited with hours left."""

    def setup(self, d, plan_effect):
        from lps.pipeline import Node, Pipeline
        from lps.statement import from_parts

        class D(FakeD):              # every prover call fails at once
            def free_slots(self):
                return 1

            def submit(self, role, req, tag=""):
                self.queue.append(f"c{len(self.queue)}-{tag}")
                self.spawned += 1
                return self.queue[-1]

            def take_orphans(self):
                return []

            def poll(self, timeout=0):
                from lps.swarm import Finished
                out = [Finished(c, "prover", False, None, "no proof", {}) for c in self.queue]
                self.queue = []
                return out

        cfg = {"problem": "p", "theorem_name": "t", "literature": False, "automation": False,
               "time_budget_seconds": 1000}
        p = Pipeline(cfg, Path(d), FakeLean(), D([[]]), log=QUIET)
        p.d.queue = []
        p.main = Node("t", from_parts("t", "(x : ℝ)", "x = x"), "main", status="proved", proof="by exact L_a x",
                      uses=["L_a"])
        p.nodes = {"t": p.main, "L_a": Node("L_a", from_parts("L_a", "(x : ℝ)", "x = x"), attempts=6)}
        p.order = ["L_a"]
        calls = []

        def plan(digest=""):
            calls.append((p.main.status, digest))
            plan_effect(p)
        p.plan = plan
        return p, calls

    def test_main_is_reopened_before_the_replan(self):
        def effect(p):
            p.result["final_ok"] = True
        with tempfile.TemporaryDirectory() as d:
            p, calls = self.setup(d, effect)
            p.prove_loop()
            p.records.close()
        self.assertEqual(len(calls), 1)
        status, digest = calls[0]
        self.assertEqual(status, "open")
        self.assertIn("L_a", digest)
        self.assertIsNone(p.main.proof)

    def test_no_route_stops_the_loop_without_dispatching(self):
        with tempfile.TemporaryDirectory() as d:
            p, calls = self.setup(d, lambda p: None)
            p.main.status, p.main.proof, p.main.uses = "open", None, []
            p.nodes["L_a"].attempts = 0
            p.d.no_route = lambda role: True
            p.prove_loop()
            p.records.close()
        self.assertEqual(p.d.queue, [])
        self.assertEqual(p.d.spawned, 0)
        self.assertEqual(calls, [])
        self.assertIn("every prover account is used up", p.result["notes"])

    def test_account_failures_do_not_use_up_attempts(self):
        from lps.swarm import Finished
        with tempfile.TemporaryDirectory() as d:
            p, _ = self.setup(d, lambda p: None)
            n = p.nodes["L_a"]
            n.attempts, n.inflight = 3, 2
            p._child_node = {"x1": "L_a", "x2": "L_a"}
            p.on_result(Finished("x1", "prover", False, None, "rate_limit: account failed at once (codex CLI exited "
                                 "with code 1)", {"status": "not_started"}))
            p.on_result(Finished("x2", "prover", False, None, "no proof", {"status": "succeeded"}))
            p.records.close()
        self.assertEqual(n.attempts, 2)        # the instant account failure is refunded; the real failure is not
        self.assertEqual(n.inflight, 0)

    def test_parked_nodes_get_fresh_caps_after_the_last_replan(self):
        logs = []
        with tempfile.TemporaryDirectory() as d:
            p, calls = self.setup(d, lambda p: None)
            p.log = logs.append
            p.cfg.update(max_replans=1, max_unparks=1, max_attempts_per_node=6)
            p.prove_loop()
            p.records.close()
        self.assertEqual(len(calls), 1)
        self.assertTrue(any("main reopened" in m for m in logs))
        self.assertTrue(any("unparked 2 nodes" in m for m in logs))
        # reopened main: 6 provers; after the unpark: 6 more for main and 6 for L_a; then the loop ends
        self.assertEqual(p.d.spawned, 18)
        self.assertEqual(p.nodes["L_a"].status, "parked")


class ResearchTargetsAreIsolated(unittest.TestCase):
    def test_one_failing_target_does_not_stop_the_next(self):
        from lps import research

        class Pipe:
            def __init__(self, cfg, folder, *a, **k):
                self.cfg, self.lit = cfg, {}

            def run(self):
                if self.cfg["theorem_name"].endswith("C1"):
                    raise AttributeError("'list' object has no attribute 'get'")
                return {"status": "proved", "claim_type": "kernel_verified"}

        class D(FakeD):
            pass

        targets = [{"id": f"C{i}", "title": "t", "statement": "s", "kind": "universal",
                    "search": {"verdict": "none", "kind": "universal"}} for i in (1, 2)]
        cfg = {"time_budget_seconds": 1000, "literature_hits": 5}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(research, "Pipeline", Pipe):
            r = research.Research(cfg, Path(d), FakeLean(), D([[]]), log=QUIET)
            r.items = targets
            r.formal(targets)
        self.assertEqual([t["formal"]["status"] for t in targets], ["error", "proved"])
        self.assertTrue(any("C1" in n for n in r.notes))


# ------------------------------------------------------------------------------- Lean + Mathlib cache
class MathlibCache(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "lean-mathlib"

    def tearDown(self):
        self.tmp.cleanup()

    def test_concurrent_jobs_install_once(self):
        calls, results, errors = [], [], []

        def job():
            try:
                results.append(lean_env.ensure_install(self.root, QUIET, builder=fake_builder(calls), wait_seconds=60))
            except Exception as exc:          # noqa: BLE001
                errors.append(exc)

        threads = [threading.Thread(target=job) for _ in range(3)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        self.assertEqual(len(calls), 1)
        self.assertEqual(len(set(results)), 1)
        base = results[0]
        self.assertEqual(base.name, lean_env.pin_name())
        meta = lean_env.read_marker(base)
        self.assertEqual((meta["mathlib_rev"], meta["mathlib_tag"]), (lean_env.MATHLIB_REV, "v4.36.0-rc2"))
        self.assertEqual([p.name for p in self.root.iterdir() if ".tmp-" in p.name], [])

    def test_failed_install_leaves_nothing_and_releases_the_lock(self):
        def broken(tmp, log=print, **kw):
            (tmp / "partial").write_text("x")
            raise lean_env.LeanUnavailable("download failed")
        with self.assertRaises(lean_env.LeanUnavailable):
            lean_env.ensure_install(self.root, QUIET, builder=broken)
        self.assertEqual([p.name for p in self.root.iterdir() if not p.name.endswith(".lock")], [])
        calls = []
        lean_env.ensure_install(self.root, QUIET, builder=fake_builder(calls, 0), wait_seconds=5)
        self.assertEqual(len(calls), 1)

    def test_damaged_install_is_replaced(self):
        calls = []
        base = lean_env.ensure_install(self.root, QUIET, builder=fake_builder(calls, 0))
        (base / lean_env.MARKER).write_text("{}")                     # e.g. a half-deleted install
        lean_env.ensure_install(self.root, QUIET, builder=fake_builder(calls, 0))
        self.assertEqual(len(calls), 2)
        self.assertIsNotNone(lean_env.read_marker(base))

    def test_lock_waits_and_times_out(self):
        lock = self.root.parent / "x.lock"
        out = []
        with lean_env.FileLock(lock, log=QUIET):
            t = threading.Thread(target=lambda: out.append(self._try_lock(lock)))
            t.start()
            t.join()
        self.assertEqual(out, ["timeout"])
        self.assertEqual(self._try_lock(lock), "ok")

    @staticmethod
    def _try_lock(path):
        try:
            with lean_env.FileLock(path, timeout=0.5, poll=0.1, log=QUIET):
                return "ok"
        except lean_env.LeanUnavailable:
            return "timeout"

    def test_auto_prefers_the_installed_cache_and_picks_imports_by_memory(self):
        lean_env.ensure_install(self.root, QUIET, builder=fake_builder([], 0, ("Mathlib", "Mathlib.Data.Real.Basic")))
        scratch = Path(self.tmp.name) / "scratch"
        clear = {k: "" for k in ("AGENT_DATASETS_DIR", "LPS_BUNDLE_DIR", "LPS_LEAN_BIN")}
        with mock.patch.dict(os.environ, {**clear, "LPS_CACHE_DIR": str(self.root.parent), "LPS_MEMORY_MB": "16384"}):
            env = lean_env.provision("auto", workdir=scratch / "w", scratch=scratch, allow_download=False, log=QUIET)
            self.assertEqual((env.mode, env.shared, env.prelude), ("download", True, ["Mathlib"]))
            spec = env.child_spec()
            self.assertEqual(spec["imports"], ["Mathlib"])
            self.assertTrue(Path(spec["lean_bin"]).is_file())
            self.assertEqual(env.describe()["mathlib"]["mathlib_rev"], lean_env.MATHLIB_REV)
            os.environ["LPS_MEMORY_MB"] = "4096"
            env = lean_env.provision("auto", workdir=scratch / "w", scratch=scratch, allow_download=False, log=QUIET)
            self.assertEqual(env.prelude, ["Mathlib.Data.Real.Basic"])     # broad prelude, filtered to what exists
            env = lean_env.provision("auto", prelude=["Mathlib.Data.Real.Basic"], workdir=scratch / "w",
                                     scratch=scratch, allow_download=False, log=QUIET)
            self.assertEqual(env.prelude, ["Mathlib.Data.Real.Basic"])     # the user's prelude input still wins

    def test_scratch_install_is_not_shared(self):
        scratch = Path(self.tmp.name) / "scratch"
        lean_env.ensure_install(scratch / lean_env.CACHE_NAME, QUIET, builder=fake_builder([], 0))
        with mock.patch.dict(os.environ, {"LPS_CACHE_DIR": "", "AGENT_CACHE_DIR": "", "LPS_MEMORY_MB": "16384"}):
            env = lean_env.provision("auto", workdir=scratch / "w", scratch=scratch, allow_download=False, log=QUIET)
        self.assertFalse(env.shared)
        self.assertIsNone(env.child_spec())

    def test_memory_override(self):
        with mock.patch.dict(os.environ, {"LPS_MEMORY_MB": "2048"}):
            self.assertEqual(lean_env.memory_limit_mb(), 2048)


if __name__ == "__main__":
    unittest.main()


class TryThisOnlyForSearches(unittest.TestCase):
    """Run 1826cb3a: linters also print "Try this"; their hint replaced compiled main proofs (R63, R89, R90)."""

    def test_linter_hint_keeps_the_proof_and_search_takes_its_suggestion(self):
        from lps.pipeline import Cand, Node, Pipeline
        from lps.statement import from_parts

        class HintLean(FakeLean):
            def compile(self, source, timeout=600):
                res = super().compile(source, timeout)
                for i, line in enumerate(source.splitlines(), 1):
                    if "haveI" in line:
                        res.messages.append(Message("warning", i, 2, i, 7, "Try this: have\nNote: This linter can be "
                                                    "disabled with `set_option linter.style.haveILetI false`"))
                    if "exact?" in line:
                        res.messages.append(Message("info", i, 2, i, 8, "Try this: exact trivial"))
                return res

        cfg = {"problem": "p", "theorem_name": "t", "literature": False, "automation": False}
        with tempfile.TemporaryDirectory() as d:
            p = Pipeline(cfg, Path(d), HintLean(), FakeD([[]]), log=QUIET)
            lint = Cand(Node("t", from_parts("t", "", "True")), "prove", "by\n  haveI h : True := trivial\n  exact h", "x")
            search = Cand(Node("u", from_parts("u", "", "True")), "prove", "by exact?", "y")
            p.check([lint, search], with_lemmas=False)
            p.records.close()
        self.assertEqual(lint.verdict, "accepted")
        self.assertEqual(lint.proof, "by\n  haveI h : True := trivial\n  exact h")
        self.assertEqual(search.verdict, "accepted")
        self.assertEqual(search.proof, "by\n  exact trivial")
