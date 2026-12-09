"""The original CA/SA/VA runtime applied to one authenticated DAG target at a time."""
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
import json

from pydantic import Field

from .agent_evaluation import RUBRIC
from .backends import live_backend
from .benchmarks import load_benchmark
from .q_obligations import ASSEMBLY_ID, MIDPOINT_ID, catalog, goal_source
from .q_scoped import PlannedCertificate, ScopedCritique, scope_review
from .q_dependency import CheckedDependencyContext, dependency_order
from .records import RunLog, digest, utc_now, write_json
from .runtime import ResearchRun, RunConfig, finalize_run, _environment
from .schemas import Proposal, MilestoneAttempt, SimulatorRequest
from .verification import verify, is_verified_receipt
from .q_proof_memory import history, repair_memory, revision, proof_interface, checkpoint, review_grounding
from .auto_close import CLOSER, auto_close


class TaskProposal(Proposal):
    """Every research iteration must try the focused executable proof."""
    certificate: PlannedCertificate
    milestone_attempts: list[MilestoneAttempt] = Field(default_factory=list,max_length=0)
    simulator_requests: list[SimulatorRequest] = Field(default_factory=list,max_length=0)
    proof: str = Field(max_length=12000)


class ProofCycleCritique(ScopedCritique):
    repair_certificate: PlannedCertificate | None = Field(default=None,
        description='Optional complete repaired proof of this same target. The host checks it in Lean; isolated snippets remain untested advice.')


def target_catalog(target_ids=None):
    if target_ids is not None:
        return [{'id': key, 'title': load_benchmark(key)['title'],
                 'dependencies': load_benchmark(key).get('dependency_ids', []),
                 'is_main': load_benchmark(key).get('is_main', False)} for key in target_ids]
    return [{'id':MIDPOINT_ID,'title':'Previously checked midpoint bound','dependencies':[], 'is_main':False}]+[
        {'id':row['id'],'title':row['title'],'dependencies':row['dependency_ids'],'is_main':row['is_main']}
        for row in catalog()]


class ProofProvider:
    """Disk flags are untrusted. Cache only live receipts tied to current sources."""
    def __init__(self,frozen_contracts=None,target_ids=None):
        self.cache={}; self.checks={}; self.failed_checks=set(); self.frozen_contracts=frozen_contracts
        self.target_ids=target_ids

    def __call__(self, records):
        checks={}
        for target in target_catalog(self.target_ids):
            key=target['id']; packet=load_benchmark(key)
            if self.frozen_contracts is not None and self.frozen_contracts.get(key)!=contract_identity(packet):
                raise ValueError('Frozen campaign theorem or dependencies changed: '+key)
            if any(dep not in checks for dep in target['dependencies']): continue
            context=CheckedDependencyContext(packet,checks) if target['dependencies'] else None
            candidates=[r for r in records if r.get('target_id')==key and isinstance(r.get('proposal'),dict)]
            for record in reversed(candidates):
                proposal=record['proposal']
                cache_key=digest({'packet':packet,'proposal':proposal,'context':context.seal if context else None})
                if cache_key in self.failed_checks: continue
                receipt=self.cache.get(cache_key)
                if receipt is None or not is_verified_receipt(proposal,receipt):
                    receipt=verify(proposal,packet,context=context)
                if is_verified_receipt(proposal,receipt):
                    self.cache[cache_key]=receipt
                    checks[key]={'proposal':deepcopy(proposal),'receipt':receipt}
                    break
                if receipt.get('status') in ('failed','rejected'): self.failed_checks.add(cache_key)
        self.checks=checks
        return {'targets':target_catalog(self.target_ids),'checks':checks}


def contract_identity(packet):
    contract=packet['verification_contract']
    return {'target':contract['target'],'specification_sha256':digest(contract['specification']),
            'dependencies':list(packet.get('dependency_ids',[]))}


class DependencyRun(ResearchRun):
    def __init__(self,config,log,context,request,backend=None,stage_config=None):
        super().__init__(config,log,backend)
        self.dependency_context=context; self.campaign_request=request
        self.stage_config=stage_config or {}

    def call(self,stage,schema,system,payload,iteration):
        if self.benchmark.get('prompt_specification'):
            payload = deepcopy(payload)
            if payload.get('benchmark'):
                payload['benchmark']['verification_contract']['specification'] = self.benchmark['prompt_specification']
            # Compiler source contains the foundation implementation. The agents
            # need definitions, exact signatures, their own proof and diagnostics.
            def prune(value):
                if isinstance(value, dict):
                    return {k: prune(v) for k,v in value.items() if k != 'source'}
                if isinstance(value, list): return [prune(v) for v in value]
                return value
            payload = prune(payload)
        deadline=datetime.fromisoformat(self.campaign_request['deadline'])
        remaining=(deadline-datetime.now(timezone.utc)).total_seconds()
        if remaining<=0: raise TimeoutError('Campaign deadline reached before model request.')
        limit=min(3,self.campaign_request.get('remaining_model_calls',3))
        if self.model_calls>=limit: raise RuntimeError('Campaign model-call budget exhausted.')
        if self.backend is None:
            model=self.config.role_model(stage)
            if model not in self.role_backends:
                self.role_backends[model]=live_backend(self.config.backend,model,self.config.max_output_tokens,
                                                      self.config.seed,self.config.reasoning_effort)
            backend=self.role_backends[model]
            if self.config.backend == 'openrouter':
                reviewer = stage in ('SA','VA')
                backend.max_output_tokens = (self.stage_config.get('review_max_output_tokens',self.config.max_output_tokens)
                                             if reviewer else self.config.max_output_tokens)
                backend.reasoning_effort = (self.stage_config.get('review_reasoning_effort',self.config.reasoning_effort)
                                            if reviewer else self.config.reasoning_effort)
            if hasattr(backend,'client'):
                backend.client=backend.client.with_options(timeout=max(1,min(300,remaining)),max_retries=0)
        return super().call(stage,schema,system,payload,iteration)

    def check_proofs(self,state):
        result=verify(state['proposal'],self.benchmark,context=self.dependency_context)
        if self.stage_config.get('auto_close_subgoals') and result.get('status')!='verified' and 'author_proposal' not in state:
            # Opt-in host closer (see auto_close.py). The agent's submission stays on record as
            # author_proposal; the closed version is credited only if Lean checks it as written.
            original,original_result=state['proposal'],result
            proposal,result,trail=auto_close(original,original_result,
                lambda candidate: verify(candidate,self.benchmark,context=self.dependency_context))
            if trail:
                write_json(self.log.path/'host-auto-close.json',{
                    'changed':proposal is not original,'final_status':result.get('status'),'trail':trail,
                    'closer':CLOSER,'note':'Host inserted only the closer above at the listed lines; every other line is the agent\'s.'})
                self.log.event('host_auto_close',changed=proposal is not original,final_status=result.get('status'),
                               checks=len(trail))
            if proposal is not original:
                state['author_proposal']=original; state['author_verification']=original_result
                state['proposal']=proposal
        return {'proposal_sha256':digest(state['proposal']),'verification':result,'milestone_checks':[]}

    def sa(self,state):
        critique=self.call('SA',ProofCycleCritique,
            'Audit this exact supporting theorem and submitted proof using the actual Lean result. '
            'The goal is a registered dependency in a larger reconstruction proof. Do not demand the full '
            'graph theorem, noisy data or general non-peeling sets as prerequisites for a supporting lemma. '
            'Check any mismatch between narrative and formal statement; quote the disputed passage. '
            'Inspect revision_evidence and prior review memory. Cite the exact proof step or compiler goal '
            'for each objection and suggest one actionable change. Separate compiler facts from your hypotheses. '
            'claim_excerpt must be a verbatim contiguous excerpt, without added headings or code fences. '
            'If recommending a formal repair, supply the complete repaired proof in repair_certificate for the same target '
            'so the host can check your suggestion; otherwise set it to null and label the suggestion untested. '
            'Do not recommend repeating the failed tactic without explaining what relevant context changes. '
            'Do not treat fewer diagnostics or changed prose as a proved repair. '
            'Use scope_extension for optional extensions. Do not call a kernel-verified goal unproved merely '
            'because later nodes remain open. Keep criticism concise; no simulator requests in this proof campaign.',
            {'benchmark':self.benchmark,'proposal':state['proposal'],'proof_feedback':state['proof_precheck'],
             'revision_evidence':state.get('revision_evidence'),
             'repair_memory':state.get('repair_memory')},1)
        repair = None
        if critique.get('repair_certificate'):
            candidate = deepcopy(state['proposal'])
            candidate['certificate'] = critique['repair_certificate']
            checked = verify(candidate, self.benchmark, context=self.dependency_context)
            write_json(self.log.path/'sa-repair-verification.json', checked)
            repair = {'certificate': candidate['certificate'],
                      'status': checked['status'], 'gaps': checked.get('gaps'),
                      'repair_feedback': checked.get('repair_feedback'),
                      'note': 'Separate check of reviewer-proposed repair. This does not change the CA proof or certify it.'}
        return {'critique':critique,'scope_review':scope_review(critique),
                'review_evidence':review_grounding(critique,state), 'review_repair_check':repair}

    def verifier_agent(self, state):
        # The VA receives both outcomes without confusing a repaired SA proposal
        # with the author's submitted proof. The authoritative CA receipt is unchanged.
        reviewed = {**state, 'proof_precheck': {**state['proof_precheck'],
                    'reviewer_repair': state.get('review_repair_check')}}
        return super().verifier_agent(reviewed)


def completion_budget(config, request):
    base=config.get('max_output_tokens',16000)
    exhausted=any('output cap' in (a.get('summary') or '').lower() for a in request.get('previous_attempts',[]))
    return max(base,32000) if exhausted else base


def create_callbacks(config, campaign_dir, *, backend=None):
    directory=Path(campaign_dir).resolve()
    provider=ProofProvider(config.get('target_contracts'),config.get('target_ids'))

    def attempt(request):
        provider(request['verified_certificates'])
        identifier=request['target_id']; packet=load_benchmark(identifier)
        context=CheckedDependencyContext(packet,provider.checks) if packet.get('dependency_ids') else None
        model=config.get('model','openai/gpt-5.1')
        output_budget=completion_budget(config,request)
        run_config=RunConfig(backend=config.get('backend','openrouter'),model=model,verifier_model=config.get('verifier_model',model),
            ca_model=config.get('ca_model',''),sa_model=config.get('sa_model',''),
            benchmark_id=identifier,rounds=1,budget_policy='iterations',pipeline='classic',
            max_output_tokens=output_budget,max_simulator_calls=0,
            reasoning_effort=config.get('reasoning_effort','medium'),stop_on_verified=True)
        log=RunLog(directory/'attempts','multi')
        run=DependencyRun(run_config,log,context,request,backend,stage_config=config)
        manifest={'schema_version':2,'run_id':log.run_id,'created_at':utc_now(),**asdict(run_config),
                  'agent_evaluation_rubric':RUBRIC,'benchmark':packet,'benchmark_sha256':digest(packet),
                  'max_model_calls':3,'max_iterations':1,'environment':_environment(),
                  'campaign_id':directory.name,'campaign_iteration':request['iteration'],
                  'campaign_target_is_main':packet.get('is_main',identifier==ASSEMBLY_ID),
                  'checked_dependencies':context.evidence if context else [],
                  'budget_note':'One reserved campaign iteration; at most three model calls. No SDK retries.'}
        write_json(log.path/'manifest.json',manifest)
        log.event('run_started',config=asdict(run_config),campaign_iteration=request['iteration'],
                  benchmark_sha256=manifest['benchmark_sha256'])
        retained=history(directory,request,packet)
        previous=retained[-1] if retained else None
        memory=repair_memory(retained)
        write_json(log.path/'repair-memory.json',memory)
        prompt_packet=deepcopy(packet)
        if context:
            words=prompt_packet['verification_contract']['proof_language']['allowed_identifiers']
            prompt_packet['verification_contract']['proof_language']['allowed_identifiers']=sorted(set(words)|set(context.names))
        payload={'benchmark':prompt_packet,'campaign_iteration':request['iteration'],
                 'completion_token_cap':output_budget,
                 'attempt_history':[{'iteration':a['iteration'],'status':a['status'],'summary':a.get('summary','')[:1000]}
                                    for a in request['previous_attempts'][-3:]],
                 'strategy':request['strategy'],'checked_dependencies':context.public_lemmas() if context else [],
                 'focused_goal':packet.get('formal_statement') or packet['verification_contract']['specification'],
                 'proof_interface':proof_interface(prompt_packet), 'repair_memory':memory,
                 'previous_proposal':previous['proposal'] if previous else None,
                 'feedback':{'verification':memory['latest']['verification'],
                             'first_actionable_error':(previous.get('verification') or {}).get('repair_feedback'),
                             'skeptic':previous.get('critique'), 'review_evidence':previous.get('review_evidence'),
                             'review_repair_check':previous.get('review_repair_check'),
                             'verification_advice':previous.get('verification_advice')} if previous else None}
        instructions=('Prove ONLY the supplied focused goal. This is one step toward the fixed hidden-q theorem. '
            'A complete Lean certificate for this exact target is required: if the proof is incomplete, submit '
            'your concrete tactic attempt and honestly list the remaining mathematical gap. Never use sorry or '
            'assume the desired conclusion. Do not submit only prose. Use verified dependency constants ONLY '
            'from checked_dependencies; their exact goal definitions occur in the specification. '
            'For an algorithm-recovery campaign, supplied_library gives independently checked foundational theorem signatures '
            'that you may also use. Their proofs and the reference solutions of your target are withheld. '
            'Use a raw tactic proof with steps=null for induction, cases or constructor branches; the structured '
            'renderer supports only straight-line steps and nested have blocks. For such straight-line proofs '
            'you may use structured steps with proof=null. Choose exactly one representation. '
            'Keep sibling tactics at equal indentation. Use the actual first failing Lean subgoal to repair '
            'the proof. Read repair_memory, including the previous proof and SA/VA feedback. '
            'Preserve working parts and state in repairs which gap_id or compiler diagnostic your change addresses. '
            'Compiler diagnostics take precedence over reviewer guesses. review_repair_check records whether a complete SA suggestion '
            'was actually checked; other suggested tactics remain untested advice. '
            'If the last attempt failed input validation, use proof_interface to correct its format before changing the mathematical argument. '
            'Do not resubmit an unchanged failed proof. A strategy reset still retains the previous proof and diagnostics. '
            'Preserve the statement. No numerical requests or separate milestone attempts here. '
            'Keep prose brief; spend effort on a correct, complete certificate. '
            'If earlier output was truncated, use the failure history to produce a more direct proof and a complete response; do not repeat an unfinished analysis. '
            + ('Derive a fresh induction or algebraic strategy; repeating the previous proof failed.' if request['strategy']=='reset' else ''))
        state={}; error=None; status='completed'; reason='iteration_limit'
        try:
            proposal=run.call('Repair' if previous else 'CA',TaskProposal,instructions,payload,1)
            state={'iteration':1,'proposal':proposal,'critique':None,
                   'repair_memory':memory,'revision_evidence':revision(previous,proposal)}
            write_json(log.path/'revision-evidence.json',state['revision_evidence'])
            checkpoint(log,packet,state,'author_submitted')
            state.update(run.precheck(state))
            checkpoint(log,packet,state,'lean_checked')
            if run.after_precheck(state)!='Record':
                state.update(run.sa(state))
                checkpoint(log,packet,state,'skeptic_reviewed')
                state.update(run.verifier_agent(state))
                checkpoint(log,packet,state,'verifier_reviewed')
                state.update(run.verification(state))
            run.record(state)
            checkpoint(log,packet,state,'recorded')
            if state['verification'].get('status')=='verified': reason='formal_target_verified'
        except Exception as exc:
            status='failed'; reason='stage_error'
            error={'type':type(exc).__name__,'message':str(exc)}
            log.event('run_error',**error)
        path,summary=finalize_run(run,manifest,status,reason,error)
        result=state.get('verification',{})
        certificate=None
        if state.get('proposal'):
            certificate={'target_id':identifier,'proposal':state['proposal'],'source_run':str(path),
                         'campaign_iteration':request['iteration']}
        provider_error=any(c['status']=='provider_error' for c in run.calls)
        outcome='provider_error' if provider_error else 'failed' if error else 'completed'
        print(f"Campaign iteration {request['iteration']}: {identifier}; Lean={result.get('status','not_reached')}; calls={run.model_calls}; {outcome}",flush=True)
        return {'status':outcome,'model_calls':run.model_calls,'run_dir':str(path),
                'roles':[c['stage'] for c in run.calls],'certificate':certificate,
                'repair_cycle':{'memory_supplied':previous is not None,
                                'revision':state.get('revision_evidence'),
                                'input_accepted':bool(result.get('source')),
                                'lean_executed':bool(result.get('compiler')),
                                'review_grounding':state.get('review_evidence')},
                'verification':result,'summary':(result.get('summary','')+' '+(error or {}).get('message','')).strip() or 'No completed proof.'}

    return attempt,provider
