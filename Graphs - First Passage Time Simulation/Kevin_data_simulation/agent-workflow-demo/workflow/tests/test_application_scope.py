from copy import deepcopy
import unittest

from workflow.application_scope import ApplicationScopeError, insertion_sites, place_applications
from workflow.conjecture_statements import render_research_plan, verify_frozen
from workflow.tests.test_discovery import frozen, proposal


def step(tactic, arguments='', indent=0):
    return {'tactic': tactic, 'arguments': arguments, 'indent': indent}


def application(name='hinner', after=1, proofs=None):
    return {'result_name': name, 'after_step': after, 'scalar_arguments': ['a', 'b', 'c*x+d', 'c*y+d'],
            'hypothesis_proofs': proofs or ['h1', 'h3']}


class ApplicationScopeTests(unittest.TestCase):
    def setUp(self):
        self.parent = frozen()
        self.child = frozen(True, self.parent.fingerprint)
        self.intro = step('intro', 'K inst a b c d x y h1 h2 h3')

    def test_future_fact_reports_available_names_and_legal_placement(self):
        steps = [self.intro, step('have', 'houter : a ≠ 0'), step('exact', 'h1', 1), step('exact', 'hfinal')]
        with self.assertRaises(ApplicationScopeError) as caught:
            render_research_plan(steps, [application(proofs=['houter', 'h3'])], self.parent.packet())
        detail = caught.exception.detail
        self.assertEqual(detail['missing_names'], ['houter'])
        self.assertEqual(detail['eligible_later_positions'], [3])
        self.assertIn('h1', detail['available_names'])

    def test_scheduler_moves_application_without_changing_model_arguments(self):
        steps = [self.intro, step('have', 'houter : a ≠ 0'), step('exact', 'h1', 1), step('grind')]
        original = [application(proofs=['houter', 'h3'])]
        placed, moves = place_applications(steps, original, self.parent.packet())
        self.assertEqual(placed[0]['after_step'], 3)
        self.assertEqual(original[0]['after_step'], 1)
        self.assertEqual(placed[0]['scalar_arguments'], original[0]['scalar_arguments'])
        self.assertEqual(moves[0]['missing_names'], ['houter'])
        blocked = [self.intro, step('have', 'used := hinner'), step('have', 'houter : a ≠ 0 := by exact h1'), step('grind')]
        with self.assertRaises(ApplicationScopeError):
            place_applications(blocked, original, self.parent.packet())

    def test_scheduler_does_not_cross_a_dependent_application(self):
        steps = [self.intro, step('have', 'houter : a ≠ 0 := by exact h1'), step('grind')]
        apps = [application(proofs=['houter', 'h3']), application(name='hfinal', proofs=['h1', 'hinner'])]
        with self.assertRaises(ApplicationScopeError):
            place_applications(steps, apps, self.parent.packet())

    def test_unfinished_have_header_cannot_receive_application(self):
        steps = [self.intro, step('have', 'houter : a ≠ 0'), step('exact', 'h1', 1), step('exact', 'hfinal')]
        with self.assertRaisesRegex(ApplicationScopeError, 'unfinished proof block'):
            render_research_plan(steps, [application(after=2)], self.parent.packet())

    def test_nested_locals_never_escape(self):
        steps = [self.intro, step('have', 'houter : a ≠ 0'),
                 step('have', 'hidden : a ≠ 0', 1), step('exact', 'h1', 2),
                 step('exact', 'hidden', 1), step('exact', 'hfinal')]
        sites = insertion_sites(steps)
        self.assertIn('houter', sites[4]['available_names'])
        self.assertNotIn('hidden', sites[4]['available_names'])
        with self.assertRaisesRegex(ApplicationScopeError, 'Missing names: hidden'):
            render_research_plan(steps, [application(after=5, proofs=['hidden', 'h3'])], self.parent.packet())

    def test_completed_have_then_chained_applications_pass_real_lean(self):
        steps = [self.intro, step('have', 'houter : a ≠ 0'), step('exact', 'h1', 1), step('exact', 'hfinal')]
        apps = [application(after=3, proofs=['houter', 'h3']),
                {'result_name': 'hfinal', 'after_step': 3, 'scalar_arguments': ['c', 'd', 'x', 'y'],
                 'hypothesis_proofs': ['h2', 'hinner']}]
        body = render_research_plan(steps, apps, self.parent.packet())
        result = verify_frozen(proposal(self.child, body), self.child,
                               (self.parent, 'intro K inst a b x y h1 h2\ngrind'))
        self.assertEqual(result['status'], 'verified', result)
        self.assertTrue(result['reused_lemma_in_printed_term'])
        misplaced = deepcopy(apps)
        misplaced[0]['after_step'] = 1
        relocated, moves = place_applications(steps, misplaced, self.parent.packet())
        self.assertEqual(relocated, apps)
        self.assertEqual(len(moves), 1)
        with self.assertRaisesRegex(ApplicationScopeError, 'Missing names: hinner'):
            render_research_plan(steps, list(reversed(apps)), self.parent.packet())

    def test_inline_have_and_original_step_numbers(self):
        steps = [self.intro, step('have', 'houter : a ≠ 0 := by exact h1'), step('grind')]
        body = render_research_plan(steps, [application(after=2, proofs=['houter', 'h3'])], self.parent.packet())
        self.assertLess(body.index('have houter'), body.index('have hinner'))
        self.assertLess(body.index('have hinner'), body.rindex('grind'))

    def test_collisions_scalar_scope_and_goal_closure_are_rejected(self):
        with self.assertRaisesRegex(ApplicationScopeError, 'shadow'):
            render_research_plan([self.intro], [application(name='h1')], self.parent.packet())
        bad = application()
        bad['scalar_arguments'][0] = 'u'
        with self.assertRaisesRegex(ApplicationScopeError, 'Missing names: u'):
            render_research_plan([self.intro], [bad], self.parent.packet())
        with self.assertRaisesRegex(ApplicationScopeError, 'goal-closing'):
            render_research_plan([self.intro, step('grind')], [application(after=2)], self.parent.packet())

    def test_branching_is_conservatively_rejected(self):
        with self.assertRaisesRegex(ApplicationScopeError, 'branching'):
            render_research_plan([self.intro, step('constructor')], [application(after=2)], self.parent.packet())

    def test_visibility_does_not_certify_type_correctness(self):
        steps = [self.intro, step('exact', 'hinner')]
        bad = application(proofs=['h3', 'h1'])
        body = render_research_plan(steps, [bad], self.parent.packet())
        result = verify_frozen(proposal(self.child, body), self.child,
                               (self.parent, 'intro K inst a b x y h1 h2\ngrind'))
        self.assertNotEqual(result['status'], 'verified')


if __name__ == '__main__':
    unittest.main()
