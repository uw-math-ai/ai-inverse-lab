from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from workflow.benchmarks import load_benchmark
from workflow.q_agent_problem import HIDDEN_Q_ID, MILESTONES, observation_packet, MilestoneQProposal
from workflow.runtime import RunConfig, run_workflow, resume_workflow
from workflow.schemas import Proposal, Critique, VerificationAdvice
from workflow.verification import verify, is_verified_receipt


class QWorkflowTests(unittest.TestCase):
    def test_data_packet_withholds_hidden_truth_and_maps_horizon(self):
        data=observation_packet()
        self.assertEqual(set(data['q_observed']), {'1','2','3'})
        self.assertEqual(len(data['first_passage_recurrence']),17)
        self.assertEqual(data['times'][-1],17)
        for forbidden in ('kernel','config','killing_probabilities','augmented_transition','q'):
            self.assertNotIn(forbidden,data)

    def test_specialized_cap_keeps_existing_benchmark_limits(self):
        self.assertEqual(RunConfig(benchmark_id=HIDDEN_Q_ID, rounds=30, verifier_model='fixture').max_iterations,30)
        with self.assertRaises(ValueError): RunConfig(benchmark_id=HIDDEN_Q_ID,rounds=31)
        with self.assertRaises(ValueError): RunConfig(rounds=11)

    def test_all_component_targets_are_lean_checkable_and_packet_locked(self):
        for identifier in MILESTONES:
            p=load_benchmark(identifier)
            proof=p['intro_scaffold']+'\n'+('omega' if identifier=='q-forcing-horizon' else 'grind')
            submission={'claim':p['statement'],'assumptions':p['assumptions'],'certificate':{'kind':'lean4','target_id':identifier,'proof':proof}}
            result=verify(submission,p)
            self.assertTrue(is_verified_receipt(submission,result),result)
            forged=deepcopy(p); forged['verification_contract']['trusted_extra_identifiers'].append('unsafe')
            self.assertEqual(verify(submission,forged)['status'],'rejected')

    def test_three_roles_execute_and_feedback_reaches_repair(self):
        class Backend:
            def __init__(self): self.payloads=[]
            def invoke(self,stage,schema,messages):
                payload=json.loads(messages[1]['content']); self.payloads.append((stage,payload))
                if issubclass(schema, Proposal):
                    p=payload['benchmark']; component=load_benchmark('q-forced-moment-entry')
                    out={'claim':'Candidate reconstruction under explicit additional hypotheses', 'assumptions':p['assumptions'],
                         'proof':'A supporting row identity is checked; graph reconstruction remains an obligation.',
                         'milestone_attempts':[{'benchmark_id':component['id'],'proof':component['intro_scaffold']+'\ngrind'}],
                         'repairs':[], 'remaining_gaps':['Prove the graph induction and error bound.'], 'certificate':None,
                         'simulator_requests':[{'operation':'first_passage','graph':'paper8','q':[0.0]*8,'q_other':None,'T':3,'h':1.0,'observed':None}]}
                elif schema is Critique:
                    out={'assessment':'Check the missing induction.','target_preserved':True,'assumptions_preserved':True,
                         'gaps':[{'gap_id':'graph_induction','description':'The induction is not yet proved.','severity':'major','scope':'general_proof','suggested_repair':'State and establish the invariant.'}], 'simulator_requests':[]}
                elif schema is VerificationAdvice:
                    out={'assessment':'The row lemma is checkable; the whole result remains open.','predicted_status':'uncertain',
                         'diagnostic':'Partial lemma only.','suggested_next_step':'Prove the invariant.'}
                else: raise AssertionError(schema)
                return {'parsed':out,'parsing_error':None,'usage':{'input_tokens':1,'output_tokens':1,'total_tokens':2},'raw':{}}
        backend=Backend()
        with tempfile.TemporaryDirectory() as tmp:
            path,summary=run_workflow(RunConfig(mode='multi',backend='openai',model='fixture',verifier_model='fixture',
                    rounds=2,budget_policy='iterations',benchmark_id=HIDDEN_Q_ID,max_simulator_calls=2),Path(tmp),backend)
            _,resumed=resume_workflow(path,backend)
            self.assertEqual(resumed['model_calls'],6)
            self.assertEqual(len(resumed['records']),2)
        original=deepcopy(next(payload for stage,payload in backend.payloads if stage=='CA'))
        self.assertEqual(summary['status'],'completed',summary.get('error'))
        self.assertEqual([s for s,_ in backend.payloads],['CA','SA','VA','Repair','SA','VA'])
        repair=backend.payloads[3][1]
        self.assertTrue(repair['feedback']['simulator_results'])
        self.assertTrue(repair['feedback']['milestone_checks'])
        self.assertTrue(repair['feedback']['verification_advice'])
        self.assertTrue(repair['feedback']['skeptic'])
        self.assertEqual(summary['trajectory']['verified_milestones'],1)
        self.assertFalse(summary['has_verified_proof'])
        self.assertEqual(summary['model_calls'],6)

    def test_open_milestones_and_simulation_cannot_be_omitted(self):
        from pydantic import ValidationError
        out={'claim':'test','assumptions':[],'proof':'test','milestone_attempts':[],
             'repairs':[],'remaining_gaps':[],'certificate':None,'simulator_requests':[]}
        with self.assertRaises(ValidationError): MilestoneQProposal.model_validate(out)


if __name__=='__main__': unittest.main()
