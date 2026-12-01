"""The actual hidden-q question, as a packet for the existing CA/SA/VA loop."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path
from typing import Annotated, Literal
from pydantic import Field

from .proof_language import public_language
from .research_suite import frozen_problem
from .schemas import Proposal, SimulatorRequest, MilestoneAttempt

HIDDEN_Q_ID = 'q-hidden-potential-research'

QValue = Annotated[float, Field(ge=0, le=0.25)]


class QSimulatorRequest(SimulatorRequest):
    graph: Literal['paper8']
    q: list[QValue] = Field(min_length=8, max_length=8)
    q_other: list[QValue] | None = Field(min_length=8, max_length=8)
    T: int = Field(ge=1, le=17)
    h: Literal[1.0]
    observed: None


class CheckedQProposal(Proposal):
    simulator_requests: list[QSimulatorRequest] = Field(min_length=1, max_length=1)


class QMilestoneAttempt(MilestoneAttempt):
    benchmark_id: Literal['q-boundary-third-moment','q-forced-moment-entry','q-forcing-horizon']


class MilestoneQProposal(CheckedQProposal):
    milestone_attempts: list[QMilestoneAttempt] = Field(min_length=1, max_length=3)
MILESTONES = {
    'q-boundary-third-moment': (
        'Third occupancy moment from positive-time first-passage data',
        'Given the first three renewal identities, derive the third occupancy moment from the supplied first-passage data. This is the algebraic renewal step, not the probabilistic derivation.',
        '∀ (K : Type) [Lean.Grind.Field K] (f1 f2 f3 g1 g2 p1 p2 p3 : K), p1 = g1 → p2 = g2 + g1*p1 → p3 = f3 + f2*p1 + f1*p2 → p3 = f3 + f2*g1 + f1*(g2+g1*g1)',
        'intro K inst f1 f2 f3 g1 g2 p1 p2 p3 h1 h2 h3'),
    'q-forced-moment-entry': (
        'Moment entry at a uniquely adjacent hidden vertex',
        'For a nonzero known edge weight a, isolate a hidden moment m from the row equation p=s+a*m, where s is the known-neighbor sum. The graph-support premise producing this equation must still be justified.',
        '∀ (K : Type) [Lean.Grind.Field K] (a p s m : K), a ≠ 0 → p = s + a*m → (p-s)/a = m',
        'intro K inst a p s m ha hrow'),
    'q-forcing-horizon': (
        'Finite observation horizon for sequential forcing',
        'With m hidden vertices and T at least m+1, every forcing step k<m has at least three moments available after consuming two moments per step. This proves the index budget only, not the propagation theorem.',
        '∀ (m T k : Nat), m+1 ≤ T → k < m → 3 ≤ 2*T-1-2*k',
        'intro m T k hT hk'),
}


@lru_cache(maxsize=1)
def observation_packet():
    path = Path(__file__).resolve().parent.parent/'forwardSimulation/default-run.json'
    raw = path.read_bytes(); data = json.loads(raw)
    graph, config = data['graph'], data['config']
    B = data['observed']
    if config['dt'] != 1 or any(x != 1 for x in graph['mu']):
        raise ValueError('The supplied data must use the contract\'s h=1 and unit masses.')
    return {'source':'forwardSimulation/default-run.json','sha256':hashlib.sha256(raw).hexdigest(),
            'graph':graph, 'observed':B, 'q_observed':{str(x):config['q'][x] for x in B},
            'times':data['times'], 'first_passage_recurrence':data['r_exact'],
            'first_passage_empirical':data['r_empirical'], 'trials':config['N'],
            'time_mapping':'Saved simulator T=17 means maximum step 17, corresponding to problem T=9 (2T-1=17).',
            'evidence':'r_exact is a recurrence evaluated in floating point; empirical data are Monte Carlo estimates. Neither is a universal proof.',
            'withheld':['hidden ground-truth q','full kernel','augmented transition matrix','killing probabilities'],
            'scope':'This is one supplied dataset. A general theorem must state sufficient conditions on B and an explicit finite-T guarantee.'}


def packet(identifier):
    if identifier in MILESTONES:
        title, statement, goal, intro = MILESTONES[identifier]
        language=public_language()
        language['allowed_identifiers']=sorted(set(language['allowed_identifiers']) | {'omega'})
        return {'id':identifier,'title':title,'short_title':title,'statement':statement,
                'assumptions':['Exactly the quantified hypotheses in the Lean statement.'], 'milestone_ids':[],
                'intro_scaffold':intro,'allowed_results':['Lean core field and natural-number reasoning.'],
                'verification_contract':{'kind':'lean4','status':'ready','target_id':identifier,
                    'target_binding':'repository_owned','target':'MathAILab.HiddenQMilestone',
                    'specification':'import Lean\nnamespace MathAILab\ndef HiddenQMilestone : Prop :=\n  '+goal+'\nend MathAILab\n',
                    'proof_language':language,'trusted_extra_identifiers':['omega'],
                    'instructions':'Submit a tactic body for this exact goal. Use the intro scaffold. grind and omega are permitted. No reference proof is provided.'}}
    if identifier != HIDDEN_Q_ID: raise ValueError(identifier)
    contract=frozen_problem(2)
    return {'id':identifier,'title':'Hidden-q recovery research · CA / SA / verification agent','short_title':'Hidden-q agent research',
            'statement':contract['question'], 'assumptions':contract['known']+[contract['unknown']],
            'definitions':{'kernel':contract['kernel'],'observations':contract['observations'],'stability':contract['stability']},
            'source':{'title':'actual.md and GraphRandomWalkWithAbsorption.pdf, Section 2'},
            'observation_data':observation_packet(), 'milestone_ids':list(MILESTONES),
            'allowed_results':['Elementary finite matrix algebra, Markov property, finite path decompositions; justify applications and indexing.',
                               'Prior supplied partial milestones are components, never certification of hidden-q recovery.'],
            'research_rules':[
                'The CA develops a candidate theorem, explicit sufficient conditions on B, a constructive algorithm and an error bound. Hypotheses may be proposed but must be labelled as additional sufficient conditions.',
                'The SA challenges specific proof steps and requests meaningful numerical tests. The verification agent independently audits the argument and milestones. Software executes requests and checks submitted milestone proofs.',
                'Use the original full problem, not merely recovery of already supplied q on B. Do not copy a previously written assistant recovery proof; it is not supplied.',
                'Each repair must respond to stable gap IDs and actual tool results; retain verified milestones but do not claim unconfirmed gaps are closed.',
                'Full theorem formalization is pending. certificate must be null for the full question; milestone_attempts can submit proofs for the listed component statements.',
                'Propose at most one simulator request per role per iteration. Prefer paper8 at fixed h=1. Its degree capacities are [0.5,0.25,0.25,0.5,0.5,0.25,0.25,0.5]. Use numeric vectors, never symbolic q(x). Compared potentials must agree on the observed vertices.',
                'paper9 uses non-unit vertex masses and is outside the present frozen contract. path3 at h=1 is inadmissible. Do not silently substitute another time step or normalization.',
                'No exhaustive enumeration or general theorem certification follows from model agreement or finite tests.'],
            'verification_contract':{'kind':'lean4','status':'formalization_pending','target_id':None,'target_binding':'repository_owned',
                'instructions':'Full hidden-q recovery and stability are not yet formalized. Submit certificate=null; separately prove the listed milestones.'}}
