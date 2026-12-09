"""Host-side subgoal closer and the progress-aware reset rule; no live models or Lean."""

import json
from pathlib import Path
import tempfile
import unittest

from workflow.auto_close import CLOSER, auto_close, candidate, open_goals_only
from workflow.q_campaign import initialize_campaign, run_campaign


def lean_result(*errors, first_line=None, status='failed'):
    """A verifier result whose compiler output holds the given (line, message) errors."""
    output = '\n'.join(json.dumps({'severity': 'error', 'pos': {'line': 100 + line, 'column': 2}, 'data': message})
                       for line, message in errors)
    feedback = {'category': 'proof_obligation', 'proof_line': first_line or errors[0][0],
                'local_context': errors[0][1]} if errors else {}
    return {'status': status, 'compiler': {'output': output}, 'repair_feedback': feedback}


CASE_PROOF = '\n'.join([
    'intro n',
    'induction n with',
    '| zero =>',
    '    simp',
    '| succ k ih =>',
    '    exact ih',
])
CONTINUATION_PROOF = '\n'.join([
    'have h :',
    '    a',
    '      = b := by',
    '  rw [hab]',
    'exact h',
])


class CloserTests(unittest.TestCase):
    def test_closer_goes_at_end_of_the_open_case_block(self):
        edited = candidate(CASE_PROOF, 3, 'unsolved goals\ncase zero').splitlines()
        self.assertEqual(edited[4], '    all_goals ' + CLOSER)
        self.assertEqual(edited[5], '| succ k ih =>')

    def test_closer_follows_continuation_have_body(self):
        edited = candidate(CONTINUATION_PROOF, 3, 'unsolved goals\n⊢ a = b').splitlines()
        self.assertEqual(edited[4], '  all_goals ' + CLOSER)
        self.assertEqual(edited[5], 'exact h')

    def test_failing_single_tactic_is_wrapped_not_dropped(self):
        edited = candidate(CASE_PROOF, 6, "Type mismatch").splitlines()
        self.assertEqual(edited[5], '    first | (exact ih) | rfl | omega | grind | simp_all')
        self.assertIsNone(candidate(CASE_PROOF, 2, 'Unknown identifier `x`'))

    def test_change_kept_only_when_lean_verifies_or_errors_drop(self):
        proposal = {'certificate': {'target_id': 't', 'kind': 'lean4', 'proof': CASE_PROOF, 'steps': None}}
        failing = lean_result((3, 'unsolved goals\ncase zero'), (6, 'Type mismatch'))
        verified = lambda p: {'status': 'verified'} if CLOSER in p['certificate']['proof'] else failing
        new, res, trail = auto_close(proposal, failing, verified)
        self.assertEqual(res['status'], 'verified')
        self.assertIn(CLOSER, new['certificate']['proof'])
        self.assertTrue(trail[0]['kept'])
        unchanged, res, trail = auto_close(proposal, failing, lambda p: failing)
        self.assertIs(unchanged, proposal)
        self.assertFalse(any(step['kept'] for step in trail))

    def test_open_goals_only_distinguishes_sound_structure(self):
        self.assertTrue(open_goals_only(lean_result((3, 'unsolved goals\ncase zero'))))
        self.assertFalse(open_goals_only(lean_result((3, 'unsolved goals'), (6, 'Unknown identifier `x`'))))
        self.assertIsNone(open_goals_only({'status': 'rejected'}))


class ProgressAwareResetTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_with(self, verifications, config):
        initialize_campaign(self.path, max_iterations=len(verifications), config=config)
        provider = lambda records: {'targets': [{'id': 'lemma', 'dependencies': []},
                                                {'id': 'main', 'is_main': True, 'dependencies': ['lemma']}],
                                    'checks': {}}
        requests, results = [], iter(verifications)
        state = run_campaign(self.path, lambda r: requests.append(r) or {
            'status': 'completed', 'model_calls': 3, 'roles': ['CA'], 'summary': 'x',
            'verification': next(results)}, provider)
        return [r['strategy'] for r in requests], state

    def test_sound_proof_is_repaired_not_reset_and_gets_two_more_tries(self):
        open_goal = lean_result((3, 'unsolved goals\ncase zero'))
        strategies, state = self.run_with([open_goal] * 8, {'progress_aware_reset': True})
        self.assertEqual(strategies, ['initial'] + ['repair'] * 6)
        self.assertEqual(state['stop_reason'], 'no_unblocked_dependency_ready_target')

    def test_broken_proof_still_resets_once_and_blocks_at_five(self):
        broken = lean_result((2, 'Unknown identifier `x`'))
        strategies, _ = self.run_with([broken] * 8, {'progress_aware_reset': True})
        self.assertEqual(strategies, ['initial', 'repair', 'repair', 'reset', 'repair'])

    def test_default_behaviour_unchanged(self):
        open_goal = lean_result((3, 'unsolved goals\ncase zero'))
        strategies, _ = self.run_with([open_goal] * 8, {})
        self.assertEqual(strategies, ['initial', 'repair', 'repair', 'reset', 'repair'])


if __name__ == '__main__':
    unittest.main()
