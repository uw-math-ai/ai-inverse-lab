"""Bounded graph-q conjecture search with exact finite-case checks, not formal proof certification."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
from uuid import uuid4
from typing import Literal, Annotated
from pydantic import Field

from .schemas import StructuredModel
from .backends import OpenAIBackend
from .records import write_json, utc_now
from .research_suite import frozen_problem
from .q_assessment import assess


class GraphCase(StructuredModel):
    purpose: str = Field(max_length=1000)
    vertices: int = Field(ge=2, le=6)
    edges: list[list[int]] = Field(max_length=15)
    edge_weight: str = Field(max_length=16)
    observed: list[int] = Field(min_length=1, max_length=5)
    q: list[str] = Field(min_length=2, max_length=6)
    q_other: list[str] = Field(min_length=2, max_length=6)
    horizon: int = Field(ge=1, le=12)


PRESETS = {
    'path2': (2, [[0,1]], [0]),
    'path4_endpoint': (4, [[0,1],[1,2],[2,3]], [0]),
    'star3_center': (3, [[0,1],[0,2]], [0]),
    'cycle4_pair': (4, [[0,1],[1,2],[2,3],[3,0]], [0,1]),
    'path4_alternating': (4, [[0,1],[1,2],[2,3]], [1,3]),
}


class GraphRecipe(StructuredModel):
    purpose: str = Field(max_length=1000)
    graph: Literal['path2','path4_endpoint','star3_center','cycle4_pair','path4_alternating']
    q_ticks: list[Annotated[int, Field(ge=0,le=8,strict=True)]] = Field(min_length=6,max_length=6)
    hidden_alternative_ticks: list[Annotated[int, Field(ge=0,le=8,strict=True)]] = Field(min_length=6,max_length=6)
    horizon: int = Field(ge=1,le=12)


def materialize(recipe):
    recipe = GraphRecipe.model_validate(recipe).model_dump()
    n, edges, B = PRESETS[recipe['graph']]
    # A fixed-denominator nonnegative parametrization guarantees admissibility.
    # Strictly validate ticks; never silently substitute for a rejected request.
    if any(type(t) is not int or not 0<=t<=8 for field in ('q_ticks','hidden_alternative_ticks') for t in recipe[field]):
        raise ValueError('Every tick must be an integer from 0 to 8.')
    capacity = [1-Fraction(sum(i in e for e in edges),8) for i in range(n)]
    q=[capacity[i]*recipe['q_ticks'][i]/8 for i in range(n)]
    other=[q[i] if i in B else capacity[i]*recipe['hidden_alternative_ticks'][i]/8 for i in range(n)]
    return {'purpose':recipe['purpose'],'vertices':n,'edges':edges,'edge_weight':'1/8','observed':B,
            'q':list(map(str,q)),'q_other':list(map(str,other)),'horizon':recipe['horizon']}


class ResearchProposal(StructuredModel):
    theorem: str = Field(max_length=7000)
    additional_hypotheses: list[str] = Field(max_length=12)
    proof_steps: list[str] = Field(max_length=18)
    recovery_algorithm: str = Field(max_length=6000)
    finite_horizon_statement: str = Field(max_length=3500)
    unresolved_obligations: list[str] = Field(max_length=12)
    revision_from_feedback: str = Field(max_length=2500)
    tests: list[GraphRecipe] = Field(min_length=1,max_length=1)


class ResearchReview(StructuredModel):
    assessment: str = Field(max_length=5000)
    strongest_supported_claim: str = Field(max_length=5000)
    blocking_gaps: list[str] = Field(max_length=12)
    observation_model_respected: bool
    proof_step_to_repair: str = Field(max_length=2500)
    proposed_next_action: str = Field(max_length=2500)
    verdict: str = Field(pattern='^(gap_found|plausible_argument|counterexample_found|needs_clarification)$')


def rational(value):
    x = Fraction(value)
    if abs(x.numerator) > 1000 or x.denominator > 1000:
        raise ValueError('Use small rational numbers with numerator and denominator at most 1000.')
    return x


def exact_case(case):
    c = GraphCase.model_validate(case).model_dump()
    n, B, H = c['vertices'], c['observed'], c['horizon']
    if len(set(B)) != len(B) or any(not 0 <= x < n for x in B) or len(B) == n:
        raise ValueError('B must be nonempty, proper and contain distinct valid vertices.')
    edges = set()
    for edge in c['edges']:
        if len(edge) != 2 or edge[0] == edge[1] or any(not 0 <= x < n for x in edge):
            raise ValueError('Invalid simple edge.')
        pair = tuple(sorted(edge))
        if pair in edges:
            raise ValueError('Duplicate edge.')
        edges.add(pair)
    seen = {0}
    for _ in range(n):
        seen |= {v for a,b in edges for u,v in ((a,b),(b,a)) if u in seen}
    if len(seen) != n:
        raise ValueError('Graph must be connected.')
    w = rational(c['edge_weight'])
    if w <= 0:
        raise ValueError('Weights must be positive.')
    degree = [sum(v in edge for edge in edges) for v in range(n)]
    qs = [[rational(x) for x in c[k]] for k in ('q', 'q_other')]
    if any(len(q) != n or any(x < 0 or x > 1-degree[i]*w for i,x in enumerate(q)) for q in qs):
        raise ValueError('Potential or row mass is inadmissible.')
    if any(qs[0][b] != qs[1][b] for b in B):
        raise ValueError('Compared potentials must agree on observed vertices.')
    def data(q):
        K = [[(1-degree[i]*w-q[i]) if i==j else w if tuple(sorted((i,j))) in edges else Fraction(0) for j in range(n)] for i in range(n)]
        def mul(v):
            return [sum(v[i]*K[i][j] for i in range(n)) for j in range(n)]
        arrivals, moments = {}, {}
        for x in B:
            v = [Fraction(i==x) for i in range(n)]
            values = [v]
            for _ in range(H): values.append(mul(values[-1]))
            for y in B:
                moments[x,y] = [v[y] for v in values]
                alive = v[:]; result = [Fraction(0)]
                for _ in range(H):
                    alive = mul(alive); result.append(alive[y]); alive[y] = Fraction(0)
                arrivals[x,y] = result
        renewal = all(moments[x,y][t] == sum(arrivals[x,y][k]*moments[y,y][t-k] for k in range(1,t+1))
                      for x in B for y in B for t in range(1,H+1))
        return arrivals, moments, renewal
    a, ma, ra = data(qs[0]); b, mb, rb = data(qs[1])
    differences = [(t,x,y,a[x,y][t],b[x,y][t]) for t in range(1,H+1) for x in B for y in B if a[x,y][t] != b[x,y][t]]
    return {'case': c, 'arithmetic': 'exact rational', 'equal_through_horizon': not differences,
            'execution_status': 'executed',
            'potentials_distinct': qs[0] != qs[1], 'first_difference': [str(x) for x in differences[0]] if differences else None,
            'renewal_checked_on_case': ra and rb,
            'first_passage_q': {f'{x},{y}': [str(z) for z in a[x,y][1:]] for x in B for y in B},
            'first_passage_q_other': {f'{x},{y}': [str(z) for z in b[x,y][1:]] for x in B for y in B},
            'boundary_moments_q': {f'{x},{y}': [str(z) for z in ma[x,y]] for x in B for y in B},
            'limits': 'Finite rational case only; equality does not prove all-time indistinguishability. Tests may have horizons outside a candidate theorem; check its hypotheses.'}


def execute_tests(requests, iteration):
    tests=[]
    for i,recipe in enumerate(requests):
        try:
            result=exact_case(materialize(recipe))
        except (ValueError,ZeroDivisionError) as e:
            result={'execution_status':'rejected','request':recipe,'error':str(e)}
        tests.append({'test_id':f'i{iteration}-model-{i+1}','origin':'model_recipe',**result})
    # An explicit independent control runs even if a model request is rejected.
    # It never counts as execution of that rejected request.
    controls = [
        {'purpose':'Control: hidden symmetry','vertices':3,'edges':[[0,1],[0,2]],'edge_weight':'1/4','observed':[0],'q':['0','1/4','1/2'],'q_other':['0','1/2','1/4'],'horizon':5},
        {'purpose':'Control: short-horizon ambiguity','vertices':2,'edges':[[0,1]],'edge_weight':'1/4','observed':[0],'q':['1/4','1/4'],'q_other':['1/4','1/2'],'horizon':1},
        {'purpose':'Control: detection at time three','vertices':2,'edges':[[0,1]],'edge_weight':'1/4','observed':[0],'q':['1/4','1/4'],'q_other':['1/4','1/2'],'horizon':3},
    ]
    tests.append({'test_id':f'i{iteration}-control','origin':'fixed_control',**exact_case(controls[(iteration-1)%3])})
    return tests


def report(path, state):
    records = state['records']
    executed=sum(t.get('execution_status')=='executed' for r in records for t in r['tests'])
    rejected=sum(t.get('execution_status')=='rejected' or 'error' in t for r in records for t in r['tests'])
    lines = ['# Potential-q research experiment', '', f"Status: {state['status']}. Iterations: {len(records)}/{state['max_iterations']}; model requests: {state['model_calls']}/60. Model: {state['model']}.", '',
             '**Evidence level:** live model-generated mathematics and exact rational finite-case checks. No graph theorem in this run is Lean-certified; model review is not independent proof certification. No novelty claim.', '',
             'Contract: known labelled weighted graph, known q on B, hidden q elsewhere; unconditional positive-time first-passage/return data for n=1,...,2T-1. Added sufficient hypotheses must be explicit.', '',
             '## Final proposed result', '']
    lines[2:2] = [f'**Actually executed graph tests: {executed}. Rejected requests: {rejected}.** Repeated controls are counted as executions, not distinct experiments. No exhaustive graph enumeration or formal graph proof was performed; all theorem proposals remain unverified.', '']
    if state.get('independent_audit'):
        lines[2:2] = ['## Independent audit — final agent claim is not certified', '', state['independent_audit'], '',
                      'Read the [independent mathematical audit](independent-audit.md) for counterexamples and a separately derived restricted recovery theorem.', '']
    if records:
        p, r = records[-1]['proposal'], records[-1]['review']
        lines += [p['theorem'], '', '### Additional hypotheses', ''] + ['- '+x for x in p['additional_hypotheses']]
        lines += ['', '### Proposed proof', ''] + [f'{i}. {x}' for i,x in enumerate(p['proof_steps'],1)]
        lines += ['', '### Recovery algorithm', '', p['recovery_algorithm'], '', '### Finite horizon', '', p['finite_horizon_statement'], '',
                  '### Unresolved obligations', ''] + ['- '+x for x in p['unresolved_obligations'] + r['blocking_gaps']]
        lines += ['', '### Model reviewer assessment', '', r['assessment'], '', '**Verdict:** '+r['verdict'], '']
    lines += ['## Iteration ledger', '', '| Iteration | Reviewer verdict | Executed tests | Rejected requests | Blocking gaps |', '| ---: | --- | ---: | ---: | ---: |']
    for r in records:
        lines.append(f"| {r['iteration']} | {r['review']['verdict']} | {sum(t.get('execution_status')=='executed' for t in r['tests'])} | {sum('error' in t for t in r['tests'])} | {len(r['review']['blocking_gaps'])} |")
    lines += ['', '## Representative iterations', '']
    for r in records:
        if r['iteration'] in (1,5,10,15,20,25,30) or r is records[-1]:
            lines += [f"### Iteration {r['iteration']}", '', r['proposal']['theorem'], '', '**Revision:** '+r['proposal']['revision_from_feedback'], '',
                      '**Reviewer:** '+r['review']['assessment'], '', '**Next action:** '+r['review']['proposed_next_action'], '']
    lines += ['## Exact test evidence', '']
    for r in records:
        for test in r['tests']:
            lines += [f"### Iteration {r['iteration']} test", '', '```json', json.dumps(test,indent=2), '```', '']
    lines += ['## Audit', '', '- [Full records](state.json)', '- [Original requests and responses](events.jsonl)', '- [Frozen problem contract](contract.json)']
    (path/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')


def run(iterations=30):
    if not 1 <= iterations <= 30: raise ValueError('Global cap is 30 iterations.')
    path = Path(__file__).parent/'runs'/('q-discovery-'+uuid4().hex[:12]); path.mkdir()
    contract = frozen_problem(2); write_json(path/'contract.json',contract)
    state = {'model':'gpt-4.1','max_iterations':iterations,'model_calls':0,'iterations_started':0,'status':'running','records':[], 'usage':{'input_tokens':0,'output_tokens':0}}
    backend = OpenAIBackend(state['model'],6000,2026)
    def save(): write_json(path/'state.json',state); report(path,state)
    def event(kind, **data):
        with (path/'events.jsonl').open('a',encoding='utf-8') as f: f.write(json.dumps({'time':utc_now(),'kind':kind,**data})+'\n')
    def call(role,schema,prompt,payload):
        if state['model_calls'] >= 60: raise RuntimeError('Model-call cap reached')
        state['model_calls']+=1; save()
        messages=[{'role':'system','content':prompt},{'role':'user','content':json.dumps(payload)}]
        event('request',role=role,call=state['model_calls'],messages=messages)
        result=backend.invoke(role,schema,messages)
        event('response',role=role,call=state['model_calls'],response=result)
        for key in state['usage']: state['usage'][key]+=(result.get('usage') or {}).get(key,0)
        if result.get('parsing_error'): raise ValueError('Invalid structured response')
        return schema.model_validate(result['parsed']).model_dump()
    print('Q RESEARCH RUN: '+str(path.resolve()),flush=True)
    try:
        for iteration in range(1,iterations+1):
            state['iterations_started']=iteration; save()
            stage = 'Find identifiability obstructions and candidate sufficient hypotheses' if iteration<=5 else 'Develop a precise constructive theorem and prove every step' if iteration<=15 else 'Audit finite horizon, explicit algorithm, conditioning and counterexamples' if iteration<=25 else 'Adversarial final audit; narrow any unsupported claim and state the strongest defensible theorem'
            history = state['records'][-2:]
            p=call('CA',ResearchProposal,
                'You are the mathematical conjecture/proof author. Work on the supplied hidden-q contract, not the affine benchmark. Propose explicit hypotheses and constructive proofs; do not assume observability or the desired uniqueness without providing a checkable sufficient graph condition. No claims of Lean verification or novelty. Treat model-review approval as fallible. Focus each revision on the reviewer\'s blocking step. Supply one small admissible rational graph test when useful; graph tests use a common edge weight and positive-time returns. Do not use numerical examples as a universal proof.',
                {'contract':contract,'iteration':iteration,'stage':stage,'previous':history,
                 'test_interface':{'presets':PRESETS,'instructions':'Choose one preset. Supply exactly six INTEGER ticks from 0 to 8 in each vector, never symbols. For vertex i, q_i=(1-degree(i)/8)*tick_i/8. Unused trailing entries are ignored. hidden_alternative_ticks changes hidden vertices ONLY; observed q is copied unchanged. Edge weights are 1/8. Horizon is the largest observed n, not T. Give a meaningful unequal hidden potential pair.',
                                   'example':{'purpose':'Test short-horizon ambiguity','graph':'path2','q_ticks':[0,2,0,0,0,0],'hidden_alternative_ticks':[0,4,0,0,0,0],'horizon':1}},
                 'evidence_rule':'No exhaustive enumeration or formal certification has run. Only execution_status=executed is test evidence; equal finite data is not all-time equality.'})
            tests=execute_tests(p['tests'],iteration)
            evidence={'executed_test_ids':[t['test_id'] for t in tests if t['execution_status']=='executed'],
                      'rejected_test_ids':[t['test_id'] for t in tests if t['execution_status']=='rejected'],
                      'theorem_status':'unverified','formal_graph_proof':False,'exhaustive_enumeration':False}
            event('test_execution',iteration=iteration,tests=tests,evidence=evidence)
            if evidence['rejected_test_ids']:
                event('invalid_model_test',iteration=iteration,instruction='Request rejected, not executed; fixed control is separate.')
            review=call('SA',ResearchReview,
                'Audit the proposed proof as a skeptical mathematician. Check renewal indexing for positive-time returns, absorption, labelled symmetries, finite-data sufficiency, constructive reconstruction and every division/conditioning assumption. Identify the first blocking step with a concrete repair. A proof claim is not a proof. Exact finite tests may refute a claim only if their hypotheses and horizon match. Do not mark a general theorem established just because examples pass. Do not invent citations. If the argument is plausible without an identified gap, say plausible_argument, not certified.',
                {'contract':contract,'proposal':p,'exact_tests':tests,'authoritative_evidence':evidence,
                 'instruction':'Reject any claim of certification or exhaustive enumeration: neither ran. Audit claims against the executed controls, especially short horizons and symmetric hidden vertices. Distinguish fixed controls from model-designed cases.',
                 'previous_review':history[-1]['review'] if history else None})
            state['records'].append({'iteration':iteration,'stage':stage,'proposal':p,'tests':tests,'review':review,'evidence':evidence})
            state['records'][-1]['q_assessment'] = assess(state['records'][-1], retrospective=False)
            save(); print(f"Iteration {iteration}/{iterations}: {review['verdict']}; gaps={len(review['blocking_gaps'])}; exact_tests={len(tests)}",flush=True)
        state['status']='completed'
    except Exception as e:
        state['status']='failed'; event('error',type=type(e).__name__); raise
    finally: save()
    return path


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--iterations',type=int,default=30)
    print(run(parser.parse_args().iterations))
