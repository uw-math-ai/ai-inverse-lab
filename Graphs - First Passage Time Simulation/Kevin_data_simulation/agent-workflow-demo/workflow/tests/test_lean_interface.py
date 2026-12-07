from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from workflow.benchmarks import load_benchmark
from workflow.lean_input import normalize_proof, strip_comments
from workflow.q_scoped import MIDPOINT_ID, SCOPED_Q_ID
from workflow.runtime import RunConfig, run_workflow
from workflow.schemas import Proposal, Critique
from workflow.verification import verify, is_verified_receipt


RAW = '''intro K fieldInstance leInstance ltInstance linearOrder lawfulLT orderedRing a b t hat htb
  -- Nonnegative factors; /- this is a line comment.
  have hta' : 0 ≤ t - a := by
    grind
  have hbt' : 0 ≤ b - t := by
    grind
  have hprod : 0 ≤ (b - t) * (t - a) := by
    grind
  have hdiff : ((b - a) / 2)^2 - (t - (a + b) / 2)^2 = (b - t) * (t - a) := by
    grind
  have hnonneg : 0 ≤ ((b - a) / 2)^2 - (t - (a + b) / 2)^2 := by
    simpa [hdiff] using hprod
  grind'''
FIXED = RAW.replace('  have hprod : 0 ≤ (b - t) * (t - a) := by\n    grind',
                    "  have hprod : 0 ≤ (b - t) * (t - a) := by\n    exact Lean.Grind.OrderedRing.mul_nonneg hbt' hta'")


def candidate(proof=RAW, steps=None):
    packet=load_benchmark(MIDPOINT_ID)
    return packet, {'claim':packet['statement'],'assumptions':packet['assumptions'],
                    'certificate':{'kind':'lean4','target_id':MIDPOINT_ID,'proof':proof,'steps':steps}}


def fixed_steps():
    body,_=normalize_proof(FIXED)
    return [{'tactic':line.strip().split(' ',1)[0],
             'arguments':line.strip().partition(' ')[2],
             'indent':(len(line)-len(line.lstrip()))//2}
            for line in body.splitlines() if line.strip()]


class InterfaceTests(unittest.TestCase):
    def test_failed_proof_reaches_exact_product_obligation(self):
        packet,proposal=candidate()
        result=verify(proposal,packet)
        self.assertEqual(result['status'],'failed',result)
        self.assertIn('compiler',result)
        feedback=result['repair_feedback']
        self.assertEqual(feedback['failing_step'],'grind')
        self.assertEqual(feedback['goal'],'0 ≤ (b - t) * (t - a)')
        self.assertEqual(feedback['suggested_lemmas'][0]['name'],'Lean.Grind.OrderedRing.mul_nonneg')
        self.assertEqual(result['proof_input']['rendered_proof'].splitlines()[feedback['proof_line']-1].strip(),'grind')
        self.assertEqual(proposal['certificate']['proof'],RAW)

    def test_explicit_core_lemma_repairs_text_and_structured_proof(self):
        for proof,steps in ((FIXED,None),(None,fixed_steps())):
            packet,proposal=candidate(proof,steps)
            result=verify(proposal,packet)
            self.assertTrue(is_verified_receipt(proposal,result),result)
            self.assertNotIn('sorryAx',result['axioms'])
        # Reversing the premise to a false nonnegative fact must not be accepted.
        packet,proposal=candidate(FIXED.replace("mul_nonneg hbt' hta'","mul_nonneg hat htb"))
        self.assertNotEqual(verify(proposal,packet)['status'],'verified')

    def test_nested_comments_and_command_boundaries_remain_safe(self):
        self.assertEqual(strip_comments('ab/- outer /- inner -/ end -/cd').replace(' ',''),'abcd')
        self.assertIn(' ',strip_comments('run_/- cut -/tac'))
        for proof in ('/- unclosed','-/','/- harmless -/\nrun_tac',
                      'intro run_tac\nrun_tac','/- hide /- nested -/ -/\nsorry',
                      'gr/- separator -/ind','exact Lean.logInfo',
                      "intro custom'\ncustom'", 'exact "unsafe -- string"'):
            packet,proposal=candidate(proof)
            with patch('workflow.verification._compile') as compiler:
                self.assertEqual(verify(proposal,packet)['status'],'rejected',proof)
                compiler.assert_not_called()

    def test_raw_uniform_indentation_and_outer_by_preserve_scope(self):
        packet,proposal=candidate('by\n'+ '\n'.join('  '+line for line in normalize_proof(FIXED)[0].splitlines()))
        self.assertEqual(verify(proposal,packet)['status'],'verified')
        packet,proposal=candidate('intro K f le lt order lawful ring a b t ha hb\nexact later\nhave later := ha')
        result=verify(proposal,packet)
        self.assertEqual(result['status'],'failed')
        self.assertIn('later',result['repair_feedback']['message'])

    def test_structured_input_cannot_inject_lines_or_unbound_blocks(self):
        for steps in ([{'tactic':'exact','arguments':'rfl\nimport Evil','indent':0}],
                      [{'tactic':'intro','arguments':'K inst','indent':0}, {'tactic':'exact','arguments':'rfl','indent':1}],
                      [{'tactic':'have','arguments':'h : True := by','indent':0}]):
            packet,proposal=candidate(None,steps)
            with patch('workflow.verification._compile') as compiler:
                self.assertEqual(verify(proposal,packet)['status'],'rejected')
                compiler.assert_not_called()
        packet,proposal=candidate('rfl',fixed_steps())
        self.assertEqual(verify(proposal,packet)['status'],'rejected')

    def test_precheck_defers_interface_reviews_then_supplies_checked_feedback(self):
        class Backend:
            def __init__(self): self.calls=[]
            def invoke(self,stage,schema,messages):
                payload=json.loads(messages[1]['content']); self.calls.append((stage,payload))
                if issubclass(schema,Proposal):
                    steps=([{'tactic':'intro','arguments':'K inst','indent':1}] if stage=='CA' else fixed_steps())
                    out={'claim':payload['benchmark']['statement'],'assumptions':payload['benchmark']['assumptions'],
                         'proof':'Only the supporting bound is attempted.','remaining_gaps':['Main theorem remains open.'],
                         'repairs':[],'certificate':None,'simulator_requests':[],
                         'milestone_attempts':[{'benchmark_id':MIDPOINT_ID,'proof':None,'steps':steps}],
                         'focused_obligation':'error_bound','expected_check':'Lean checks the midpoint lemma.'}
                elif issubclass(schema,Critique):
                    out={'assessment':'Only the component passed.','gaps':[],'target_preserved':True,
                         'assumptions_preserved':True,'simulator_requests':[]}
                else:
                    out={'assessment':'The component passed; main theorem open.','predicted_status':'not_verified',
                         'diagnostic':'Missing main certificate.','suggested_next_step':'Prove the propagation invariant.'}
                return {'parsed':out,'parsing_error':None,'usage':{'input_tokens':1,'output_tokens':1,'total_tokens':2},'raw':{}}
        backend=Backend()
        with tempfile.TemporaryDirectory() as tmp:
            _,summary=run_workflow(RunConfig(backend='openrouter',model='fixture',verifier_model='fixture',
                benchmark_id=SCOPED_Q_ID,rounds=2,budget_policy='iterations'),Path(tmp),backend)
        self.assertEqual(summary['status'],'completed',summary.get('error'))
        self.assertEqual([s for s,_ in backend.calls],['CA','Repair','SA','VA'])
        self.assertEqual(summary['records'][0]['review_routing']['action'],'repair_before_review')
        self.assertEqual(backend.calls[1][1]['feedback']['first_actionable_error']['category'],'submission')
        for stage,payload in backend.calls[2:]:
            self.assertEqual(payload['proof_feedback']['milestone_checks'][0]['status'],'verified')
        self.assertEqual(summary['trajectory']['verified_milestones'],1)
        self.assertTrue(summary['proof_ledger']['milestones'][MIDPOINT_ID]['proof'])
        self.assertFalse(summary['has_verified_proof'])

    def test_structured_main_certificate_keeps_checked_receipt_through_graph(self):
        from workflow.suite_references import REFERENCE_PROOFS
        identifier='bench-affine-injective'
        packet=load_benchmark(identifier)
        packet['scope_contract']={}
        steps=[{'tactic':line.partition(' ')[0],'arguments':line.partition(' ')[2],'indent':0}
               for line in REFERENCE_PROOFS[identifier].splitlines()]
        class Backend:
            fail_sa=False
            def invoke(self,stage,schema,messages):
                if stage=='SA' and self.fail_sa: raise RuntimeError('Synthetic reviewer outage')
                packet=json.loads(messages[1]['content'])['benchmark']
                if issubclass(schema,Proposal):
                    out={'claim':packet['statement'],'assumptions':packet['assumptions'],'proof':'Regression fixture.',
                         'remaining_gaps':[],'repairs':[],'simulator_requests':[], 'milestone_attempts':[],
                         'certificate':{'kind':'lean4','target_id':identifier,'proof':None,'steps':steps},
                         'focused_obligation':'lean_certificate','expected_check':'The fixed affine target passes.'}
                elif issubclass(schema,Critique):
                    out={'assessment':'Fixture','gaps':[],'target_preserved':True,'assumptions_preserved':True,'simulator_requests':[]}
                else:
                    out={'assessment':'Fixture','predicted_status':'verified','diagnostic':'See compiler.','suggested_next_step':'Retain proof.'}
                return {'parsed':out,'usage':{'input_tokens':1,'output_tokens':1,'total_tokens':2},'raw':{}}
        with tempfile.TemporaryDirectory() as tmp, patch('workflow.runtime.SCOPED_Q_ID',identifier), \
                patch('workflow.runtime.load_benchmark',return_value=packet), \
                patch('workflow.verification.load_benchmark',return_value=packet):
            path,summary=run_workflow(RunConfig(backend='openrouter',model='fixture',verifier_model='fixture',
                benchmark_id=identifier,rounds=1,pipeline='classic'),Path(tmp),Backend())
            self.assertEqual(summary['status'],'completed',summary.get('error'))
            self.assertTrue((path/'verified-proof.lean').is_file(),summary)
            failing=Backend(); failing.fail_sa=True
            failed_path,failed=run_workflow(RunConfig(backend='openrouter',model='fixture',verifier_model='fixture',
                benchmark_id=identifier,rounds=1,pipeline='classic'),Path(tmp),failing)
            self.assertEqual(failed['status'],'failed')
            self.assertTrue(failed['has_verified_proof'])
            self.assertTrue((failed_path/'verified-proof.lean').is_file())
        self.assertEqual(summary['status'],'completed',summary.get('error'))
        self.assertTrue(summary['has_verified_proof'])
        self.assertEqual(summary['final_score'],3)
        adviser=next(x for x in summary['agent_evaluations'] if x['role']=='VA')
        self.assertTrue(adviser['dimensions']['saw_checker_result'])
        self.assertIsNone(adviser['dimensions']['prediction_correct'])
