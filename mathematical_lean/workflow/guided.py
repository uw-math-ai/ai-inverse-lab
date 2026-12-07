"""Evidence-routed attempts with separately attributed author and formalizer calls."""
from copy import deepcopy

from .evaluation import score_iteration
from .formalization import interface_guide, classify_failure, stagnation_count, render_plan
from .records import digest
from .schemas import Proposal, Formalization, GroundedCritique
from .verification import verify, is_verified_receipt
from .critique import SKEPTIC_POLICY


def run_guided(run) -> None:
    state = {}
    branch_id = 0
    alternative = False
    reviewed_prose = set()
    supporting = run.memory.retrieve(run.benchmark) if run.memory else []
    run.log.event("lemma_retrieval", supporting_lemmas=supporting,
                  policy="Only declared supporting targets; current target excluded; fresh Lean checks required.")
    for iteration in range(1, run.config.max_iterations + 1):
        previous_state = state
        if run.model_calls >= run.config.max_model_calls:
            run.guided_stop_reason = "model_call_budget_exhausted"
            break
        payload = {"benchmark": run.benchmark, "supporting_lemmas": supporting}
        instruction = "Propose a mathematical argument. A uniform choice of witnesses may prove existence in every field. Keep unproved steps explicit. A separate formalizer can translate the argument to Lean."
        stage = "CA"
        if iteration > 1:
            stage = "Alternative" if alternative else "Repair"
            payload.update(feedback={"verification": state["verification"], "routing": state["routing"]},
                           verified_checkpoint=run.verified_checkpoint)
            if alternative:
                instruction += " Choose a genuinely different construction or proof strategy. The previous branch repeated its blocker. Do not merely reword it."
            else:
                payload.update(proposal=state["proposal"], proof_ledger=run.ledger)
                if state.get("critique"):
                    payload["feedback"]["unconfirmed_skeptic"] = state["critique"]
                instruction += " Repair only substantiated defects. Test any skeptic objection against the quantified assumptions before adopting it. A verified checkpoint must remain available; no proof or hypothesis may be silently weakened."
        author = run.call(stage, Proposal, instruction, payload, iteration)
        author_check = verify(author, run.benchmark)
        run.log.event("author_check", iteration=iteration, result=author_check)
        state = {"iteration": iteration, "proposal": deepcopy(author), "author_proposal": deepcopy(author),
                 "author_verification": author_check, "author_score": score_iteration(author, author_check),
                 "critique": None, "formalization": None, "supporting_lemmas": supporting,
                 "branch_id": branch_id, "routing": {"author": classify_failure(author_check)}}
        category = state["routing"]["author"]["category"]
        provider_failure = False
        if category not in ("verified", "infrastructure", "specification") and run.model_calls < run.config.max_model_calls:
            try:
                formal = run.call("FA", Formalization,
                    "Return a STRUCTURED TACTIC PLAN, not a whole proof string. The server renders the steps into a certificate for the fixed target. Introduce every binder in the quantified goal, including the typeclass instance, in one intro step. Then prefer the grind tactic with empty arguments for field equalities and propositional goals: it already handles cancellation and disjunctions. For an existential goal supply explicit witnesses in an exact step. Follow the checked unrelated examples. Do not put comments, newlines, or comma-separated Lean 3 syntax in arguments. indent is 0 for top-level steps, 1 for steps inside have ... := by. Use no unavailable lemma names. You may inline a freshly checked supporting proof as a local have. Empty steps mean no proof. Explain any departure from the author's argument; a certificate alone does not validate that prose.",
                    {"benchmark": run.benchmark, "proposal": author, "checker_feedback": author_check,
                     "previous_formalization": previous_state.get("formalization"),
                     "previous_checker_feedback": previous_state.get("verification"),
                     "interface_guide": interface_guide(), "supporting_lemmas": supporting}, iteration)
                state["formalization"] = deepcopy(formal)
                try:
                    body = render_plan(formal["steps"])
                    state["proposal"]["certificate"] = ({"kind": "lean4", "target_id": run.benchmark["id"], "proof": body} if body else None)
                    state["formalization"]["rendered_certificate"] = state["proposal"]["certificate"]
                    # Bounded local proof search: check a complete top-level
                    # prefix, or complete that prefix with the permitted grind
                    # tactic. Preserve raw model output and label tool assistance.
                    prefix_checks = []
                    for index, step in enumerate(formal["steps"], 1):
                        next_indent = formal["steps"][index]["indent"] if index < len(formal["steps"]) else 0
                        if (step["indent"] and next_indent) or (step["tactic"] == "have" and next_indent > step["indent"]) or step["arguments"].strip().endswith("by"):
                            continue
                        if len(prefix_checks) >= 3:
                            break
                        prefix = deepcopy(state["proposal"])
                        completion = "assumption" if step["indent"] else "" if step["tactic"] in ("grind", "exact", "rfl", "assumption") else "grind"
                        if index == len(formal["steps"]) and not completion:
                            continue
                        prefix["certificate"]["proof"] = render_plan(formal["steps"][:index]) + ("\n" + completion if completion else "")
                        checked = verify(prefix, run.benchmark)
                        run.log.event("formalizer_prefix_check", iteration=iteration, steps=index, completion_tactic=completion, result=checked)
                        prefix_checks.append({"steps": index, "completion_tactic": completion, "status": checked["status"], "source_sha256": checked.get("source_sha256")})
                        if is_verified_receipt(prefix, checked):
                            state["proposal"] = prefix
                            state["formalization"]["rendered_certificate"] = prefix["certificate"]
                            state["formalization"]["accepted_prefix_steps"] = index
                            state["formalization"]["completion_tactic"] = completion
                            state["formalization"]["certificate_origin"] = "formalizer_with_bounded_search" if completion else "formalizer_verified_prefix"
                            break
                    state["formalization"]["prefix_checks"] = prefix_checks
                except ValueError as exc:
                    state["formalization"]["render_error"] = str(exc)
                    state["routing"]["formalizer"] = "plan_rejected_original_preserved"
            except Exception:
                provider_failure = True
                state["routing"]["formalizer"] = "call_failed_original_preserved"
        try:
            state.update(run.verifier_agent(state) if not provider_failure and run.model_calls < run.config.max_model_calls else {"verification_advice": None})
        except Exception:
            provider_failure = True
            state["verification_advice"] = None
        state.update(run.verification(state))
        final = classify_failure(state["verification"])
        state["routing"]["final"] = final
        prose_id = digest([state["proposal"]["claim"], state["proposal"]["assumptions"], state["proposal"]["proof"]])
        eligible = final["category"] in ("verified", "proof_obligation", "specification")
        if (not provider_failure and run.config.mode == "multi" and eligible and prose_id not in reviewed_prose
                and run.model_calls < run.config.max_model_calls):
            try:
                state["critique"] = run.call("SA", GroundedCritique,
                    SKEPTIC_POLICY + " Audit the prose-to-target correspondence. The compiler outcome is supplied. Do not claim a verified formal target is false; you can flag a mismatch in the prose. Every gap must quote the disputed claim and give a concrete validation test. Set simulator_requests=[]; this pass does not execute skeptic probes.",
                    {"benchmark": run.benchmark, "proposal": state["proposal"], "verification": state["verification"]}, iteration)
                reviewed_prose.add(prose_id)
                state["routing"]["skeptic"] = "semantic_audit"
            except Exception:
                provider_failure = True
                state["routing"]["skeptic"] = "call_failed_checked_proof_preserved"
        else:
            state["routing"]["skeptic"] = ("disabled_in_single_mode" if run.config.mode == "single" else
                "budget_exhausted" if run.model_calls >= run.config.max_model_calls else
                "already_reviewed_prose" if prose_id in reviewed_prose else "interface_failure_first")
        run.record(state)
        run.log.event("routing_decision", iteration=iteration, routing=state["routing"])
        if provider_failure:
            raise RuntimeError("A guided role call failed. The author, checker result, and available proof checkpoint were preserved; inspect the recorded call status.")
        if run.config.stop_on_verified and is_verified_receipt(state["proposal"], state["verification"]):
            run.guided_stop_reason = "formal_target_verified"
            break
        if final["category"] == "infrastructure":
            run.guided_stop_reason = "checker_unavailable"
            break
        branch_records = [record for record in run.records if record.get("branch_id") == branch_id]
        if stagnation_count(branch_records) >= 2:
            if branch_id:
                run.guided_stop_reason = "stagnation_after_alternative"
                break
            alternative, branch_id = True, 1
        else:
            alternative = False
