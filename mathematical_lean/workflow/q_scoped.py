"""Versioned zero-forcing research scope and evidence-based stagnation routing."""
from copy import deepcopy
from pathlib import Path
import re
from typing import Literal
from pydantic import Field, model_validator
from .q_agent_problem import packet, HIDDEN_Q_ID, CheckedQProposal, QSimulatorRequest
from .schemas import Critique, Gap, StructuredModel, LeanStep
from .proof_language import public_language

SCOPED_Q_ID = 'q-hidden-zero-forcing-v1'
MIDPOINT_ID = 'q-midpoint-squared-error'
Obligation = Literal['observations_to_moments','forcing_invariant','reconstruction','finite_horizon','error_bound','lean_certificate','scope_extension']

ORDER_LEMMAS = [{'name':'Lean.Grind.OrderedRing.mul_nonneg',
    'signature':'{a b : K} -> (0 <= a) -> (0 <= b) -> 0 <= a*b',
    'requirements':'Ring K, LE K, LT K, IsPartialOrder K, LawfulOrderLT K, OrderedRing K; implied by the midpoint goal instances.',
    'application':'Supply two existing proofs of nonnegativity, in factor order. Implicit a and b are inferred from those proofs.',
    'source':'Lean 4.35.0 core: Init/Grind/Ordered/Ring.lean, theorem mul_nonneg'}]


class PlannedProof(StructuredModel):
    proof: str | None = Field(default=None,min_length=1,max_length=16000)
    steps: list[LeanStep] | None = Field(default=None,min_length=1,max_length=200)

    @model_validator(mode='after')
    def one_representation(self):
        if (self.proof is None)==(self.steps is None):
            raise ValueError('Supply exactly one of proof or steps; set the other to null.')
        return self


class PlannedCertificate(PlannedProof):
    kind: Literal['lean4']
    target_id: str = Field(min_length=1,max_length=100)


class PlannedMilestone(PlannedProof):
    benchmark_id: str = Field(min_length=1,max_length=100)


class ScopedQProposal(CheckedQProposal):
    certificate: PlannedCertificate | None
    milestone_attempts: list[PlannedMilestone] = Field(default_factory=list,max_length=8)
    # Algebraic repairs need no numerical probe. Submitted probes stay fully typed.
    simulator_requests: list[QSimulatorRequest] = Field(max_length=1)
    focused_obligation: Literal['observations_to_moments','forcing_invariant','reconstruction','finite_horizon','error_bound','lean_certificate']
    expected_check: str = Field(min_length=1,max_length=2000)


class ScopedGap(Gap):
    obligation_id: Obligation
    claim_excerpt: str = Field(min_length=1,max_length=2000)
    scope_justification: str = Field(min_length=1,max_length=2000)


class ScopedCritique(Critique):
    gaps: list[ScopedGap] = Field(max_length=20)


def midpoint_packet():
    """Statement only: the next obligation identified by the live verifier."""
    language=public_language()
    language['allowed_identifiers']=sorted(set(language['allowed_identifiers']) | {x['name'] for x in ORDER_LEMMAS})
    return {'id':MIDPOINT_ID,'title':'Midpoint squared-error bound in an ordered field',
        'short_title':'Midpoint error bound','milestone_ids':[],
        'statement':'For a <= t <= b in an ordered field, prove (t-(a+b)/2)^2 <= ((b-a)/2)^2. This is the pointwise bound; summation and graph reconstruction remain separate obligations.',
        'assumptions':['Exactly the ordered-field and interval hypotheses in MidpointErrorGoal.'],
        'allowed_results':['Lean core ordered-field reasoning; no reference proof is supplied.'],
        'intro_scaffold':'intro K fieldInstance leInstance ltInstance linearOrder lawfulLT orderedRing a b t hat htb',
        'verification_contract':{'kind':'lean4','status':'ready','target_id':MIDPOINT_ID,
            'target_binding':'repository_owned','target':'MathAILab.MidpointErrorGoal',
            'specification':'import Lean\nnamespace MathAILab\ndef MidpointErrorGoal : Prop :=\n'
                '  ∀ (K : Type) [Lean.Grind.Field K] [LE K] [LT K]\n'
                '    [Std.IsLinearOrder K] [Std.LawfulOrderLT K] [Lean.Grind.OrderedRing K]\n'
                '    (a b t : K), a ≤ t → t ≤ b → (t-(a+b)/2)^2 ≤ ((b-a)/2)^2\nend MathAILab\n',
            'proof_language':language,'lemma_catalog':deepcopy(ORDER_LEMMAS),
            'trusted_extra_identifiers':[x['name'] for x in ORDER_LEMMAS],
            'instructions':'Submit a proof for the exact goal, using Lean core. It is a supporting lemma, not full hidden-q certification.'}}


def scoped_packet():
    base=deepcopy(packet(HIDDEN_Q_ID))
    source=Path(__file__).with_name('lean').joinpath('HiddenQTarget.lean').read_text(encoding='utf-8')
    source=source.replace('#check HiddenQRecoveryGoal','')
    definitions=re.findall(r'^(?:def|abbrev) (\w+)',source,re.M)
    allowed=['MathAILab.HiddenQ.'+name for name in definitions if name!='HiddenQRecoveryGoal']
    allowed += ['HiddenQ.'+name for name in definitions if name!='HiddenQRecoveryGoal']
    allowed += definitions + ['MathAILab.HiddenQRecoveryGoal','omega','unfold','induction','cases','subst','rename_i','Fin','List','Nat','Rat','List.mem_cons','List.mem_append','List.mem_range','List.mem_finRange','Nat.strongRecOn']
    allowed += [x['name'] for x in ORDER_LEMMAS]
    language=public_language(); language['allowed_identifiers']=sorted(set(language['allowed_identifiers']) | set(allowed))
    base.update(id=SCOPED_Q_ID,title='Hidden-q recovery: fixed zero-forcing theorem',short_title='Zero-forcing agent research',
        milestone_ids=base['milestone_ids']+[MIDPOINT_ID],milestone_catalog_version=2,
        statement='For a finite known symmetric admissible weighted graph over an ordered field, a supplied valid spanning zero-forcing sequence, exact positive-time first-hit data on B through 2T-1, and known q on B: prove correctness of the explicitly defined reconstruction on recovered vertices, the squared l2 midpoint error bound on unrecovered vertices, and exact full recovery when T exceeds the forcing-sequence length.',
        assumptions=['Exactly the graph, admissibility, zero-forcing, exact-data and horizon hypotheses of HiddenQRecoveryGoal. Do not add a full-recovery premise.',
                     'The formal statement uses arbitrary ordered fields and squared error; its real interpretation gives the Euclidean error bound. Probability masses are defined by the killed-kernel first-hit recurrence.'],
        scope_contract={'version':1,'included':['zero-forcing B','exact unconditional first-hit data','explicit finite-horizon reconstruction','squared error bound'],
                        'excluded':['all non-peeling B','arbitrary observation sets without zero forcing','measurement noise','novelty claims'],
                        'rule':'Judge the candidate only under the stated sufficient hypotheses. A demand to solve an excluded extension cannot block this theorem. A defect in the actual definitions or within-scope proof is still a valid objection.'},
        research_rules=['Every critique gap must name an obligation_id, quote a disputed passage, and explain why it violates this fixed theorem.',
                        'The prior live verifier identified the midpoint squared-error bound as the next concrete obligation. Its exact target is now listed as q-midpoint-squared-error; prioritize a checkable proof of it before repeating already checked arithmetic lemmas.',
                        'The full target is executable and currently unproved. Submit a Lean certificate for this exact target when possible. Supporting component proofs do not certify it.',
                        'Advance one obligation per revision. Explain the proposed mathematical change and expected checker evidence. Restating that a gap remains is not progress.',
                        'Maintain the observed-only data interface and the positive-time return convention. Use only admissible paper8 numerical requests as scoped examples.'],
        verification_contract={'kind':'lean4','status':'ready','target_id':SCOPED_Q_ID,'target_binding':'repository_owned',
            'target':'MathAILab.HiddenQRecoveryGoal','specification':source,
            'trusted_extra_identifiers':allowed,'trusted_extra_symbols':'∈∉⊆∪∩',
            'lemma_catalog':deepcopy(ORDER_LEMMAS),
            'proof_language':language,
            'instructions':'Prove HiddenQRecoveryGoal, not a component or example. A failed candidate must remain unverified. The specification is versioned and cannot be edited by agent output.'})
    return base


def scope_review(critique):
    result=[]
    for gap in critique.get('gaps',[]):
        text=(gap['description']+' '+gap['suggested_repair']).lower()
        extension = gap.get('obligation_id')=='scope_extension' or bool(re.search(
            r'(?:must|need|require|handle|cover|no constructive algorithm|no .*proof).{0,100}(?:non[- ]peeling|arbitrary observation sets|without zero.forcing|noisy data)',text))
        result.append({'gap_id':gap['gap_id'],'obligation_id':gap.get('obligation_id'),
                       'disposition':'extension_not_blocking' if extension else 'in_scope_unconfirmed',
                       'reason':'Outside the fixed zero-forcing exact-data branch; retained for review, not a prerequisite.' if extension else 'Within the branch; mathematical validity still requires checking.'})
    return result


def filtered_critique(critique, review):
    if not critique: return critique
    out=deepcopy(critique)
    excluded={r['gap_id'] for r in review if r['disposition']=='extension_not_blocking'}
    out['gaps']=[g for g in out['gaps'] if g['gap_id'] not in excluded]
    return out


def controller(records, current):
    history=records+[current]
    if current['verification'].get('status')=='verified':
        return {'action':'complete','reason':'Full target verified.'}
    # Never reward rewording, claimed repairs, or repeated checks of old lemmas.
    last_progress=0; seen=set(); reached=False
    for i,r in enumerate(history):
        verified={m['benchmark_id'] for m in r.get('milestone_checks',[]) if m['status']=='verified'}
        first_compiler=bool(r['verification'].get('compiler')) and not reached
        if verified-seen or first_compiler: last_progress=i+1
        seen |= verified; reached |= bool(r['verification'].get('compiler'))
    stale=len(history)-last_progress
    switches=[i for i,r in enumerate(history[:-1]) if r.get('research_control',{}).get('action')=='change_strategy' and i>=last_progress]
    if switches and len(history)-1-switches[-1]>=2:
        action='stop'
    elif stale>=3 and not switches:
        action='change_strategy'
    else: action='repair'
    return {'action':action,'iterations_without_verified_progress':stale,
            'reason':'No new verified result or first compiler entry; prose changes are not progress.',
            'focus':current.get('proposal',{}).get('focused_obligation','forcing_invariant'),
            'next_step':'Change the mathematical construction and submit a checkable obligation.' if action=='change_strategy' else
                        'Stopped after two attempts following a strategy reset; preserve checkpoint and reassess the unresolved obligation.' if action=='stop' else 'Work on the scoped unresolved obligation.'}
