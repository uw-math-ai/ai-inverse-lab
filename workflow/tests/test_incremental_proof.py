from copy import deepcopy
import json
import unittest
import tempfile
from pathlib import Path

from workflow.incremental_proof import advance
from workflow.tests.test_discovery import frozen, proposal, draft, FakeDiscovery
from workflow.discovery import DiscoverySession, create_session
from workflow.conjecture_statements import verify_frozen
from workflow.verification import is_verified_receipt


class IncrementalProofTests(unittest.TestCase):
    def setUp(self):
        self.parent = frozen()
        self.child = frozen(True, self.parent.fingerprint)
        self.support = (self.parent, 'intro K inst a b x y h1 h2\ngrind')
        self.apps = [{'result_name': 'model_result', 'after_step': 1,
                      'scalar_arguments': ['a*c', 'a*d+b', 'x', 'y'],
                      'hypothesis_proofs': ['missing_coefficient', 'missing_equality']}]

    def test_one_obligation_per_call_retained_across_serialization_and_assembled(self):
        memory = {}
        first, result = advance(self.child, self.support, self.apps, memory)
        self.assertIsNone(result)
        self.assertEqual(first['next_obligation']['index'], 2)
        self.assertEqual(len(memory['verified']), 1)
        memory = json.loads(json.dumps(memory))
        second, result = advance(self.child, self.support, self.apps, memory)
        self.assertEqual(second['status'], 'assembled_verified')
        self.assertEqual(len(memory['verified']), 2)
        cert, receipt = result
        self.assertTrue(is_verified_receipt({'certificate': cert}, receipt))
        self.assertTrue(receipt['reused_lemma_in_printed_term'])
        self.assertNotIn('missing_equality', cert['proof'])

    def test_tampered_checkpoint_is_rechecked_not_trusted(self):
        memory = {}
        advance(self.child, self.support, self.apps, memory)
        entry = next(iter(memory['verified'].values()))
        entry['proof'] = 'rfl'
        feedback, result = advance(self.child, self.support, self.apps, memory)
        self.assertIsNone(result)  # The one-check budget repairs the bad cache first.
        self.assertNotEqual(next(iter(memory['verified'].values()))['proof'], 'rfl')

    def test_false_obligation_is_not_retained_or_promoted(self):
        apps = deepcopy(self.apps)
        apps[0]['scalar_arguments'][0] = '0'
        memory = {}
        feedback, result = advance(self.child, self.support, apps, memory)
        self.assertIsNone(result)
        self.assertFalse(memory['verified'])
        self.assertEqual(feedback['obligations'][0]['status'], 'unresolved')

    def test_changed_context_invalidates_memory(self):
        memory = {}
        advance(self.child, self.support, self.apps, memory)
        memory['context'] = 'different assumptions'
        advance(self.child, self.support, self.apps, memory)
        self.assertEqual(memory['context'], self.child.fingerprint)
        self.assertEqual(len(memory['attempts']), 1)

    def test_session_assembly_preserves_authoritative_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = create_session(Path(tmp), 'fixture', 'fixture', 3, 12, 'test')
            with DiscoverySession(path, FakeDiscovery()) as session:
                session.propose()
                session.freeze('c001', 'assistant', 'Test parent')
                session.prove('c001')
                session.state['candidates'].append({'id': 'c002', 'draft': draft(True),
                    'status': 'awaiting_statement_review', 'readback': 'test composition', 'dependency_id': 'c001'})
                session.freeze('c002', 'assistant', 'Test child')
                candidate = session.candidate('c002')
                output = {'steps': [{'tactic': 'intro', 'arguments': 'K inst a b c d x y h1 h2 h3', 'indent': 0},
                                    {'tactic': 'exact', 'arguments': 'model_result', 'indent': 0}], 'applications': self.apps}
                session.check_output(candidate, output, 'Test argument', 'CA', True)
                p, receipt, trace = session.check_output(candidate, output, 'Test argument', 'FA', True)
                self.assertTrue(is_verified_receipt(p, receipt))
                self.assertTrue(receipt['reused_lemma_in_printed_term'])
                self.assertTrue(any(t['kind'] == 'incremental_obligations' for t in trace))


if __name__ == '__main__':
    unittest.main()
