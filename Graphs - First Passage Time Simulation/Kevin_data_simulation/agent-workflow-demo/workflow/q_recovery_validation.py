"""Run 30 actual inverse reconstructions and compile the associated Lean lemmas."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import re
from uuid import uuid4

from .q_zero_forcing import recover, first_passage
from .records import utc_now, write_json
from .verification import _compile, lean_status, STANDARD_AXIOMS


FAMILIES = [
    ('path6',6,[(i,i+1) for i in range(5)],[0],6),
    ('cycle6',6,[(i,(i+1)%6) for i in range(6)],[0,1],5),
    ('ladder6',6,[(0,1),(1,2),(3,4),(4,5),(0,3),(1,4),(2,5)],[0,3],5),
    ('star5',5,[(0,i) for i in range(1,5)],[1,2,3],3),
    ('complete5',5,[(i,j) for i in range(5) for j in range(i+1,5)],[0,1,2,3],2),
    ('weighted_path5',5,[(i,i+1) for i in range(4)],[0],5),
    ('branch_tree6',6,[(0,1),(1,2),(1,3),(3,4),(3,5)],[0,2,4],4),
]


def serial(value):
    if isinstance(value,F): return str(value)
    if isinstance(value,dict): return {str(k):serial(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)): return [serial(x) for x in value]
    return value


def run():
    root=Path(__file__).parent
    destination=root/'runs'/('q-recovery-'+uuid4().hex[:12]); destination.mkdir()
    source=(root/'lean/ZeroForcingRecovery.lean').read_text(encoding='utf-8')
    compiler=lean_status()
    if not compiler['available']: raise RuntimeError(compiler['reason'])
    compiled=_compile(source,compiler['executable'])
    audits=[]
    for line in compiled['output'].splitlines():
        message=json.loads(line)
        match=re.search(r"'([^']+)' depends on axioms: \[([^\]]*)\]",message.get('data',''))
        if match:
            axioms=[x.strip() for x in match[2].split(',') if x.strip()]
            audits.append({'theorem':match[1],'axioms':axioms,'passed':not(set(axioms)-STANDARD_AXIOMS)})
    verified=compiled['return_code']==0 and not compiled['timed_out'] and not compiled['output_truncated'] and len(audits)==7 and all(a['passed'] for a in audits)
    write_json(destination/'lean-verification.json',{'verified':verified,'scope':'Seven named component lemmas, not the full probabilistic inverse theorem.', 'source_sha256':hashlib.sha256(source.encode()).hexdigest(),'compiler':compiled,'audits':audits})
    (destination/'proof.lean').write_text(source,encoding='utf-8')
    (destination/'theorem.md').write_text((root/'q_recovery_theorem.md').read_text(encoding='utf-8'),encoding='utf-8')
    if not verified: raise RuntimeError('Lean component verification failed; inspect saved log.')
    created=utc_now()
    manifest={'run_id':destination.name,'created_at':created,'pipeline':'q_recovery','mode':'reconstruction','backend':'local','model':'Exact rational solver + Lean',
              'benchmark':{'id':'zero-forcing-hidden-q','title':'Constructive hidden-q recovery with finite-horizon bound'},
              'source_hashes':{name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in ('q_zero_forcing.py','q_recovery_validation.py')}}
    write_json(destination/'manifest.json',manifest)
    records=[]
    for family_index,(name,n,edges,B,maxT) in enumerate(FAMILIES):
        W=[[F(0) for _ in range(n)] for _ in range(n)]
        for index,(x,y) in enumerate(edges):
            W[x][y]=W[y][x]=F(index+1,40) if name=='weighted_path5' else F(1,2*n)
        q=[(1-sum(W[x]))*F((x+2*family_index)%9,8) for x in range(n)]
        for T in range(1,maxT+1):
            data=first_passage(W,q,B,2*T-1)
            # The inverse call receives observed q only, never the hidden truth.
            answer=recover(W,B,{x:q[x] for x in B},data,T)
            error=sum((answer['estimate'][x]-q[x])**2 for x in range(n) if x not in B)
            known_correct=all(answer['estimate'][x]==q[x] for x in answer['recovered_vertices'])
            passed=known_correct and error<=answer['squared_l2_error_bound'] and len(answer['unrecovered_vertices'])==max(n-len(B)-(T-1),0)
            record={'iteration':len(records)+1,'family':name,'T':T,'observation_horizon':2*T-1,'passed':passed,
                    'input':serial({'weights':W,'observed':B,'q_observed':{x:q[x] for x in B},'first_passage':data}),
                    'reconstruction':serial(answer),'evaluation_only_ground_truth':serial(q),
                    'squared_error':str(error),'squared_error_bound':str(answer['squared_l2_error_bound'])}
            records.append(record)
            if not passed: raise AssertionError(record)
    assert len(records)==30
    summary={**manifest,'status':'completed','records':records,'model_calls':0,'max_model_calls':0,
             'test_counts':{'executed':30,'passed':sum(r['passed'] for r in records)},
             'formal_components_verified':7,'full_graph_theorem_formalized':False,
             'evidence_scope':'Actual inverse recovery and squared-error checks, with Lean component proofs; not an agent-discovery campaign.'}
    write_json(destination/'summary.json',summary)
    lines=['# Constructive hidden-q recovery: validation results','',
           '**30/30 actual reconstructions passed. Seven named Lean component lemmas compiled and passed their axiom audits.**','',
           'This run follows the problem in actual.md and the supplied PDF. It is implementation and validation of a stated sufficient theorem, not 30 model conjectures. There were no paid model requests. Ground-truth hidden q was available only to the forward generator and evaluator, never to the inverse function.','',
           '## Result','',
           'For a zero-forcing observed set B and m hidden vertices, exact data through time 2T−1 recover min(T−1,m) hidden coordinates using a fixed forcing sequence. All hidden q are recovered once T≥m+1. Remaining coordinates are estimated by half their admissible capacity. The squared Euclidean error is bounded by one quarter of the sum of squared capacities at unrecovered vertices.','',
           'See [the theorem and proof](../../q_recovery_theorem.md) for precise hypotheses, recurrence and limitations.','',
           '| Case | Graph | T | Times supplied | Hidden remaining | Actual squared error | Bound | Result |',
           '| ---: | --- | ---: | ---: | ---: | --- | --- | --- |']
    for r in records:
        lines.append(f"| {r['iteration']} | {r['family']} | {r['T']} | 1–{r['observation_horizon']} | {len(r['reconstruction']['unrecovered_vertices'])} | {r['squared_error']} | {r['squared_error_bound']} | passed |")
    lines += ['','## Formal verification scope','',
              'Lean verifies renewal-recursion uniqueness, the forced-row decomposition from finite matrix recurrence and zero outside coefficients, cross-moment and diagonal recovery identities, potential extraction, and horizon arithmetic. The probabilistic first-hitting decomposition, symmetry of matrix powers, full propagation invariant, and real Euclidean error bound are proved in the accompanying mathematical note but are not yet all formalized in Lean. No full-theorem Lean score is assigned.','',
              '- [Exact inputs, reconstructions, traces and separate evaluation truth](summary.json)',
              '- [Standalone Lean proof source](proof.lean)', '- [Compiler output and per-lemma axiom audits](lean-verification.json)']
    (destination/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(destination.resolve())
    print('30/30 reconstruction/error-bound cases passed; 7/7 Lean component audits passed.')
    return destination


if __name__=='__main__': run()
