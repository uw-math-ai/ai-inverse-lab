"""Generated statement safety, freeze identity, real proof reuse, and global caps."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from workflow.conjecture_statements import (ConjectureBatch, FollowupBatch, ConjectureProof, StatementReview,
    FrozenConjecture, StatementEncoding, expression, screen, verify_frozen, render_research_plan)
from workflow.discovery import DiscoverySession, create_session
from workflow.schemas import Formalization


def atom(left, relation, right):
    return {"left": left, "relation": relation, "right": right}


def draft(composition=False):
    return {"title": "Test composition" if composition else "Test affine cancellation",
            "claim": "Cancel the nonzero affine coefficients.", "motivation": "A useful cancellation lemma.",
            "proof_idea": "Use field cancellation.", "possible_failure": "Zero coefficients.",
            "assumptions": ([atom("a", "ne", "0"), atom("c", "ne", "0"),
                atom("a*(c*x+d)+b", "eq", "a*(c*y+d)+b")] if composition else
                [atom("a", "ne", "0"), atom("a*x+b", "eq", "a*y+b")]),
            "conclusions": [atom("x", "eq", "y")]}


def frozen(composition=False, dependency=None):
    return FrozenConjecture.create(draft(composition), {"kind": "assistant", "note": "Synthetic test review."}, dependency)


def proposal(f, proof):
    return {"certificate": {"kind": "lean4", "target_id": f.packet()["id"], "proof": proof}}


class FakeDiscovery:
    def __init__(self, bad=False):
        self.bad = bad
        self.calls = []

    def invoke(self, role, schema, messages):
        self.calls.append((role, messages))
        if schema in (ConjectureBatch, FollowupBatch):
            value = {"candidates": [draft()]}
        elif schema is StatementReview:
            value = {"alignment": "aligned", "worth_pursuing": True, "explanation": "Test agreement.",
                     "objection": "", "proposed_test": "Check a=0 separately.", "novelty": "appears_standard"}
        else:
            steps = ([{"tactic": "exact", "arguments": "unsupported", "indent": 0}] if self.bad else
                [{"tactic": "intro", "arguments": "K inst a b x y h1 h2", "indent": 0},
                 {"tactic": "grind", "arguments": "", "indent": 0}])
            value = {"steps": steps, "explanation": "Test translation."} if issubclass(schema, Formalization) else {
                "argument": "Cancel the nonzero coefficient.", "steps": steps, "unresolved": [], "claimed_lemma_use": ""}
            value["repair_intent"] = {"diagnostic": "Initial attempt or supplied error", "cause": "Test hypothesis",
                                      "change": "Use the fixture plan", "expected_check": "Lean closes the goal"}
        return {"parsed": value, "parsing_error": None, "usage": {"input_tokens": 3, "output_tokens": 2, "total_tokens": 5},
                "raw": {"additional_kwargs": {}, "response_metadata": {"finish_reason": "stop"}, "content": "fixture"}}


class DiscoveryTests(unittest.TestCase):
    def test_expression_language_cannot_execute_code(self):
        for value in ("__import__('os')", "a.real", "a[0]", "1/0", "2**10000", "True", "1.5", "lambda x:x", "a; import os"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                expression(value)

    def test_exact_counterexample_and_no_false_proof_from_samples(self):
        valid = screen(draft())
        self.assertEqual(valid["status"], "no_counterexample_found")
        invalid = draft()
        invalid["assumptions"] = invalid["assumptions"][1:]
        result = screen(invalid)
        self.assertEqual(result["status"], "counterexample")
        self.assertFalse(result["lean_verified"])
        self.assertEqual(result["witness"]["a"], "0")

    def test_freeze_binds_statement_and_rejects_tampering(self):
        f = frozen()
        data = json.loads(f.serialized)
        data["draft"]["assumptions"][0]["relation"] = "eq"
        changed = FrozenConjecture(json.dumps(data), f.fingerprint)
        with self.assertRaises(ValueError):
            changed.packet()
        with self.assertRaises(ValueError):
            FrozenConjecture.create(draft(), {"kind": "model", "note": "I approve myself"})

    def test_generated_statement_checks_with_real_lean_and_wrong_id_fails(self):
        f = frozen()
        p = proposal(f, "intro K inst a b x y h1 h2\ngrind")
        self.assertEqual(verify_frozen(p, f)["status"], "verified")
        p["certificate"]["target_id"] = "a-different-goal"
        self.assertEqual(verify_frozen(p, f)["status"], "rejected")

    def test_reuse_is_rechecked_and_appears_in_compiled_term(self):
        parent = frozen()
        parent_proof = "intro K inst a b x y h1 h2\ngrind"
        child = frozen(True, parent.fingerprint)
        proof = ("intro K inst a b c d x y h1 h2 h3\n"
                 "have h4 : c*x+d = c*y+d := MathAILab.lemma0 K a b (c*x+d) (c*y+d) h1 h3\n"
                 "exact MathAILab.lemma0 K c d x y h2 h4")
        result = verify_frozen(proposal(child, proof), child, (parent, parent_proof))
        self.assertEqual(result["status"], "verified", result)
        self.assertTrue(result["reused_lemma_in_printed_term"], result["compiler"]["output"])
        self.assertEqual(verify_frozen(proposal(child, proof), child, (parent, "rfl"))["status"], "rejected")

    def test_structured_application_infers_instance_and_checks_obligations(self):
        parent = frozen()
        child = frozen(True, parent.fingerprint)
        steps = [{"tactic": "intro", "arguments": "K inst a b c d x y h1 h2 h3", "indent": 0},
                 {"tactic": "exact", "arguments": "hfinal", "indent": 0}]
        applications = [
            {"result_name": "hinner", "after_step": 1, "scalar_arguments": ["a", "b", "c*x+d", "c*y+d"], "hypothesis_proofs": ["h1", "h3"]},
            {"result_name": "hfinal", "after_step": 1, "scalar_arguments": ["c", "d", "x", "y"], "hypothesis_proofs": ["h2", "hinner"]},
        ]
        body = render_research_plan(steps, applications, parent.packet())
        checked = verify_frozen(proposal(child, body), child, (parent, "intro K inst a b x y h1 h2\ngrind"))
        self.assertEqual(checked["status"], "verified", checked)
        self.assertTrue(checked["reused_lemma_in_printed_term"])
        applications[0]["scalar_arguments"][0] = "__import__('os')"
        with self.assertRaises(ValueError):
            render_research_plan(steps, applications, parent.packet())

    def test_end_to_end_freeze_gate_and_global_loop_budget_survive_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = create_session(Path(tmp), "fixture", "fixture", 2, 12, "Explore affine maps")
            backend = FakeDiscovery(bad=True)
            with DiscoverySession(path, backend) as session:
                session.propose()
                with self.assertRaises(ValueError):
                    session.prove("c001")
                session.freeze("c001", "assistant", "Reviewed the test's exact hypotheses and conclusion.")
                with self.assertRaises(ValueError):
                    session.freeze("c001", "assistant", "Cannot overwrite a frozen statement.")
                session.prove("c001", attempts=2)
                self.assertEqual(session.state["loops_started"], 2)
                self.assertEqual(session.state["model_calls"], 6)
                self.assertEqual(session.state["stop_reason"], "global_budget_exhausted")
            with DiscoverySession(path, backend) as session:
                session.prove("c001", attempts=30)
                self.assertEqual(session.state["loops_started"], 2)
                self.assertEqual(session.state["model_calls"], 6)
                self.assertEqual(session.state["stop_reason"], "global_budget_exhausted")
            self.assertIn("Representative iterations", (path / "report.md").read_text())

    def test_hard_cap_and_successful_live_shaped_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                create_session(Path(tmp), "fixture", "fixture", 31, 90, "test")
            path = create_session(Path(tmp), "fixture", "fixture", 30, 90, "Explore affine maps")
            with DiscoverySession(path, FakeDiscovery()) as session:
                session.propose()
                session.freeze("c001", "assistant", "Reviewed the exact statement.")
                session.prove("c001")
                self.assertEqual(session.state["loops_started"], 1)
                self.assertTrue(session.state["candidates"][0]["verified"])
                self.assertEqual(session.state["records"][0]["score"]["score"], 3)
                self.assertEqual(session.state["stop_reason"], "frozen_conjecture_verified")

    def test_statement_encoding_creates_new_version_without_changing_ca_prose(self):
        class Encoder(FakeDiscovery):
            def invoke(self, role, schema, messages):
                if schema is StatementEncoding:
                    d = draft()
                    return {"parsed": {"supported": True, "assumptions": d["assumptions"], "conclusions": d["conclusions"],
                                       "symbol_mapping": [], "explanation": "Test faithful translation."},
                            "parsing_error": None, "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2}, "raw": {}}
                return super().invoke(role, schema, messages)
        with tempfile.TemporaryDirectory() as tmp:
            path = create_session(Path(tmp), "fixture", "fixture", 30, 90, "test")
            with DiscoverySession(path, Encoder()) as session:
                session.propose()
                original = deepcopy(session.candidate("c001")["draft"])
                session.feedback("c001", "assistant", "Review the translation.")
                session.encode("c001")
                self.assertEqual(session.candidate("c001")["draft"], original)
                new = session.candidate("c002")
                self.assertEqual(new["encoding_of"], "c001")
                self.assertEqual(new["draft"]["claim"], original["claim"])
                self.assertEqual(new["status"], "awaiting_statement_review")
            with DiscoverySession(path):
                pass
            events = [json.loads(line) for line in (path / "events.jsonl").read_text().splitlines()]
            self.assertEqual([e["sequence"] for e in events], list(range(1, len(events) + 1)))


if __name__ == "__main__":
    unittest.main()
