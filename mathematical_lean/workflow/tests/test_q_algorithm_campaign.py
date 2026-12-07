import unittest
import json
import tempfile
from pathlib import Path
from datetime import datetime, timedelta, timezone
from workflow.q_algorithm_campaign import IDS, packet, supplied_library
from workflow.q_campaign import _validate_graph
from workflow.q_campaign_adapter import target_catalog, ProofProvider, DependencyRun, TaskProposal
from workflow.tests.test_q_campaign_adapter import FakeBackend
from workflow.q_obligations import specification_source
from workflow.runtime import RunConfig
from workflow.records import RunLog


class AlgorithmCampaignTests(unittest.TestCase):
    def test_exact_main_and_no_reference_solution_in_foundation(self):
        p = packet('q-algorithm-main')
        self.assertEqual(p['verification_contract']['target'], 'MathAILab.HiddenQRecoveryGoal')
        self.assertTrue(p['verification_contract']['specification'].startswith(specification_source()))
        for name in ('recovered_moment_invariant_of', 'recovered_reconstruction_of',
                     'hidden_q_recovery_of', 'summed_midpoint_bound_of', 'full_recovery_of_reconstruction'):
            self.assertNotIn('theorem '+name, supplied_library())
        self.assertIn('def recover(', p['algorithm_source'])
        self.assertFalse(any(n.startswith('MathAILab.Checked') for n in p['verification_contract']['proof_language']['allowed_identifiers']))

    def test_goal_graph_covers_only_recovery_work(self):
        catalog = target_catalog(IDS)
        _validate_graph(catalog)
        self.assertEqual(len(catalog), 6)
        self.assertEqual([x['id'] for x in catalog if x['is_main']], ['q-algorithm-main'])
        supplied = ProofProvider(target_ids=IDS)([])
        self.assertEqual(supplied['checks'], {})
        self.assertEqual(supplied['targets'], catalog)

    def test_model_receives_signatures_and_definitions_not_foundation_proof_bodies(self):
        with tempfile.TemporaryDirectory() as temporary:
            p = packet('q-algorithm-moments')
            backend = FakeBackend('rfl')
            run = DependencyRun(RunConfig(backend='openrouter', model='openai/test-fixture',
                                benchmark_id=p['id'], rounds=1, mode='multi'),
                                RunLog(Path(temporary), 'multi'), None,
                                {'deadline': (datetime.now(timezone.utc)+timedelta(minutes=1)).isoformat()}, backend)
            run.call('CA', TaskProposal, 'Attempt the goal.', {'benchmark': p,
                     'proof_feedback': {'verification': {'source': p['verification_contract']['specification']}}}, 1)
            sent = backend.calls[0][1]
            self.assertEqual(sent['benchmark']['verification_contract']['specification'], specification_source())
            self.assertNotIn('source', sent['proof_feedback']['verification'])
            self.assertTrue(sent['benchmark']['supplied_library'])
            self.assertNotIn('theorem hidden_q_recovery', json.dumps(sent))


if __name__ == '__main__':
    unittest.main()
