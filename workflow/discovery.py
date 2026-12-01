"""Conjecture -> statement review -> immutable freeze -> prove -> checked reuse.

The 30-loop cap applies to proof attempts across the whole session, including
retries and transfer tasks. Proposal/review calls share a separate global cap.
"""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import time
from uuid import uuid4

from .agent_evaluation import RUBRIC, evaluate_actions, summarize_agents
from .backends import OpenAIBackend
from .conjecture_statements import (ConjectureBatch, FollowupBatch, ConjectureDraft, ConjectureProof,
    FrozenConjecture, StatementReview, StatementEncoding, ConjectureFormalization,
    normalized, screen, statement, verify_frozen, render_research_plan, proof_schema, application_obligations, probe_obligations)
from .repair_feedback import brief as repair_brief, assess as assess_repair, REPAIR_INSTRUCTION, plan_key, author_output
from .application_scope import place_applications
from .incremental_proof import advance as advance_obligations, memory_brief
from .evaluation import score_iteration
from .formalization import interface_guide, render_plan
from .records import digest, utc_now, write_json
from .runtime import _environment
from .schemas import Formalization
from .verification import is_verified_receipt, lean_status

ROOT = Path(__file__).resolve().parent
BRIEF = "Explore when composing two affine maps over an arbitrary field preserves injectivity. Propose useful sufficient conditions, investigate necessity, and identify a supporting result that can be reused. Generate the claims yourself; no target theorem or proof is supplied."
DSL = {"domain": "Every field K satisfying Lean.Grind.Field; all listed variables universally quantified",
       "variables": ["a", "b", "c", "d", "x", "y", "u", "v"],
       "expressions": "Polynomial expressions using these variables, integer literals 0..9, +, -, *, parentheses. No division, powers, functions, code, or inequalities.",
       "relations": "Each assumption or conclusion has left, relation (eq or ne), right. All assumptions imply the conjunction of conclusions.",
       "instruction": "Express injectivity through equality of outputs implying equality of inputs. Translate composition by expanding affine expressions. Do not assume the desired conclusion. No fixed theorem templates are supplied."}


class BudgetExhausted(RuntimeError):
    pass


class DiscoverySession:
    def __init__(self, directory: Path, backend=None):
        self.directory = Path(directory).resolve()
        self.backend = backend
        self.backends = {}
        self.failed_plan_cache = {}
        self.lock = None

    def __enter__(self):
        self.lock = (self.directory / ".session.lock").open("a+b")
        if os.name == "nt":
            import msvcrt
            self.lock.seek(0)
            if not self.lock.read(1):
                self.lock.write(b" ")
                self.lock.flush()
            self.lock.seek(0)
            msvcrt.locking(self.lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(self.lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.state = json.loads((self.directory / "discovery-state.json").read_text(encoding="utf-8"))
        if not 1 <= self.state["max_loops"] <= 30 or not 1 <= self.state["max_calls"] <= 120:
            raise ValueError("Invalid persisted experiment budget.")
        self.event("engine_context", environment=_environment())
        self.save()
        return self

    def __exit__(self, *exc):
        if self.lock:
            self.lock.close()

    def event(self, kind, **data):
        self.state["sequence"] += 1
        item = {"sequence": self.state["sequence"], "timestamp": utc_now(), "kind": kind, **data}
        with (self.directory / "events.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(item, ensure_ascii=False) + "\n")

    def save(self):
        write_json(self.directory / "discovery-state.json", self.state)
        records = self.state["records"]
        rows = [row for record in records for row in record.get("agent_evaluations", [])]
        summary = {"schema_version": 3, "run_id": self.state["id"], "mode": "discovery", "backend": "openai",
                   "model": self.state["model"], "benchmark_id": "generated-affine-research", "pipeline": "conjecture",
                   "status": self.state["status"], "stop_reason": self.state["stop_reason"], "error": None,
                   "records": records, "model_calls": self.state["model_calls"], "max_model_calls": self.state["max_calls"],
                   "max_iterations": self.state["max_loops"], "rounds": self.state["max_loops"],
                   "has_verified_proof": any(c.get("verified") for c in self.state["candidates"]),
                   "final_score": records[-1]["score"]["score"] if records else 0,
                   "max_score": max((r["score"]["score"] for r in records), default=0),
                   "usage": self.state["usage"], "agent_evaluations": rows, "agent_metrics": summarize_agents(rows),
                   "discovery": {"loops_started": self.state["loops_started"], "max_loops": self.state["max_loops"],
                                 "candidates": self.state["candidates"], "reuse_verified": any(c.get("reuse_verified") for c in self.state["candidates"])}}
        write_json(self.directory / "summary.json", summary)
        from .discovery_report import render_discovery_report
        (self.directory / "report.md").write_text(render_discovery_report(self.state), encoding="utf-8")

    def call(self, role, schema, instruction, payload):
        if self.state["model_calls"] >= self.state["max_calls"]:
            raise BudgetExhausted("Global model-call budget exhausted.")
        self.state["model_calls"] += 1
        call_id = self.state["model_calls"]
        messages = [{"role": "system", "content": instruction}, {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}]
        self.event("model_request", call_id=call_id, stage=role, messages=messages, schema=schema.model_json_schema())
        self.save()  # Reserve the call before contacting the provider; no automatic retries.
        model = self.state["formalizer_model"] if role.startswith("FA") else self.state["model"]
        call = {"call_id": call_id, "stage": role, "model": model, "input": messages,
                "input_sha256": digest(messages), "status": "provider_error", "usage": {}, "output": None}
        self.state["calls"].append(call)
        started = time.perf_counter()
        try:
            backend = self.backend
            if backend is None:
                if model not in self.backends:
                    self.backends[model] = OpenAIBackend(model, self.state["max_output_tokens"], 2026, self.state.get("reasoning_effort", ""))
                backend = self.backends[model]
            response = backend.invoke(role, schema, messages)
            self.event("model_response", call_id=call_id, stage=role, response=response)
            usage = response.get("usage") or {}
            for key in ("input_tokens", "output_tokens", "total_tokens"):
                if type(usage.get(key)) is int:
                    call["usage"][key] = usage[key]
                    self.state["usage"][key] += usage[key]
            call["status"] = "invalid_output"
            if response.get("parsing_error") or response.get("raw", {}).get("response_metadata", {}).get("finish_reason") in ("length", "max_tokens"):
                raise ValueError("Invalid or truncated structured output.")
            value = schema.model_validate(response["parsed"]).model_dump()
            call.update(status="completed", output=value)
            return value, call
        except Exception as exc:
            self.event("model_error", call_id=call_id, stage=role, error_type=type(exc).__name__, http_status=getattr(exc, "status_code", None))
            raise
        finally:
            call["elapsed_seconds"] = time.perf_counter() - started
            if not call["usage"]:
                self.state["usage"]["metadata_missing_calls"] += 1
            self.save()

    def candidate(self, identifier):
        return next(c for c in self.state["candidates"] if c["id"] == identifier)

    def frozen(self, candidate):
        value = json.loads((self.directory / "statements" / (candidate["id"] + ".json")).read_text(encoding="utf-8"))
        frozen = FrozenConjecture(value["serialized"], value["fingerprint"])
        frozen.value()
        if candidate.get("fingerprint") != frozen.fingerprint:
            raise ValueError("Candidate fingerprint changed after freezing.")
        return frozen

    def support(self, candidate):
        parent_id = candidate.get("dependency_id")
        if not parent_id:
            return None
        parent = self.candidate(parent_id)
        if not parent.get("verified"):
            raise ValueError("The supporting conjecture has not been verified.")
        return self.frozen(parent), parent["verified_proof"]

    def propose(self, dependency_id=None, focused=False):
        if self.state["loops_started"] >= self.state["max_loops"] or (self.state["batches"] >= 3 and not focused):
            raise BudgetExhausted("Proof-loop or three-batch proposal limit reached.")
        if focused and (not dependency_id or self.state.get("focused_followup_used")):
            raise BudgetExhausted("One focused follow-up is allowed, and it requires a verified parent.")
        parent = self.candidate(dependency_id) if dependency_id else None
        payload = {"research_brief": self.state["brief"], "statement_language": DSL,
                   "existing_candidates": [{"id": c["id"], "draft": c["draft"], "screen": c.get("screen"),
                                             "statement_review": c.get("statement_review"), "operator_feedback": c.get("operator_feedback"),
                                             "validation_error": c.get("validation_error")} for c in self.state["candidates"]]}
        if parent:
            supporting = self.support({"dependency_id": dependency_id})
            f, body = supporting
            checked = verify_frozen({"certificate": {"kind": "lean4", "target_id": f.packet()["id"], "proof": body}}, f)
            if checked["status"] != "verified":
                raise ValueError("Stored supporting proof failed a fresh check.")
            payload["verified_supporting_lemma"] = f.packet()
        if focused:
            self.state["focused_followup_used"] = True
            payload["existing_candidates"] = [{"id": c["id"], "statement": c.get("readback")} for c in self.state["candidates"]]
            payload["followup_direction"] = "Propose one genuinely different theorem extending the compositional structure of the verified lemma. A longer composition is a possible direction. It must be expressible with the eight permitted variables and useful to prove by explicitly applying the supplied lemma. Do not repeat any earlier statement or merely rename it."
        self.state["batches"] += 1
        batch, call = self.call("CA-followup" if focused else "CA-conjecture", FollowupBatch if focused else ConjectureBatch,
            "Generate up to three precise, useful conjectures responding to the research brief. You choose the hypotheses and conclusions in the given polynomial relation language; do not select a prewritten theorem. Explain relevance, proof idea, and possible failure. All variables are universally quantified over arbitrary fields, so do not assume order or characteristic zero. Aim for nontrivial sufficient conditions and a necessity investigation. If operator feedback exists, repair those exact statement/encoding defects in NEW candidates without overwriting the old drafts. If a supporting lemma is provided, prioritize a distinct follow-up theorem whose proof can explicitly apply that lemma. Avoid exact duplicates and tautological restatements. Do not claim novelty.", payload)
        for draft in batch["candidates"]:
            identifier = "c" + str(len(self.state["candidates"]) + 1).zfill(3)
            candidate = {"id": identifier, "draft": draft, "dependency_id": dependency_id,
                         "proposing_call": call["call_id"], "status": "draft", "verified": False}
            self.state["candidates"].append(candidate)
            try:
                candidate["draft"] = normalized(draft)
                candidate["screen"] = screen(draft)
                goal, names = statement(draft)
                candidate["readback"] = goal
                review, review_call = self.call("SA-statement", StatementReview,
                    "Review whether the natural-language claim matches the exact universally quantified field statement. Judge relevance to the brief, nontriviality, assumptions, and possible counterexamples. The finite rational screen cannot prove validity in all fields. Give a specific objection or say none. Uniform constructions can work in every field; 0!=1 is a field axiom. Your review is advisory, not a proof or a human approval.",
                    {"brief": self.state["brief"], "draft": draft, "canonical_readback": goal, "screen": candidate["screen"]})
                candidate.update(statement_review=review, reviewing_call=review_call["call_id"],
                                 status="screen_refuted" if candidate["screen"]["status"] == "counterexample" else "awaiting_statement_review")
            except (ValueError, TypeError) as exc:
                candidate.update(status="invalid_draft", validation_error=str(exc))
            self.save()
        self.state.update(status="awaiting_review", stop_reason="statement_review_required")
        self.save()

    def feedback(self, identifier, reviewer_kind, note):
        candidate = self.candidate(identifier)
        if candidate.get("fingerprint"):
            raise ValueError("A frozen statement cannot be revised; propose a new candidate.")
        if reviewer_kind not in ("assistant", "human") or not note.strip():
            raise ValueError("Feedback requires reviewer provenance and a note.")
        candidate["operator_feedback"] = {"kind": reviewer_kind, "note": note, "timestamp": utc_now()}
        if candidate["status"] == "awaiting_statement_review":
            candidate["status"] = "revision_requested"
        self.event("statement_feedback", candidate_id=identifier, feedback=candidate["operator_feedback"])
        self.save()

    def encode(self, identifier):
        original = self.candidate(identifier)
        if original.get("fingerprint"):
            raise ValueError("Cannot change the encoding of a frozen statement.")
        if self.state["loops_started"] >= self.state["max_loops"]:
            raise BudgetExhausted("Global proof-loop budget exhausted.")
        encoding, call = self.call("FA-statement", StatementEncoding,
            "Translate ONLY the existing CA natural-language claim into the supplied relation language. Do not invent or weaken a theorem. Every variable is universally quantified. All assumptions are joined by AND on the LEFT of one implication; all conclusions are joined by AND on the RIGHT. Every 'if', 'assuming', or 'when' condition belongs in assumptions, including equality of outputs in an injectivity claim. Put only what must be established in conclusions. Rename variables consistently into the permitted a,b,c,d,x,y,u,v when needed and explain the mapping. Expressions cannot contain functions, equality signs, or symbols outside that list. If the logical statement cannot be represented faithfully, set supported=false and explain instead of substituting a different claim.",
            {"claim": original["draft"]["claim"], "proof_idea": original["draft"]["proof_idea"], "language": DSL,
             "previous_encoding": original["draft"], "operator_feedback": original.get("operator_feedback"),
             "screen": original.get("screen")})
        new_id = "c" + str(len(self.state["candidates"]) + 1).zfill(3)
        value = {**deepcopy(original["draft"]), "assumptions": encoding["assumptions"], "conclusions": encoding["conclusions"]}
        candidate = {"id": new_id, "draft": value, "dependency_id": original.get("dependency_id"),
                     "encoding_of": identifier, "encoding": encoding, "proposing_call": original["proposing_call"],
                     "encoding_call": call["call_id"], "verified": False, "status": "unsupported_encoding"}
        self.state["candidates"].append(candidate)
        if encoding["supported"]:
            try:
                candidate["draft"] = normalized(value)
                candidate["screen"] = screen(value)
                candidate["readback"] = statement(value)[0]
                review, review_call = self.call("SA-statement", StatementReview,
                    "Review the exact translation of this existing claim. Distinguish an implication from a conjunction. All listed assumptions imply all conclusions. Check any variable renaming. Compare the canonical statement with the original prose, not with the title alone. Treat exact rational counterexamples to the encoding as real defects. Novelty is not established.",
                    {"original_claim": original["draft"]["claim"], "encoding": encoding,
                     "canonical_statement": candidate["readback"], "screen": candidate["screen"], "brief": self.state["brief"]})
                candidate.update(statement_review=review, reviewing_call=review_call["call_id"],
                                 status="screen_refuted" if candidate["screen"]["status"] == "counterexample" else "awaiting_statement_review")
            except ValueError as exc:
                candidate.update(status="invalid_draft", validation_error=str(exc))
        self.state.update(status="awaiting_review", stop_reason="statement_review_required")
        self.save()

    def freeze(self, identifier, reviewer_kind, note):
        candidate = self.candidate(identifier)
        if candidate["status"] != "awaiting_statement_review":
            raise ValueError("Only a screened draft awaiting statement review can be frozen.")
        if screen(candidate["draft"])["status"] == "counterexample":
            raise ValueError("An exact rational counterexample blocks freezing.")
        if any(c["id"] != identifier and c.get("verified") and c.get("readback") == candidate["readback"] for c in self.state["candidates"]):
            raise ValueError("This canonical statement duplicates a verified result; it is not a new research target.")
        parent = self.frozen(self.candidate(candidate["dependency_id"])) if candidate.get("dependency_id") else None
        frozen = FrozenConjecture.create(candidate["draft"], {"kind": reviewer_kind, "note": note, "timestamp": utc_now()}, parent.fingerprint if parent else None)
        path = self.directory / "statements" / (identifier + ".json")
        if path.exists():
            raise ValueError("Frozen statements are immutable; propose a new candidate for a revision.")
        write_json(path, {"serialized": frozen.serialized, "fingerprint": frozen.fingerprint})
        candidate.update(status="frozen", fingerprint=frozen.fingerprint, operator_review=frozen.value()["review"])
        self.event("statement_frozen", candidate_id=identifier, packet=frozen.packet())
        self.save()

    def check_plan(self, candidate, argument, steps, require_reuse=False, applications=None):
        frozen = self.frozen(candidate)
        packet = frozen.packet()
        supporting = self.support(candidate)
        applications = applications or []
        parent_packet = supporting[0].packet() if supporting else None
        proposal = {"claim": candidate["draft"]["claim"], "assumptions": [str(x) for x in candidate["draft"]["assumptions"]],
                    "proof": argument, "repairs": [], "remaining_gaps": [], "simulator_requests": [], "milestone_attempts": [], "certificate": None}
        trace = []
        try:
            applications, placement = place_applications(steps, applications, parent_packet)
            trace.extend(placement)
            body = render_research_plan(steps, applications, parent_packet)
            proposal["certificate"] = {"kind": "lean4", "target_id": packet["id"], "proof": body}
            result = verify_frozen(proposal, frozen, supporting)
            trace.append({"kind": "full_plan", "status": result["status"], "source_sha256": result.get("source_sha256")})
            if result["status"] == "verified" and (not require_reuse or result.get("reused_lemma_in_printed_term")):
                return proposal, result, trace
            for index, step in enumerate(steps, 1):
                if sum(x['kind'] != 'scope_placement' for x in trace) >= 4:
                    break
                next_indent = steps[index]["indent"] if index < len(steps) else 0
                if (step["indent"] and next_indent) or (step["tactic"] == "have" and next_indent > step["indent"]) or step["arguments"].strip().endswith("by"):
                    continue
                completion = "assumption" if step["indent"] else "" if step["tactic"] in ("grind", "exact", "rfl", "assumption") else "grind"
                if index == len(steps) and not completion:
                    continue
                try:
                    body = render_research_plan(steps[:index], [a for a in applications if a["after_step"] <= index], parent_packet) + ("\n" + completion if completion else "")
                except ValueError:
                    continue  # An incomplete search prefix must not replace the full-plan diagnostic.
                if require_reuse and "MathAILab.lemma0" not in body:
                    continue
                option = deepcopy(proposal)
                option["certificate"]["proof"] = body
                checked = verify_frozen(option, frozen, supporting)
                trace.append({"kind": "bounded_search", "steps": index, "completion": completion,
                              "status": checked["status"], "source_sha256": checked.get("source_sha256")})
                self.event("candidate_check", candidate_id=candidate["id"], trace=trace[-1], result=checked)
                if checked["status"] == "verified" and (not require_reuse or checked.get("reused_lemma_in_printed_term")):
                    return option, checked, trace
            return proposal, result, trace
        except ValueError as exc:
            return proposal, {"engine": "lean4", "status": "rejected", "gaps": [str(exc)], "summary": "Structured plan could not be rendered.",
                              **({"application_scope": exc.detail} if hasattr(exc, "detail") else {})}, trace

    def check_output(self, candidate, output, argument, role, require_reuse):
        # Cache failures only, scoped to this process and immutable target.
        key = (candidate["fingerprint"], plan_key(output), require_reuse)
        if key in self.failed_plan_cache and not candidate.get('dependency_id'):
            proposal, result, trace = deepcopy(self.failed_plan_cache[key])
            proposal["proof"] = argument
            trace = [{"kind": "repeated_failed_plan", "status": result["status"], "cached": True}]
            self.event("repeated_failed_plan", candidate_id=candidate["id"], role=role)
            return proposal, result, trace
        proposal, result, trace = self.check_plan(candidate, argument, output["steps"], require_reuse, output.get("applications"))
        supporting = self.support(candidate)
        if supporting and not (is_verified_receipt(proposal, result) and result.get('reused_lemma_in_printed_term')):
            memory = candidate.setdefault('obligation_memory', {})
            feedback, assembled = advance_obligations(self.frozen(candidate), supporting, output.get('applications', []), memory)
            candidate['obligation_feedback'] = feedback
            trace.append({'kind': 'incremental_obligations', 'status': feedback['status'], 'evidence': feedback})
            self.event('incremental_obligations', candidate_id=candidate['id'], role=role, evidence=feedback,
                       checked_fact_count=len(memory.get('verified', {})))
            self.save()
            if assembled:
                proposal['certificate'] = assembled[0]
                result = verify_frozen(proposal, self.frozen(candidate), supporting)
            # Never mutate an authoritative receipt: it binds its exact result.
        if supporting and result['status'] != 'verified':
            try:
                result["application_obligations"] = application_obligations(output.get("applications", []), supporting[0])
            except ValueError:
                pass  # The renderer's error remains the authoritative diagnostic.
        if result["status"] in ("failed", "rejected") and not (result.get("compiler") or {}).get("timed_out"):
            self.failed_plan_cache[key] = deepcopy((proposal, result, trace))
        return proposal, result, trace

    def repair_context(self, history, identifier):
        return repair_brief(history, identifier)

    def prove(self, identifier, attempts=6):
        if type(attempts) is not int or not 1 <= attempts <= 30:
            raise ValueError("Attempt batch must be between 1 and 30; the session cap still applies.")
        candidate = self.candidate(identifier)
        if candidate["status"] not in ("frozen", "unresolved", "verified", "verified_reuse_pending"):
            raise ValueError("Statement must be reviewed and frozen before proving.")
        frozen = self.frozen(candidate)
        packet = frozen.packet()
        supporting = self.support(candidate)
        require_reuse = bool(supporting)
        if candidate.get("verified") and (not require_reuse or candidate.get("reuse_verified")):
            return
        stop_reason = "attempt_batch_finished"
        for _ in range(attempts):
            if self.state["loops_started"] >= self.state["max_loops"] or self.state["model_calls"] >= self.state["max_calls"]:
                self.state.update(status="completed", stop_reason="global_budget_exhausted")
                stop_reason = "global_budget_exhausted"
                self.save()
                break
            self.state["loops_started"] += 1
            iteration = self.state["loops_started"]
            self.state.update(status="running", stop_reason="")
            self.save()
            started = time.perf_counter()
            call_start = len(self.state["calls"])
            history = self.state.get("feedback_seed", []) + self.state["records"]
            previous = next((r for r in reversed(history) if r["candidate_id"] == identifier), None)
            repair = self.repair_context(history, identifier)
            feedback = ({"author": author_output(previous),
                         "formalizer": {k: previous.get("formalization", {}).get(k) for k in ("steps", "applications", "repair_intent")} if previous.get("formalization") else None}
                        if previous and repair["route"] != "change_strategy" else None)
            payload = {"frozen_statement": packet, "statement_review": candidate["statement_review"],
                       "interface_guide": interface_guide(), "previous_attempt": feedback, "repair_brief": repair}
            payload['incremental_workspace'] = {
                'memory': memory_brief(candidate.get('obligation_memory', {})),
                'next_step': candidate.get('obligation_feedback'),
                'instruction': 'Work on the first unresolved lemma hypothesis. Keep a useful substitution stable while its hypotheses are checked one per role call. If it is false or unprovable, revise the substitution. Checked facts remain available across retries. Assembly and normalization are tool assistance, not your unaided proof.',
                'objective': 'reuse_repair' if candidate.get('verified') and require_reuse else 'prove_frozen_target',
                'retained_verified_proof': candidate.get('verified_proof')}
            parent = supporting[0].packet() if supporting else None
            if supporting:
                parent = supporting[0].packet()
                payload['application_assembly_rules'] = [
                    'Applications are inserted at top-level boundaries only. after_step counts original structured steps, not inserted applications.',
                    'A have with an indented proof becomes available only after its last child step. Never insert an application immediately after the have header or inside its proof.',
                    'Names introduced inside a nested proof are unavailable outside it. Use only previously completed top-level facts or grind/assumption.',
                    'Use a fresh result_name. At the same insertion point, applications execute in their listed order and may use earlier results.',
                    'Place applications before exact/grind/rfl/assumption closes the main goal. Finish with exact result_name when its type matches the goal.',
                    'On a scope error, consult application_scope.available_names and eligible_later_positions; do not merely rename the missing fact.'
                ]
                payload["supporting_lemma"] = {"name": "MathAILab.lemma0", "statement": parent["statement"], "variables": parent["variables"],
                                               "hypotheses_in_order": parent["assumptions"],
                                               "instruction": "Use ONLY the structured applications field for lemma calls; do not also write apply/exact MathAILab.lemma0 in steps. Supply exactly one scalar expression per listed variable, in that order, and one proof per hypothesis. K is supplied by the renderer; the instance is implicit. For each substitution, first expand the resulting lemma hypotheses and check that they follow from the current context. Do not confuse the two slope parameters with offset parameters. The previous substitution may be mathematically wrong: derive a fresh substitution rather than repeating it. after_step places the application AFTER that numbered step: every named hypothesis must already exist there. Using grind as a hypothesis proof asks Lean to prove that obligation directly. Finish with exact result_name when its type is the goal, or use that result in subsequent reasoning. Never insert an application before its required facts have been introduced."}
            formal = None
            try:
                output, author_call = self.call("CA", proof_schema(ConjectureProof, parent),
                    "You proposed this conjecture and now attempt to prove its frozen statement. You cannot change assumptions or the conclusion. Give readable mathematical reasoning and a structured Lean tactic plan. Copy the server-derived intro scaffold to introduce all hypotheses. Prefer permitted Lean core tactics; no comments, imports, sorry, or invented library lemmas. A finite test is not a proof. If a supporting lemma is provided, use structured applications and explain its use; merely solving independently does not meet the reuse objective. " + REPAIR_INSTRUCTION, payload)
                author_proposal, author_check, author_trace = self.check_output(candidate, output, output["argument"], "CA", require_reuse)
                proposal, result, trace = author_proposal, author_check, author_trace
                if (result["status"] != "verified" or (require_reuse and not result.get("reused_lemma_in_printed_term"))) and self.state["model_calls"] < self.state["max_calls"]:
                    formal, formal_call = self.call("FA", proof_schema(ConjectureFormalization, parent),
                        "Translate the author's argument into a structured Lean 4 plan for the exact frozen statement. Use the intro scaffold and permitted tactics. Prefer grind after introductions for field algebra. A typed have with nested child steps is supported. Keep witnesses correct. Do not invent library names. Use structured applications for the supporting theorem when reuse is required. Do not change the frozen statement. " + REPAIR_INSTRUCTION,
                        {**payload, "author": output, "checker_feedback": author_check})
                    proposal, result, trace = self.check_output(candidate, formal, output["argument"], "FA", require_reuse)
                    formal.update(rendered_certificate=proposal["certificate"], checks=trace,
                                  completion_tactic=next((x.get("completion") for x in reversed(trace) if x["status"] == "verified"), ""))
                verified = is_verified_receipt(proposal, result)
                if verified:
                    candidate.update(verified=True, verified_proof=proposal["certificate"]["proof"],
                                     reuse_verified=bool(require_reuse and result.get("reused_lemma_in_printed_term")),
                                     status="verified_reuse_pending" if require_reuse and not result.get("reused_lemma_in_printed_term") else "verified")
                    write_json(self.directory / "proofs" / (identifier + ".json"), {"fingerprint": frozen.fingerprint, "proposal": proposal, "verification": result})
                else:
                    candidate["status"] = "verified_reuse_pending" if candidate.get('verified') and require_reuse else "unresolved"
                record = {"iteration": iteration, "run_id": self.state["id"], "candidate_id": identifier,
                          "author_output": output, "repair_brief": repair, "repair_assessment": assess_repair(output, author_check, previous),
                          "frozen_packet": packet, "conjecture_review": candidate["statement_review"], "operator_review": candidate["operator_review"],
                          "screen": candidate["screen"], "proposal": proposal, "author_proposal": author_proposal,
                          "author_verification": author_check, "author_score": score_iteration(author_proposal, author_check),
                          "formalization": formal, "verification": result, "checks": trace, "score": score_iteration(proposal, result),
                          "critique": None, "proof_gaps": [], "previous_proof_gaps": [], "proposal_sha256": digest(proposal),
                          "model_calls": self.state["model_calls"], "simulator_calls": 0, "elapsed_seconds": time.perf_counter() - started,
                          "reuse_confirmed": candidate.get("reuse_verified", False), "dependency_id": candidate.get("dependency_id")}
                calls = deepcopy(self.state["calls"][call_start:])
                for call in calls:
                    if call["stage"] == "CA":
                        call["raw_output"] = call["output"]
                        call["output"] = author_proposal
                record["agent_evaluations"] = evaluate_actions(record, packet, calls, previous)
                for row in record["agent_evaluations"]:
                    row.update(backend="openai", mode="discovery", model=row["model"])
                    role_trace = author_trace if row['role'] == 'CA' else trace
                    if row['role'] in ('CA', 'FA') and any(x['kind'] in ('scope_placement', 'incremental_obligations') for x in role_trace):
                        row['dimensions']['assembly_assisted'] = True
                    if row["role"] == "CA":
                        row["dimensions"]["tool_assisted"] = any(x['kind'] in ('scope_placement', 'incremental_obligations') or (x["kind"] == "bounded_search" and x["status"] == "verified") for x in author_trace)
                        row["raw_output"] = output
                        row["projection_note"] = "The displayed proposal is a deterministic projection of the original argument and tactic plan. Raw output is preserved."
                self.state["records"].append(record)
                with (self.directory / "iterations.jsonl").open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                self.event("proof_iteration", iteration=iteration, candidate_id=identifier, status=result["status"], reuse_confirmed=record["reuse_confirmed"])
                self.save()
                print(f"Loop {iteration}: {identifier} {result['status']}; reuse={record['reuse_confirmed']}", flush=True)
                if verified and (not require_reuse or candidate.get("reuse_verified")):
                    stop_reason = "checked_reuse_demonstrated" if require_reuse else "frozen_conjecture_verified"
                    break
            except Exception as exc:
                candidate["status"] = "unresolved"
                self.state.update(status="failed", stop_reason="role_or_checker_error")
                self.event("loop_error", iteration=iteration, candidate_id=identifier, error_type=type(exc).__name__)
                self.save()
                raise
        if stop_reason == "attempt_batch_finished" and (self.state["loops_started"] >= self.state["max_loops"] or self.state["model_calls"] >= self.state["max_calls"]):
            stop_reason = "global_budget_exhausted"
        self.state.update(status="completed", stop_reason=stop_reason)
        self.save()


def create_session(output: Path, model: str, formalizer_model: str, max_loops: int, max_calls: int, brief: str):
    if type(max_loops) is not int or not 1 <= max_loops <= 30 or type(max_calls) is not int or not 1 <= max_calls <= 120:
        raise ValueError("Require 1..30 proof loops and 1..120 total model calls.")
    directory = Path(output) / ("conjecture-" + uuid4().hex[:12])
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "statements").mkdir()
    (directory / "proofs").mkdir()
    state = {"id": directory.name, "brief": brief, "model": model, "formalizer_model": formalizer_model,
             "max_loops": max_loops, "max_calls": max_calls, "max_output_tokens": 4096,
             "loops_started": 0, "model_calls": 0, "batches": 0, "sequence": 0, "candidates": [], "records": [], "calls": [],
             "status": "created", "stop_reason": "", "usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "metadata_missing_calls": 0}}
    write_json(directory / "discovery-state.json", state)
    write_json(directory / "manifest.json", {"run_id": directory.name, "created_at": utc_now(), "backend": "openai", "mode": "discovery",
        "model": model, "pipeline": "conjecture", "max_iterations": max_loops, "max_model_calls": max_calls,
        "benchmark": {"id": "generated-affine-research", "title": "CA-generated affine conjectures", "statement": brief, "assumptions": []},
        "agent_evaluation_rubric": RUBRIC, "environment": _environment(),
        "scope": "Generated algebra statements, assistant or human statement approval, independent kernel checking; no novelty claim."})
    with DiscoverySession(directory) as session:
        session.save()
    return directory


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("start")
    start.add_argument("--output", type=Path, default=ROOT / "runs")
    start.add_argument("--model", default="gpt-4.1-mini")
    start.add_argument("--formalizer-model", default="gpt-4.1-mini")
    start.add_argument("--max-loops", type=int, default=30)
    start.add_argument("--max-calls", type=int, default=90)
    start.add_argument("--brief", default=BRIEF)
    for name in ("propose", "encode", "freeze", "feedback", "prove", "status"):
        sub = commands.add_parser(name)
        sub.add_argument("directory", type=Path)
        if name == "propose":
            sub.add_argument("--reuse-from")
            sub.add_argument("--focused-followup", action="store_true")
        if name in ("encode", "freeze", "feedback", "prove"):
            sub.add_argument("--candidate", required=True)
        if name in ("freeze", "feedback"):
            sub.add_argument("--reviewer", choices=("assistant", "human"), required=True)
            sub.add_argument("--note", required=True)
        if name == "prove":
            sub.add_argument("--attempts", type=int, default=6)
    args = parser.parse_args(argv)
    if args.command == "start":
        print(create_session(args.output, args.model, args.formalizer_model, args.max_loops, args.max_calls, args.brief))
        return 0
    with DiscoverySession(args.directory) as session:
        if args.command == "propose":
            session.propose(args.reuse_from, args.focused_followup)
        elif args.command == "encode":
            session.encode(args.candidate)
        elif args.command == "freeze":
            session.freeze(args.candidate, args.reviewer, args.note)
        elif args.command == "feedback":
            session.feedback(args.candidate, args.reviewer, args.note)
        elif args.command == "prove":
            session.prove(args.candidate, args.attempts)
        print(json.dumps({"directory": str(session.directory), "loops_started": session.state["loops_started"],
                          "max_loops": session.state["max_loops"], "model_calls": session.state["model_calls"],
                          "candidates": [{k: c.get(k) for k in ("id", "status", "readback", "verified", "reuse_verified")} for c in session.state["candidates"]]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
