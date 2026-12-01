"""Budgeted LangGraph CA -> SA -> verification -> repair research loop."""

from dataclasses import asdict, dataclass
from copy import deepcopy
from importlib.metadata import PackageNotFoundError, version
import hashlib
import json
from pathlib import Path
import platform
import re
import time
from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel

from .backends import DemoBackend, OpenAIBackend, live_backend
from .agent_evaluation import RUBRIC, evaluate_actions, summarize_agents
from .benchmarks import DEFAULT_BENCHMARK_ID, load_benchmark
from .q_agent_problem import HIDDEN_Q_ID, CheckedQProposal, MilestoneQProposal
from .q_scoped import SCOPED_Q_ID, ScopedQProposal, ScopedCritique, scope_review, filtered_critique, controller as q_controller
from .evaluation import proposal_digest, score_iteration
from .records import RunLog, digest, render_report, utc_now, write_json
from .schemas import Critique, Proposal, VerificationAdvice
from .ledger import advance_ledger, trajectory_metrics, iteration_evidence

MAX_ITERATIONS = 10
from .simulator import run_simulator_request
from .verification import is_verified_receipt, lean_status, verify


@dataclass(frozen=True)
class RunConfig:
    mode: Literal["multi", "single"] = "multi"
    backend: Literal["demo", "openai", "openrouter"] = "demo"
    model: str = "gpt-4o-mini"
    rounds: int = 10
    max_output_tokens: int = 16000
    max_simulator_calls: int = 0
    seed: int = 2026
    benchmark_id: str = DEFAULT_BENCHMARK_ID
    pair_id: str | None = None
    ca_model: str = ""
    sa_model: str = ""
    verifier_model: str = ""
    budget_policy: Literal["calls", "iterations"] = "calls"
    reasoning_effort: str = ""
    stop_on_verified: bool = False
    pipeline: Literal["classic", "guided"] = "classic"
    formalizer_model: str = ""
    reuse_lemmas: bool = False

    def __post_init__(self) -> None:
        if self.pipeline not in ("classic", "guided") or type(self.reuse_lemmas) is not bool:
            raise ValueError("pipeline must be classic or guided; reuse_lemmas must be a boolean.")
        if type(self.stop_on_verified) is not bool:
            raise ValueError("stop_on_verified must be a boolean.")
        if self.mode not in ("multi", "single") or self.backend not in ("demo", "openai", "openrouter"):
            raise ValueError("Unknown mode or backend.")
        if self.budget_policy not in ("calls", "iterations"):
            raise ValueError("budget_policy must be calls or iterations.")
        if self.reasoning_effort not in ("", "none", "low", "medium", "high"):
            raise ValueError("reasoning_effort must be empty, none, low, medium or high.")
        for name in ("model", "ca_model", "sa_model", "verifier_model", "formalizer_model"):
            value = getattr(self, name)
            if not isinstance(value, str) or (value and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,119}", value)) or (name == "model" and not value):
                raise ValueError(f"{name} must be a model identifier (120 characters maximum).")
        load_benchmark(self.benchmark_id)
        if self.benchmark_id == SCOPED_Q_ID and self.pipeline != 'classic':
            raise ValueError('The scoped hidden-q controller uses the classic CA/SA/VA workflow.')
        for name, low, high in (("rounds", 1, 30 if self.benchmark_id in (HIDDEN_Q_ID, SCOPED_Q_ID) else MAX_ITERATIONS), ("max_output_tokens", 256, 131072),
                                ("max_simulator_calls", 0, 80), ("seed", 0, 2**31 - 1)):
            value = getattr(self, name)
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f"{name} must be an integer in [{low}, {high}].")

    @property
    def max_model_calls(self) -> int:
        return (2 + bool(self.verifier_model)) * self.rounds

    @property
    def max_iterations(self) -> int:
        cap = 30 if self.benchmark_id in (HIDDEN_Q_ID, SCOPED_Q_ID) else MAX_ITERATIONS
        if self.pipeline == "guided":
            return min(self.rounds if self.budget_policy == "iterations" else self.max_model_calls, cap)
        calls_per_iteration = (2 if self.mode == "multi" else 1) + bool(self.verifier_model)
        configured = self.rounds if self.budget_policy == "iterations" else self.max_model_calls // calls_per_iteration
        return min(configured, cap)

    def role_model(self, stage: str) -> str:
        if stage == "FA":
            return self.formalizer_model or self.ca_model or self.model
        return (self.sa_model if stage == "SA" else self.verifier_model if stage == "VA" else self.ca_model) or self.model


class ResearchState(TypedDict, total=False):
    iteration: int
    proposal: dict
    critique: dict | None
    verification: dict
    simulator_results: list[dict]
    verification_advice: dict | None
    milestone_checks: list[dict]
    scope_review: list[dict]
    proof_precheck: dict
    review_routing: dict


COMMON_PROMPT = (
    "You are working on a proof-blind mathematical benchmark. Use only the supplied "
    "statement, definitions, assumptions and allowed prior results. You have no retrieval "
    "or filesystem access. Do not cite or reproduce a remembered published proof; disclose "
    "recognition in remaining_gaps (Proposal) or assessment (Critique). Keep the original target and all its "
    "assumptions explicit. The server owns the formal goal and hypotheses. Prose wording is "
    "reviewed separately; harmless paraphrasing does not block Lean. Never replace the target_id. A finite example "
    "cannot prove the universal claim. Return the required structured "
    "schema. Write proof as readable mathematical prose with short paragraphs and equations delimited "
    "by $...$ or $$...$$. Do not put Lean tactics, JSON, or raw code in the prose proof field. "
    "Put executable Lean ONLY in certificate.proof. Critiques and advice must also use readable prose "
    "and explicit math delimiters. In a Proposal, use an empty proof when no proof is available. Never certify your own proof. "
    "Simulator requests are optional bounded numerical probes on path3, paper8 or paper9; "
    "use a fixed h for comparing nonnegative killing potentials. The simulator uses first "
    "positive-time passage/return observations, which differ from occupancy probabilities. "
    "The primary path is Lean formal verification. Simulator probes are disabled by default "
    "and never certify a proof. In a Proposal, "
    "null certificate and empty repair lists are valid. Empty simulator_requests are valid "
    "for either schema. For Lean-ready benchmarks submit certificate.kind=lean4, the exact target_id, "
    "and a proof body within the supplied proof-language contract. The server fixes the theorem and "
    "audits its axioms. No sorry, admit, new axioms, imports or executable metaprogramming. "
    "Optional milestone_attempts may prove only listed public milestone IDs. All other subclaims remain unverified. "
    "Read verification_contract.proof_language before writing Lean. Only Lean core is installed; "
    "do not use remembered Mathlib lemma names. Local names may be introduced normally. "
    "A preflight rejection means Lean did not run; remove unsupported constructs, do not repeat them. "
    "Use compiler diagnostics to repair proofs. For formalization_pending targets use certificate=null."
)


def _environment() -> dict:
    dependencies = {}
    for package in ("langgraph", "langchain", "langchain-openai", "pydantic", "numpy"):
        try:
            dependencies[package] = version(package)
        except PackageNotFoundError:
            dependencies[package] = None
    # Content hashes remain useful on machines without a usable git executable.
    project = Path(__file__).resolve().parent.parent
    source_paths = list((project / "workflow").glob("*.py"))
    source_paths += list((project / "forwardSimulation" / "forward_sim").glob("*.py"))
    source_paths += list((project / "workflow" / "lean" / "MathAILab").glob("*.lean"))
    source_paths += list((project / "workflow").glob("q_problem*.json"))
    sources = {str(path.relative_to(project)): hashlib.sha256(path.read_bytes()).hexdigest()
               for path in sorted(source_paths)}
    return {"python": platform.python_version(), "dependencies": dependencies, "lean": lean_status(), "source_sha256": sources}


class ResearchRun:
    def __init__(self, config: RunConfig, log: RunLog, backend: Any = None):
        self.config, self.log = config, log
        self.benchmark = load_benchmark(config.benchmark_id)
        self.backend = backend
        self.ledger = None
        self.verified_checkpoint = None
        self.role_backends = {}
        self.records: list[dict] = []
        self.calls: list[dict] = []
        self.agent_evaluations: list[dict] = []
        self.model_calls = 0
        self.simulator_calls = 0
        self.usage = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "metadata_missing_calls": 0}
        self.started = time.perf_counter()
        self.guided_stop_reason = None
        self.memory = None

    def call(self, stage: str, schema: type[BaseModel], system: str, payload: dict, iteration: int) -> dict:
        if self.model_calls >= self.config.max_model_calls:
            raise RuntimeError("Model call budget exhausted.")
        payload = dict(payload)
        if self.config.benchmark_id == SCOPED_Q_ID:
            if stage in ('CA','Repair','Alternative'): schema=ScopedQProposal
            if stage == 'SA': schema=ScopedCritique
            payload['scope_contract']=self.benchmark['scope_contract']
        if self.config.benchmark_id == HIDDEN_Q_ID and stage in ('CA', 'Repair', 'Alternative'):
            pending = set(self.benchmark['milestone_ids']) - set((self.ledger or {}).get('milestones', {}))
            schema = MilestoneQProposal if pending else CheckedQProposal
            payload['required_checks'] = {'unverified_milestone_ids': sorted(pending),
                'numerical_request': 'Exactly one paper8 request: h=1.0, observed=null, eight numeric q values between 0 and 0.25, T=1..17. These conservative bounds are always admissible. For comparison change only hidden entries. q_other=null for first_passage.',
                'milestone': 'Submit a proof for at least one listed unverified milestone while any remain; null or empty optional fields cannot bypass this requirement.'}
        if (stage in ("CA", "Repair") or self.config.benchmark_id in (HIDDEN_Q_ID,SCOPED_Q_ID)) and self.benchmark.get("milestone_ids"):
            payload["milestone_packets"] = [load_benchmark(key) for key in self.benchmark["milestone_ids"]]
        common = COMMON_PROMPT
        if self.config.benchmark_id == SCOPED_Q_ID:
            common += (' The branch is frozen to ZERO FORCING and EXACT DATA. Non-peeling cases, arbitrary B without zero forcing, and noise are optional extensions, never prerequisites for this theorem. '
                       'The full graph target is executable: HiddenQRecoveryGoal includes definitions of firstHit, the actual reconstruction, and its squared-error bound. No successful proof has been supplied. '
                       'Focus each attempt on one named obligation and specify a concrete expected check. Repeating a gap status is not progress. '
                       'Prefer structured certificate steps: one tactic per step, sibling indent 0, child have proofs indent 1. Set proof=null when steps are supplied; set steps=null for raw proof text. The host renders indentation. '
                       'Read proof_feedback and the checked lemma_catalog before repairing. Apply lemmas to facts already established; grind is not guaranteed to prove nonnegative products. '
                       'For an algebra-only repair, simulator_requests may be an empty array. Keep explanations concise; do not fill the response budget by restating the full gap list. '
                       'SA: classify every gap by obligation_id, quote the claim and explain why the gap matters under the fixed assumptions. Classify excluded extensions as scope_extension. '
                       'VA: assess only this frozen branch; do not widen it. Lean independently checks the full target and submitted component certificates.')
        if self.config.benchmark_id == HIDDEN_Q_ID:
            common += (' This is the actual hidden-q research question. Develop sufficient geometric hypotheses, a constructive reconstruction and explicit finite-horizon error statement through the CA/SA/VA workflow. '
                       'Follow benchmark.research_rules. The known observation dataset is evidence, not a solved theorem. '
                       'A proposed additional sufficient condition on B is permitted if explicitly stated; do not silently change the killed-walk model. '
                       'Use at most one simulator request per role in this iteration. Submit numeric admissible potentials, h=1, graph=paper8. '
                       'Do not claim a general theorem, exhaustive search, or a repaired gap solely because agents agree. '
                       'For CA/Repair: submit at least one unverified listed milestone proof while any remains open. Once proved, preserve it and work on the missing probabilistic/graph or error-bound argument. '
                       'Your general certificate remains null until a reviewed full formal target exists; this does not prevent Lean checking your milestone_attempts.')
        if self.config.pipeline == "guided":
            common = common.replace("A finite example cannot prove the universal claim.",
                "A numerical example cannot prove a universal identity. A uniform construction in an arbitrary field CAN prove a universally quantified existence statement, including in positive characteristic.")
            common += " Critiques are unconfirmed hypotheses. Preserve valid constructions until an objection is checked. A formalizer changes only the certificate, never the target or author prose."
            if stage == "FA":
                common = ("You construct a Lean 4 tactic plan for a repository-owned fixed theorem. "
                          "Your only output is the requested Formalization schema. The theorem and hypotheses cannot change. "
                          "The library is Lean core, not Mathlib. Follow the supplied language contract and checked examples. "
                          "Start from the quantified target rather than copying broken Lean from the author. "
                          "No comments, imports, axioms, sorry, executable metaprogramming, or invented lemma names. "
                          "A complete certificate is checked independently; do not claim success yourself.")
        messages = [{"role": "system", "content": common + "\n\n" + system},
                    {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}]
        self.model_calls += 1
        call_id = self.model_calls
        self.log.event("model_request", call_id=call_id, stage=stage, iteration=iteration,
                       model=self.config.role_model(stage), messages=messages, output_schema_name=schema.__name__, output_schema=schema.model_json_schema())
        started = time.perf_counter()
        call = {"call_id": call_id, "stage": stage, "iteration": iteration,
                "status": "invalid_output", "output": None, "usage": {},
                "input": messages, "input_sha256": digest(messages), "model": self.config.role_model(stage)}
        self.calls.append(call)
        try:
            backend = self.backend
            if backend is None:
                model = self.config.role_model(stage)
                if model not in self.role_backends:
                    self.role_backends[model] = live_backend(self.config.backend, model, self.config.max_output_tokens, self.config.seed, self.config.reasoning_effort)
                backend = self.role_backends[model]
            response = backend.invoke(stage, schema, messages)
        except Exception as exc:
            call.update(status="provider_error", elapsed_seconds=time.perf_counter() - started)
            self.usage["metadata_missing_calls"] += 1
            self.log.event("model_error", call_id=call_id, stage=stage, iteration=iteration,
                           error_type=type(exc).__name__, error=str(exc), elapsed_seconds=time.perf_counter()-started)
            raise
        call["elapsed_seconds"] = time.perf_counter() - started
        self.log.event("model_response", call_id=call_id, stage=stage, iteration=iteration,
                       response=response, elapsed_seconds=time.perf_counter()-started)
        usage = response.get("usage")
        if not isinstance(usage, dict) or not all(key in usage for key in ("input_tokens", "output_tokens", "total_tokens")):
            self.usage["metadata_missing_calls"] += 1
        if isinstance(usage, dict):
            for key in ("input_tokens", "output_tokens", "total_tokens"):
                value = usage.get(key)
                if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
                    self.usage[key] += value
                    call["usage"][key] = value
        metadata = response.get("raw", {}).get("response_metadata", {})
        refusal = response.get("raw", {}).get("additional_kwargs", {}).get("refusal")
        if metadata.get("finish_reason") in ("length", "max_tokens"):
            raise ValueError(f"{stage} exceeded its output cap; partial response was preserved.")
        if refusal or response.get("parsing_error") or response.get("parsed") is None:
            raise ValueError(f"{stage} did not return a valid structured answer; see model_response event.")
        # Validate even injected/fake backends, not just provider-parsed output.
        result = schema.model_validate(response["parsed"]).model_dump()
        call.update(status="completed", output=result)
        return result

    def ca(self, state: ResearchState) -> dict:
        proposal = self.call("CA", Proposal,
            "Propose a precise claim and attempt an independent proof of the given theorem. "
            "Repairs must be empty in the initial attempt. State unproved steps candidly.",
            {"benchmark": self.benchmark}, 1)
        return {"iteration": 1, "proposal": proposal, "critique": None}

    def sa(self, state: ResearchState) -> dict:
        critique = self.call("SA", Critique,
            "Act as an independent skeptic. Check quantifiers, assumptions, repeated eigenvalues, "
            "time indexing, missing arguments and possible counterexamples. Do not take the "
            "author's confidence as evidence. Give stable gap_id values so repairs can refer to "
            "them. Mark scope=general_proof for Lean proof gaps and numerical_probe for "
            "simulator findings. target_preserved and assumptions_preserved are unverified reviewer opinions.",
            {"benchmark": self.benchmark, "proposal": state["proposal"],
             "proof_feedback":state.get('proof_precheck')}, state["iteration"])
        return {"critique": critique, "scope_review": scope_review(critique) if self.config.benchmark_id == SCOPED_Q_ID else []}

    def verifier_agent(self, state: ResearchState) -> dict:
        if not self.config.verifier_model:
            return {"verification_advice": None}
        instruction = ("Independently audit the fixed zero-forcing theorem and its exact-data error bound. The complete executable target is supplied. Audit the skeptic's scope classifications and identify one concrete mathematical or formal repair; never demand non-peeling or noisy-data extensions. " if self.config.benchmark_id == SCOPED_Q_ID else
            "Independently audit the hidden-q theorem candidate, its proposed sufficient conditions, finite horizon and error bound. Audit the skeptic's objections rather than agreeing automatically. Identify the next concrete obligation, and assess any submitted milestone certificates. The full graph formalization is pending, so do not predict a universal Lean verification from a component proof. " if self.config.benchmark_id == HIDDEN_Q_ID else
            "Independently predict whether the exact submitted Lean proof will verify. Inspect theorem alignment and mathematical obligations. ")
        advice = self.call("VA", VerificationAdvice, instruction +
            "Return uncertain when you cannot tell. Your prediction is not certification. " +
            ("The supplied proof_feedback contains this attempt's actual Lean results; audit those results and the mathematical interpretation." if state.get('proof_precheck') else "You have not yet seen this attempt's compiler result."),
            {"benchmark": self.benchmark, "proposal": state["proposal"], "critique": state.get('critique'),
             'scope_review':state.get('scope_review',[]),
             'proof_feedback':state.get('proof_precheck'),
             "verified_milestones": (self.ledger or {}).get('milestones', {})}, state["iteration"])
        return {"verification_advice": advice}

    def check_proofs(self, state: ResearchState) -> dict:
        result=verify(state['proposal'],self.benchmark)
        milestones=[]
        for attempt in state['proposal'].get('milestone_attempts',[]):
            identifier=attempt['benchmark_id']
            if identifier not in self.benchmark.get('milestone_ids',[]):
                milestones.append({**attempt,'status':'rejected','reason':'Not a listed supporting milestone.'})
                continue
            packet=load_benchmark(identifier)
            certificate={'kind':'lean4','target_id':identifier,
                         **{k:attempt[k] for k in ('proof','steps') if k in attempt}}
            candidate={'claim':packet['statement'],'assumptions':packet['assumptions'],'certificate':certificate}
            receipt=verify(candidate,packet)
            if self.memory is not None and is_verified_receipt(candidate,receipt):
                self.memory.publish(candidate,packet,receipt)
            milestones.append({**attempt,**receipt,'benchmark_id':identifier})
        return {'proposal_sha256':digest(state['proposal']),'verification':result,'milestone_checks':milestones}

    def precheck(self, state: ResearchState) -> dict:
        checked=self.check_proofs(state)
        self.retain_checked_target(state,checked['verification'])
        submitted=checked['milestone_checks']+([checked['verification']] if state['proposal'].get('certificate') else [])
        def interface_failure(item):
            return (item.get('status')=='rejected' and not item.get('compiler')) or item.get('repair_feedback',{}).get('category')=='lean_syntax'
        blocked=bool(submitted) and all(interface_failure(item) for item in submitted)
        routing={'action':'repair_before_review' if blocked else 'review_checked_attempt',
                 'reason':'Submitted proofs need an interface repair; SA/VA calls are deferred.' if blocked else 'SA and VA receive the executed Lean results.'}
        self.log.event('proof_precheck',iteration=state['iteration'],checks=checked,routing=routing)
        write_json(self.log.path/'lean-verification.json',checked['verification'])
        proof_file=self.log.path/'proof.lean'
        if checked['verification'].get('source'):
            proof_file.write_text(checked['verification']['source'],encoding='utf-8')
        else:
            proof_file.unlink(missing_ok=True)
        return {'proof_precheck':checked,'verification':checked['verification'],'milestone_checks':checked['milestone_checks'],
                'review_routing':routing,'critique':None,'scope_review':[],'verification_advice':None,'simulator_results':[]}

    def after_precheck(self, state: ResearchState) -> str:
        if state['review_routing']['action']=='repair_before_review': return 'Record'
        return 'SA' if self.config.mode=='multi' else 'VerifierAgent'

    def retain_checked_target(self, state: ResearchState, result: dict) -> None:
        if is_verified_receipt(state['proposal'],result) and self.verified_checkpoint is None:
            self.verified_checkpoint={'iteration':state['iteration'],'proposal':state['proposal'],'verification':result}
            (self.log.path/'verified-proof.lean').write_text(result['source'],encoding='utf-8')
            write_json(self.log.path/'verified-checkpoint.json',self.verified_checkpoint)

    def verification(self, state: ResearchState) -> dict:
        results = []
        requests = [("proposal", item) for item in state["proposal"]["simulator_requests"]]
        if state.get("critique"):
            requests += [("skeptic", item) for item in state["critique"]["simulator_requests"]]
        for origin, request in requests:
            cleaned = {key: value for key, value in request.items() if value is not None}
            if self.simulator_calls >= self.config.max_simulator_calls:
                result = {"status": "skipped", "reason": "Per-run simulator budget exhausted.", "evidence_kind": "none"}
            else:
                self.simulator_calls += 1
                result = run_simulator_request(cleaned)
            result_record = {"origin": origin, "request": cleaned, "result": result}
            results.append(result_record)
            self.log.event("simulator_result", iteration=state["iteration"], **result_record)
        checked=state.get('proof_precheck')
        if not checked or checked.get('proposal_sha256')!=digest(state['proposal']): checked=self.check_proofs(state)
        result=checked['verification']
        if self.memory is not None and is_verified_receipt(state["proposal"], result):
            self.memory.publish(state["proposal"], self.benchmark, result)
        self.retain_checked_target(state,result)
        if result.get("source"):
            (self.log.path / "proof.lean").write_text(result["source"], encoding="utf-8")
        else:
            (self.log.path / "proof.lean").unlink(missing_ok=True)
        write_json(self.log.path / "lean-verification.json", result)
        self.log.event("verification", iteration=state["iteration"], result=result)
        return {"verification": result, "simulator_results": results, "milestone_checks": checked['milestone_checks']}

    def record(self, state: ResearchState) -> dict:
        critique = state.get("critique")
        active_critique=filtered_critique(critique,state.get('scope_review',[]))
        gaps = [{**gap, "source": "skeptic", "assessment_status": "reported"} for gap in active_critique["gaps"]] if active_critique else []
        gaps += [{"gap_id": f"verification_{state['iteration']}_{i}", "description": gap,
                  "severity": "unassessed", "source": "verification", "scope": "general_proof", "assessment_status": "checker_finding"}
                 for i, gap in enumerate(state["verification"]["gaps"], 1)]
        gaps += [{"gap_id": f"author_{state['iteration']}_{i}", "description": gap,
                  "severity": "unassessed", "source": "author", "scope": "general_proof", "assessment_status": "self_reported"}
                 for i, gap in enumerate(state["proposal"]["remaining_gaps"], 1)]
        score = score_iteration(state["proposal"], state["verification"])
        gaps = [{**gap, "source_iteration": state["iteration"]} for gap in gaps]
        record = {"schema_version": 2, "run_id": self.log.run_id, "iteration": state["iteration"],
                  "proposal_sha256": proposal_digest(state["proposal"]), "proposal": state["proposal"],
                  "critique_sha256": proposal_digest(critique) if critique else None,
                  "critique": critique, "verification_advice": state.get("verification_advice"),
                  "milestone_checks": state.get("milestone_checks", []), "proof_gaps": gaps, "verification": state["verification"],
                  "simulator_results": state.get("simulator_results", []), "score": score,
                  "model_calls": self.model_calls, "simulator_calls": self.simulator_calls,
                  "elapsed_seconds": time.perf_counter() - self.started}
        for key in ("author_proposal", "author_verification", "author_score", "formalization",
                    "routing", "supporting_lemmas", "branch_id", "scope_review", "review_routing"):
            if key in state:
                record[key] = state[key]
        self.ledger = advance_ledger(self.ledger, record, self.benchmark)
        record["ledger"] = self.ledger
        record["progress_evidence"] = iteration_evidence(record, self.records[-1] if self.records else None)
        if self.config.benchmark_id == SCOPED_Q_ID:
            record['research_control']=q_controller(self.records,record)
            self.log.event('research_control',iteration=record['iteration'],decision=record['research_control'])
            if record['research_control']['action']=='stop': self.guided_stop_reason='stagnation_no_verified_progress'
            if record['research_control']['action']=='complete': self.guided_stop_reason='formal_target_verified'
        write_json(self.log.path / "proof-ledger.json", self.ledger)
        self.evaluate_record(record)
        self.records.append(record)
        self.log.iteration(record)
        if self.config.benchmark_id in (HIDDEN_Q_ID,SCOPED_Q_ID):
            roles='CA checked; reviews deferred' if state.get('review_routing',{}).get('action')=='repair_before_review' else 'CA/SA/VA recorded'
            print(f"Iteration {state['iteration']}/{self.config.max_iterations}: {roles}; verified milestones={len(self.ledger['milestones'])}; simulator calls={self.simulator_calls}", flush=True)
        return {}

    def evaluate_record(self, record: dict) -> None:
        record["previous_proof_gaps"] = [gap for prior in self.records for gap in prior["proof_gaps"]]
        calls = [call for call in self.calls if call["iteration"] == record["iteration"]]
        record["agent_evaluations"] = evaluate_actions(
            record, self.benchmark, calls, self.records[-1] if self.records else None)
        for row in record["agent_evaluations"]:
            row.update(mode=self.config.mode, backend=self.config.backend, model=self.config.role_model(row["role"]))
            self.agent_evaluations.append(row)
            self.log.agent_evaluation(row)

    def evaluate_unfinished_calls(self) -> None:
        completed = {record["iteration"] for record in self.records}
        for iteration in sorted({call["iteration"] for call in self.calls} - completed):
            calls = [call for call in self.calls if call["iteration"] == iteration]
            proposal = next((call["output"] for call in calls if call["stage"] in ("CA", "Repair", "Alternative") and call["output"]), {})
            critique = next((call["output"] for call in calls if call["stage"] == "SA"), None)
            gaps = [{**gap, "source": "skeptic", "assessment_status": "reported", "source_iteration": iteration}
                    for gap in (critique or {}).get("gaps", [])]
            self.evaluate_record({"run_id": self.log.run_id, "iteration": iteration,
                                  "proposal": proposal, "critique": critique, "proof_gaps": gaps,
                                  "verification": {"status": "not_recorded", "summary": "The iteration stopped before a verification result was recorded."},
                                  "score": score_iteration(proposal, {})})

    def repair(self, state: ResearchState) -> dict:
        iteration = state["iteration"] + 1
        feedback = {"verification": state["verification"], "simulator_results": state.get("simulator_results", []),
                    "verification_advice": state.get("verification_advice"), "milestone_checks": state.get('milestone_checks', [])}
        if self.config.mode == "multi":
            feedback["skeptic"] = state.get("critique")
            instruction = "Repair the proposal using the skeptic and tool feedback."
        else:
            instruction = "As the same single researcher, critique and revise your own preceding attempt using tool feedback."
        if self.verified_checkpoint is not None:
            instruction += (
                " A proof of the fixed target has already passed Lean; the verified checkpoint is preserved. "
                "Use this round to audit the prose-to-formal correspondence, improve clarity or simplify the proof, "
                "or develop a distinct supported proof. Preserve the target and hypotheses. Do not invent gaps "
                "or claim that rewriting an already proved result is new mathematical progress. If no useful "
                "improvement is found, retain the valid certificate and say so explicitly.")
        decision=(self.records[-1].get('research_control',{}) if self.records else {})
        if self.config.benchmark_id == SCOPED_Q_ID:
            formal_results=state.get('milestone_checks',[])+[state['verification']]
            feedback['formal_repairs']=[{'target_id':item.get('benchmark_id',item.get('target_id')),
                                        **item['repair_feedback']} for item in formal_results if item.get('repair_feedback')]
            feedback['first_actionable_error']=next(iter(feedback['formal_repairs']),None)
            instruction+=' First address feedback.first_actionable_error and its exact goal. Use the supplied lemma signature when a product-nonnegativity step needs it. Prefer structured steps to control scope and indentation.'
            feedback['skeptic']=filtered_critique(state.get('critique'),state.get('scope_review',[]))
            feedback['scope_review']=state.get('scope_review',[])
            feedback['research_control']=decision
            if decision.get('action')=='change_strategy':
                instruction+=' Derive a fresh proof strategy from the fixed target. The prior prose is intentionally omitted to break repetition. Preserve checked milestones; address the named obligation with a concrete certificate or independently testable construction.'
        history = self.records[-3:] if self.config.benchmark_id in (HIDDEN_Q_ID,SCOPED_Q_ID) else self.records
        ledger = self.ledger
        if self.config.benchmark_id in (HIDDEN_Q_ID,SCOPED_Q_ID) and ledger:
            ledger = {**ledger, 'attempts': ledger['attempts'][-3:], 'gaps': ledger['gaps'][-20:]}
        proposal = self.call("Repair", Proposal, instruction +
            " Refer to prior gap_id values for claimed repairs. Explain each change, keep the "
            "original theorem target/assumptions, and explicitly list unresolved gaps. "
            "Use the actual Lean compiler diagnostics; a failed check does not refute the theorem. "
            "If the same certificate or blocker has recurred, change proof strategy rather than "
            "paraphrasing the explanation or repeating an unavailable lemma. You may submit separately "
            "checked supporting milestones from the packet while the main proof remains incomplete.",
            {"benchmark": self.benchmark, "proposal": None if decision.get('action')=='change_strategy' else state["proposal"], "feedback": feedback,
             "previous_proof_gaps": [gap for record in history for gap in record["proof_gaps"]],
             "proof_ledger": ledger, "verified_checkpoint": self.verified_checkpoint}, iteration)
        return {"iteration": iteration, "proposal": proposal, "critique": None}

    def route(self, state: ResearchState) -> str:
        if self.records and self.records[-1].get('research_control',{}).get('action') in ('stop','complete'):
            return END
        if self.config.stop_on_verified and is_verified_receipt(state["proposal"], state["verification"]):
            return END
        # Each multi-agent revision reserves one call for its skeptic. Every
        # repaired attempt is verified and recorded before the graph can stop.
        if state["iteration"] >= self.config.max_iterations:
            return END
        needed = (2 if self.config.mode == "multi" else 1) + bool(self.config.verifier_model)
        return "Repair" if self.model_calls + needed <= self.config.max_model_calls else END

    def graph(self):
        builder = StateGraph(ResearchState)
        for name, handler in (("CA", self.ca), ("SA", self.sa), ("VerifierAgent", self.verifier_agent), ("Verification", self.verification),
                              ("Record", self.record), ("Repair", self.repair)):
            builder.add_node(name, handler)
        builder.add_edge(START, "CA")
        target = "SA" if self.config.mode == "multi" else "VerifierAgent"
        if self.config.benchmark_id==SCOPED_Q_ID:
            builder.add_node('Precheck',self.precheck)
            builder.add_edge('CA','Precheck')
            builder.add_edge('Repair','Precheck')
            builder.add_conditional_edges('Precheck',self.after_precheck,{'Record':'Record','SA':'SA','VerifierAgent':'VerifierAgent'})
        else:
            builder.add_edge("CA", target)
            builder.add_edge("Repair", target)
        builder.add_edge("SA", "VerifierAgent")
        builder.add_edge("VerifierAgent", "Verification")
        builder.add_edge("Verification", "Record")
        builder.add_conditional_edges("Record", self.route, {"Repair": "Repair", END: END})
        return builder.compile()


def run_workflow(config: RunConfig, output_root: Path, backend: Any = None, *, memory_root: Path | None = None) -> tuple[Path, dict]:
    log = RunLog(Path(output_root), config.mode)
    run = ResearchRun(config, log, backend)
    if config.pipeline == "guided" and config.reuse_lemmas:
        from .lemma_memory import LemmaMemory, DEFAULT_MEMORY
        run.memory = LemmaMemory(memory_root if memory_root is not None else DEFAULT_MEMORY)
    manifest = {"schema_version": 2, "run_id": log.run_id, "created_at": utc_now(),
                "agent_evaluation_rubric": RUBRIC,
                **asdict(config), "max_model_calls": config.max_model_calls, "max_iterations": config.max_iterations,
                "benchmark": run.benchmark, "benchmark_sha256": digest(run.benchmark),
                "environment": _environment(),
                "budget_note": "Equal iteration limits" if config.budget_policy == "iterations" else "Equal model-call caps; actual tokens may differ",
                "seed_policy": "Seed labels paired trials; it is not sent to models and does not guarantee deterministic sampling.",
                "single_agent_policy": "Single researcher revises with Lean feedback, no separate skeptic.",
                "demo_warning": "Scripted demo is plumbing validation, not research evaluation." if config.backend == "demo" else None}
    write_json(log.path / "manifest.json", manifest)
    log.event("run_started", config=asdict(config), benchmark_sha256=manifest["benchmark_sha256"])
    status, stop_reason = "completed", "iteration_limit" if config.budget_policy == "iterations" else "model_call_budget_exhausted"
    error = None
    try:
        if run.benchmark["verification_contract"].get("status") == "ready" and not lean_status()["available"]:
            raise RuntimeError("Lean is required before starting this formal run: " + str(lean_status()["reason"]))
        if run.backend is None:
            run.backend = DemoBackend() if config.backend == "demo" else None
        if config.pipeline == "guided":
            from .guided import run_guided
            run_guided(run)
        else:
            run.graph().invoke({}, {"recursion_limit": config.max_model_calls * 6 + 10})
        if config.stop_on_verified and run.records and run.records[-1]["verification"].get("status") == "verified":
            stop_reason = "formal_target_verified"
        elif len(run.records) >= config.max_iterations:
            stop_reason = "iteration_limit"
        if run.guided_stop_reason:
            stop_reason = run.guided_stop_reason
    except Exception as exc:
        status, stop_reason = "failed", "stage_error"
        error = {"type": type(exc).__name__, "message": str(exc)}
        log.event("run_error", **error)
    return finalize_run(run, manifest, status, stop_reason, error)


def finalize_run(run, manifest, status, stop_reason, error):
    config, log = run.config, run.log
    run.evaluate_unfinished_calls()
    summary = {"schema_version": 2, "run_id": log.run_id, "mode": config.mode,
               "backend": config.backend, "model": config.model, "pair_id": config.pair_id,
               "role_models": {role: config.role_model(role) for role in ("CA", "SA", "VA", "FA")},
               "pipeline": config.pipeline, "reuse_lemmas": config.reuse_lemmas,
               "verifier_enabled": bool(config.verifier_model), "budget_policy": config.budget_policy, "rounds": config.rounds,
               "reasoning_effort": config.reasoning_effort,
               "stop_on_verified": config.stop_on_verified, "max_iterations": config.max_iterations,
               "has_verified_proof": run.verified_checkpoint is not None,
               "verified_iteration": run.verified_checkpoint["iteration"] if run.verified_checkpoint else None,
               "seed": config.seed, "max_model_calls": config.max_model_calls,
               "max_output_tokens": config.max_output_tokens, "max_simulator_calls": config.max_simulator_calls,
               "benchmark_id": config.benchmark_id, "benchmark_sha256": manifest["benchmark_sha256"],
               "status": status, "stop_reason": stop_reason, "error": error,
               "records": run.records, "proof_ledger": run.ledger, "trajectory": trajectory_metrics(run.records),
               "model_calls": run.model_calls, "simulator_calls": run.simulator_calls,
               "agent_evaluations": run.agent_evaluations, "agent_metrics": summarize_agents(run.agent_evaluations),
               "usage": run.usage, "elapsed_seconds": time.perf_counter()-run.started,
               "final_score": run.records[-1]["score"]["score"] if run.records else 0,
               "max_score": max((r["score"]["score"] for r in run.records), default=0)}
    summary["pipeline_metrics"] = {
        "author_attempts_reaching_lean": sum(bool(r.get("author_verification", r["verification"]).get("compiler")) for r in run.records),
        "final_attempts_reaching_lean": sum(bool(r["verification"].get("compiler")) for r in run.records),
        "final_verified_attempts": sum(r["verification"].get("status") == "verified" for r in run.records),
        "formalizer_calls": sum(c["stage"] == "FA" for c in run.calls),
        "skeptic_calls": sum(c["stage"] == "SA" for c in run.calls),
        "alternative_calls": sum(c["stage"] == "Alternative" for c in run.calls),
        "retrieved_supporting_lemmas": sorted({item["benchmark_id"] for r in run.records for item in r.get("supporting_lemmas", [])}),
        "interpretation": "Separate author, translation, and final-check outcomes. A verified certificate does not certify prose or establish causal credit.",
    }
    write_json(log.path / "summary.json", summary)
    (log.path / "report.md").write_text(render_report(manifest, run.records, summary), encoding="utf-8")
    log.event("run_finished", status=status, stop_reason=stop_reason, error=error)
    return log.path, summary


def resume_workflow(directory: Path, backend=None):
    """Continue a stopped classic run without resetting consumed iterations/calls."""
    directory = Path(directory)
    manifest = json.loads((directory/'manifest.json').read_text(encoding='utf-8'))
    config = RunConfig(**{key:manifest[key] for key in RunConfig.__dataclass_fields__ if key in manifest})
    if config.pipeline != 'classic': raise ValueError('Only classic workflow resumption is supported here.')
    events=[json.loads(line) for line in (directory/'events.jsonl').read_text(encoding='utf-8').splitlines()]
    records=[json.loads(line) for line in (directory/'iterations.jsonl').read_text(encoding='utf-8').splitlines()]
    if not records: raise ValueError('No completed state to resume.')
    log=RunLog.__new__(RunLog); log.path=directory; log.run_id=manifest['run_id']; log.sequence=max(e['sequence'] for e in events)
    run=ResearchRun(config,log,backend)
    if run.benchmark != manifest['benchmark']: raise ValueError('Frozen benchmark changed; cannot silently resume.')
    run.records=records; run.ledger=records[-1].get('ledger')
    run.agent_evaluations=[row for r in records for row in r.get('agent_evaluations',[])]
    run.simulator_calls=records[-1].get('simulator_calls',0)
    requests=[e for e in events if e['kind']=='model_request']
    responses={e['call_id']:e for e in events if e['kind']=='model_response'}
    previous_summary=json.loads((directory/'summary.json').read_text(encoding='utf-8'))
    run.model_calls=max(e['call_id'] for e in requests)
    consumed=max(e['iteration'] for e in requests)
    for request in requests:
        response=responses.get(request['call_id'])
        usage=(response or {}).get('response',{}).get('usage') or {}
        response_data=(response or {}).get('response',{})
        metadata=response_data.get('raw',{}).get('response_metadata',{})
        valid_response=(response_data.get('parsed') is not None and not response_data.get('parsing_error')
                        and metadata.get('finish_reason') not in ('length','max_tokens'))
        call={'call_id':request['call_id'],'stage':request['stage'],'iteration':request['iteration'],
              'model':request['model'],'input':request['messages'],'input_sha256':digest(request['messages']),
              'status':('completed' if valid_response else 'invalid_output') if response else 'provider_error',
              'output':response_data.get('parsed') if valid_response else None,
              'usage':usage,'elapsed_seconds':(response or {}).get('elapsed_seconds',0)}
        run.calls.append(call)
        for key in ('input_tokens','output_tokens','total_tokens'): run.usage[key]+=usage.get(key,0)
        if not usage: run.usage['metadata_missing_calls']+=1
    run.started=time.perf_counter()-previous_summary.get('elapsed_seconds',records[-1]['elapsed_seconds'])
    state=deepcopy(records[-1]); state['iteration']=consumed
    log.event('run_resumed',consumed_iterations=consumed,model_calls=run.model_calls,
              last_completed_iteration=records[-1]['iteration'],environment=_environment(),
              note='Interrupted reservations remain charged; frozen theorem and accumulated call/iteration limits are preserved.')
    status, reason, error='completed','iteration_limit',None
    try:
        while state['iteration'] < config.max_iterations:
            needed=(2 if config.mode=='multi' else 1)+bool(config.verifier_model)
            if run.model_calls+needed>config.max_model_calls:
                reason='model_call_budget_exhausted'; break
            state.update(run.repair(state))
            if config.benchmark_id==SCOPED_Q_ID:
                state.update(run.precheck(state))
                if run.after_precheck(state)=='Record':
                    run.record(state)
                    if run.records[-1].get('research_control',{}).get('action') in ('stop','complete'):
                        reason=run.guided_stop_reason or 'formal_target_verified'; break
                    continue
            if config.mode=='multi': state.update(run.sa(state))
            state.update(run.verifier_agent(state))
            state.update(run.verification(state))
            run.record(state)
            if run.records[-1].get('research_control',{}).get('action') in ('stop','complete'):
                reason=run.guided_stop_reason or 'formal_target_verified'; break
    except Exception as exc:
        status,reason,error='failed','stage_error',{'type':type(exc).__name__,'message':str(exc)}
        log.event('run_error',**error)
    return finalize_run(run,manifest,status,reason,error)
