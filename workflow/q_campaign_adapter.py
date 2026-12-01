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


class TaskProposal(Proposal):
    """Every research iteration must try the focused executable proof."""
    certificate: PlannedCertificate
    milestone_attempts: list[MilestoneAttempt] = Field(default_factory=list,max_length=0)
    simulator_requests: list[SimulatorRequest] = Field(default_factory=list,max_length=0)
    proof: str = Field(max_length=12000)


def target_catalog():
    return [{'id':MIDPOINT_ID,'title':'Previously checked midpoint bound','dependencies':[], 'is_main':False}]+[
        {'id':row['id'],'title':row['title'],'dependencies':row['dependency_ids'],'is_main':row['is_main']}
        for row in catalog()]


class ProofProvider:
    """Disk flags are untrusted. Cache only live receipts tied to current sources."""
    def __init__(self,frozen_contracts=None):
        self.cache={}; self.checks={}; self.failed_checks=set(); self.frozen_contracts=frozen_contracts

    def __call__(self, records):
        checks={}
        for target in target_catalog():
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
        return {'targets':target_catalog(),'checks':checks}


def contract_identity(packet):
    contract=packet['verification_contract']
    return {'target':contract['target'],'specification_sha256':digest(contract['specification']),
            'dependencies':list(packet.get('dependency_ids',[]))}


class DependencyRun(ResearchRun):
    def __init__(self,config,log,context,request,backend=None):
        super().__init__(config,log,backend)
        self.dependency_context=context; self.campaign_request=request

    def call(self,stage,schema,system,payload,iteration):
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
            if hasattr(backend,'client'):
                backend.client=backend.client.with_options(timeout=max(1,min(300,remaining)),max_retries=0)
        return super().call(stage,schema,system,payload,iteration)

    def check_proofs(self,state):
        result=verify(state['proposal'],self.benchmark,context=self.dependency_context)
        return {'proposal_sha256':digest(state['proposal']),'verification':result,'milestone_checks':[]}

    def sa(self,state):
        critique=self.call('SA',ScopedCritique,
            'Audit this exact supporting theorem and submitted proof using the actual Lean result. '
            'The goal is a registered dependency in a larger reconstruction proof. Do not demand the full '
            'graph theorem, noisy data or general non-peeling sets as prerequisites for a supporting lemma. '
            'Check any mismatch between narrative and formal statement; quote the disputed passage. '
            'Use scope_extension for optional extensions. Do not call a kernel-verified goal unproved merely '
            'because later nodes remain open. Keep criticism concise; no simulator requests in this proof campaign.',
            {'benchmark':self.benchmark,'proposal':state['proposal'],'proof_feedback':state['proof_precheck']},1)
        return {'critique':critique,'scope_review':scope_review(critique)}


def _prior(directory, request):
    root=directory.resolve()
    for attempt in reversed(request['previous_attempts']):
        if not attempt.get('run_dir'): continue
        path=Path(attempt['run_dir']).resolve()
        if not path.is_relative_to(root): continue
        try:
            summary=json.loads((path/'summary.json').read_text(encoding='utf-8'))
            if summary.get('records'): return summary['records'][-1]
        except (OSError,ValueError): continue
    return None


def completion_budget(config, request):
    base=config.get('max_output_tokens',16000)
    exhausted=any('output cap' in (a.get('summary') or '').lower() for a in request.get('previous_attempts',[]))
    return max(base,32000) if exhausted else base


def create_callbacks(config, campaign_dir, *, backend=None):
    directory=Path(campaign_dir).resolve()
    provider=ProofProvider(config.get('target_contracts'))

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
        run=DependencyRun(run_config,log,context,request,backend)
        manifest={'schema_version':2,'run_id':log.run_id,'created_at':utc_now(),**asdict(run_config),
                  'agent_evaluation_rubric':RUBRIC,'benchmark':packet,'benchmark_sha256':digest(packet),
                  'max_model_calls':3,'max_iterations':1,'environment':_environment(),
                  'campaign_id':directory.name,'campaign_iteration':request['iteration'],
                  'campaign_target_is_main':identifier==ASSEMBLY_ID,
                  'checked_dependencies':context.evidence if context else [],
                  'budget_note':'One reserved campaign iteration; at most three model calls. No SDK retries.'}
        write_json(log.path/'manifest.json',manifest)
        log.event('run_started',config=asdict(run_config),campaign_iteration=request['iteration'],
                  benchmark_sha256=manifest['benchmark_sha256'])
        previous=_prior(directory,request)
        prompt_packet=deepcopy(packet)
        if context:
            words=prompt_packet['verification_contract']['proof_language']['allowed_identifiers']
            prompt_packet['verification_contract']['proof_language']['allowed_identifiers']=sorted(set(words)|set(context.names))
        payload={'benchmark':prompt_packet,'campaign_iteration':request['iteration'],
                 'completion_token_cap':output_budget,
                 'attempt_history':[{'iteration':a['iteration'],'status':a['status'],'summary':a.get('summary','')[:1000]}
                                    for a in request['previous_attempts'][-3:]],
                 'strategy':request['strategy'],'checked_dependencies':context.public_lemmas() if context else [],
                 'focused_goal':goal_source(identifier) if identifier!=MIDPOINT_ID else packet['verification_contract']['specification'],
                 'previous_proposal':previous['proposal'] if previous and request['strategy']!='reset' else None,
                 'feedback':{'verification':previous['verification'],
                             'first_actionable_error':previous['verification'].get('repair_feedback'),
                             'skeptic':previous.get('critique'),'verification_advice':previous.get('verification_advice')} if previous else None}
        instructions=('Prove ONLY the supplied focused goal. This is one step toward the fixed hidden-q theorem. '
            'A complete Lean certificate for this exact target is required: if the proof is incomplete, submit '
            'your concrete tactic attempt and honestly list the remaining mathematical gap. Never use sorry or '
            'assume the desired conclusion. Do not submit only prose. Use verified dependency constants ONLY '
            'from checked_dependencies; their exact goal definitions occur in the specification. '
            'Use a raw tactic proof with steps=null for induction, cases or constructor branches; the structured '
            'renderer supports only straight-line steps and nested have blocks. For such straight-line proofs '
            'you may use structured steps with proof=null. Choose exactly one representation. '
            'Keep sibling tactics at equal indentation. Use the actual first failing Lean subgoal to repair '
            'the proof. Preserve the statement. No numerical requests or separate milestone attempts here. '
            'Keep prose brief; spend effort on a correct, complete certificate. '
            'If earlier output was truncated, use the failure history to produce a more direct proof and a complete response; do not repeat an unfinished analysis. '
            + ('Derive a fresh induction or algebraic strategy; repeating the previous proof failed.' if request['strategy']=='reset' else ''))
        state={}; error=None; status='completed'; reason='iteration_limit'
        try:
            proposal=run.call('Repair' if previous else 'CA',TaskProposal,instructions,payload,1)
            state={'iteration':1,'proposal':proposal,'critique':None}
            state.update(run.precheck(state))
            if run.after_precheck(state)!='Record':
                state.update(run.sa(state)); state.update(run.verifier_agent(state)); state.update(run.verification(state))
            run.record(state)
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
                'verification':result,'summary':result.get('summary') or (error or {}).get('message','No completed proof.')}

    return attempt,provider
