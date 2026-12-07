import unittest
from workflow.q_assessment import assess


class AssessmentTests(unittest.TestCase):
    def test_numerical_success_and_agent_certification_cannot_raise_scores(self):
        record={'proposal':{'theorem':'Claimed certified theorem','proof_steps':['An attempted proof']},
                'review':{'assessment':'Everything is certified'},
                'tests':[{'execution_status':'executed','equal_through_horizon':True}]}
        a=assess(record)
        self.assertEqual(a['CA']['score'],1)
        self.assertEqual(a['SA']['score'],1)
        self.assertIsNone(a['Lean']['score'])
        self.assertTrue(a['retrospective'])

    def test_missing_responses_are_not_awarded_attempt_credit(self):
        a=assess({},retrospective=False)
        self.assertEqual(a['CA']['score'],0)
        self.assertEqual(a['SA']['score'],0)
        self.assertFalse(a['retrospective'])
