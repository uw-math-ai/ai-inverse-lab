from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from workflow.q_scoped import SCOPED_Q_ID, controller, filtered_critique, scope_review
from workflow.benchmarks import load_benchmark
from workflow.verification import verify, _compile, lean_status
from workflow.runtime import RunConfig, run_workflow
from workflow.schemas import Proposal, Critique, VerificationAdvice


def gap(obligation='error_bound', description='The proof omits the midpoint error estimate.'):
    return {'gap_id':'g1','description':description,'severity':'fatal','scope':'general_proof',
            'suggested_repair':'Prove the estimate under the frozen assumptions.',
            'obligation_id':obligation,'claim_excerpt':'error estimate','scope_justification':'A conclusion of the fixed goal.'}


class ScopedTests(unittest.TestCase):
    def test_algebraic_repair_may_omit_a_probe_but_invalid_probes_still_fail(self):
        from workflow.q_scoped import ScopedQProposal
        from pydantic import ValidationError
        proposal={'claim':'Fixed graph target; local algebra only','assumptions':[],
                  'proof':'Unproved','repairs':[],'remaining_gaps':['Unproved'],
                  'certificate':None,'milestone_attempts':[],'focused_obligation':'error_bound',
                  'expected_check':'Submit the exact midpoint lemma','simulator_requests':[]}
        self.assertEqual(ScopedQProposal.model_validate(proposal).simulator_requests,[])
        proposal['simulator_requests']=[{'operation':'first_passage','graph':'paper8','q':[9.0]*8,
                                        'q_other':None,'T':9,'h':1.0,'observed':None}]
        with self.assertRaises(ValidationError): ScopedQProposal.model_validate(proposal)

    def test_midpoint_obligation_has_a_locked_executable_target(self):
        from workflow.q_scoped import MIDPOINT_ID
        self.assertIn(MIDPOINT_ID,load_benchmark(SCOPED_Q_ID)['milestone_ids'])
        packet=load_benchmark(MIDPOINT_ID)
        spec=packet['verification_contract']['specification']
        compiled=_compile(spec,lean_status()['executable'])
        self.assertEqual(compiled['return_code'],0,compiled['output'])
        proposal={'claim':packet['statement'],'assumptions':packet['assumptions'],
                  'certificate':{'kind':'lean4','target_id':MIDPOINT_ID,'proof':'rfl'}}
        result=verify(proposal,packet)
        self.assertEqual(result['status'],'failed',result)
        self.assertIn('compiler',result)

    def test_nonpeeling_extension_is_not_a_blocker(self):
        critic={'gaps':[gap('scope_extension','Must handle non-peeling B.'),{**gap(),'gap_id':'g2'}]}
        reviewed=scope_review(critic)
        self.assertEqual(reviewed[0]['disposition'],'extension_not_blocking')
        self.assertEqual([g['gap_id'] for g in filtered_critique(critic,reviewed)['gaps']],['g2'])
        self.assertEqual(len(critic['gaps']),2)

    def test_executable_full_target_is_locked_and_bad_proof_reaches_lean(self):
        packet=load_benchmark(SCOPED_Q_ID)
        self.assertEqual(packet['verification_contract']['status'],'ready')
        for name in ('firstHit','validForcing','estimate','squaredError','remainingBound'):
            self.assertIn('def '+name,packet['verification_contract']['specification'])
        candidate={'claim':packet['statement'],'assumptions':packet['assumptions'],
                   'certificate':{'kind':'lean4','target_id':SCOPED_Q_ID,'proof':'rfl'}}
        result=verify(candidate,packet)
        self.assertEqual(result['status'],'failed',result)
        self.assertIn('compiler',result)
        changed=deepcopy(packet); changed['verification_contract']['specification']='import Lean'
        self.assertEqual(verify(candidate,changed)['status'],'rejected')

    def test_lean_inverse_uses_only_truncated_boundary_input(self):
        source=load_benchmark(SCOPED_Q_ID)['verification_contract']['specification']
        source+='''
namespace Fixture
open MathAILab.HiddenQ
def w : Matrix 2 Rat := fun x y => if x = y then 0 else 1/4
def data : Nat → Matrix 2 Rat := fun n x y => if x.val = 0 ∧ y.val = 0 then
  match n with | 1 => 1/2 | 2 => 1/16 | 3 => 1/64 | _ => 999
  else 999
def known : Fin 2 → Rat := fun x => if x.val = 0 then 1/4 else 999
#eval estimate w [0] known data 2 [(0,1)] 1 == (1/2 : Rat)
#eval estimate w [0] known data 1 [(0,1)] 1 == (3/8 : Rat)
#eval firstHit (kernel w (fun x => if x.val = 0 then 1/4 else 1/2)) 3 0 0 == (1/64 : Rat)
#eval @decide (validForcing w [0] [(0,1)]) (by simp only [validForcing]; infer_instance)
def pathW : Matrix 3 Rat := fun x y =>
  if x.val+1 = y.val ∨ y.val+1 = x.val then 1/4 else 0
def pathData : Nat → Matrix 3 Rat := fun n x y => if x.val = 0 ∧ y.val = 0 then
  match n with | 1 => 1/2 | 2 => 1/16 | 3 => 3/128 | 4 => 13/1024 | 5 => 59/8192 | _ => 999
  else 999
def pathKnown : Fin 3 → Rat := fun x => if x.val = 0 then 1/4 else 999
#eval estimate pathW [0] pathKnown pathData 3 [(0,1),(1,2)] 2 == (1/2 : Rat)
#eval estimate pathW [0] pathKnown pathData 2 [(0,1),(1,2)] 1 == (1/8 : Rat)
#eval estimate pathW [0] pathKnown pathData 2 [(0,1),(1,2)] 2 == (3/8 : Rat)
end Fixture
'''
        result=_compile(source,lean_status()['executable'])
        self.assertEqual(result['return_code'],0,result['output'])
        values=[json.loads(line).get('data') for line in result['output'].splitlines()]
        self.assertEqual(values.count('true'),7,result['output'])

    def test_verified_component_resets_counter_only_once(self):
        history=[]
        for i in range(6):
            r={'proposal':{},'verification':{'status':'inconclusive'},
               'milestone_checks':[{'benchmark_id':'q-forcing-horizon','status':'verified'}]}
            r['research_control']=controller(history,r); history.append(r)
        self.assertEqual(history[0]['research_control']['iterations_without_verified_progress'],0)
        self.assertEqual(history[3]['research_control']['action'],'change_strategy')
        self.assertEqual(history[5]['research_control']['action'],'stop')

    def test_reworded_repeated_gaps_trigger_reset_then_stop(self):
        history=[]
        for i in range(1,6):
            r={'proposal':{'proof':f'Rewording {i}','focused_obligation':'error_bound'},
               'verification':{'status':'inconclusive'},'milestone_checks':[]}
            r['research_control']=controller(history,r); history.append(r)
        self.assertEqual(history[2]['research_control']['action'],'change_strategy')
        self.assertEqual(history[4]['research_control']['action'],'stop')

    def test_actual_workflow_stops_and_filters_repair_feedback(self):
        class Backend:
            def __init__(self): self.inputs=[]
            def invoke(self,stage,schema,messages):
                payload=json.loads(messages[1]['content']); self.inputs.append((stage,payload))
                if issubclass(schema,Proposal):
                    out={'claim':'Unproved frozen theorem','assumptions':payload['benchmark']['assumptions'],
                         'proof':'This gap remains.','remaining_gaps':['Error bound open.'],'repairs':[],
                         'certificate':None,'milestone_attempts':[],'focused_obligation':'error_bound',
                         'expected_check':'Prove the bound.','simulator_requests':[{'operation':'first_passage','graph':'paper8','q':[0.0]*8,'q_other':None,'T':1,'h':1.0,'observed':None}]}
                elif issubclass(schema,Critique):
                    out={'assessment':'Criticism','target_preserved':True,'assumptions_preserved':True,'simulator_requests':[],
                         'gaps':[gap('scope_extension','Must handle non-peeling B.'),{**gap(),'gap_id':'g2'}]}
                else:
                    out={'assessment':'Unproved','predicted_status':'uncertain','diagnostic':'Error bound open.','suggested_next_step':'Prove it.'}
                return {'parsed':out,'parsing_error':None,'usage':{'input_tokens':1,'output_tokens':1,'total_tokens':2},'raw':{}}
        backend=Backend()
        with tempfile.TemporaryDirectory() as tmp:
            _,s=run_workflow(RunConfig(benchmark_id=SCOPED_Q_ID,backend='openrouter',model='openai/fixture',verifier_model='openai/fixture',rounds=30,budget_policy='iterations',max_simulator_calls=5),Path(tmp),backend)
        self.assertEqual(s['status'],'completed',s['error'])
        self.assertEqual(len(s['records']),5)
        self.assertEqual(s['model_calls'],15)
        self.assertEqual(s['stop_reason'],'stagnation_no_verified_progress')
        repair=next(p for stage,p in backend.inputs if stage=='Repair')
        self.assertEqual([g['gap_id'] for g in repair['feedback']['skeptic']['gaps']],['g2'])
        reset=[p for stage,p in backend.inputs if stage=='Repair' and p['feedback']['research_control']['action']=='change_strategy'][0]
        self.assertIsNone(reset['proposal'])
