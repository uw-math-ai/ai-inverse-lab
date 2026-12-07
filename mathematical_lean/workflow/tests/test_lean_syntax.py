import unittest
from workflow.lean_syntax import check_syntax
from workflow.verification import lean_status, _proof_error, _compile, verify
from workflow.benchmarks import load_benchmark


class LeanSyntaxTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.executable = lean_status()['executable']

    def test_terms_are_not_mistaken_for_tactic_heads(self):
        proof = '''intro witness
have localLemma :
    let result := 1
    result = result := by rfl
have h : True :=
  witness
exact
  h'''
        self.assertEqual(check_syntax(proof, self.executable)['status'], 'accepted')
        source = 'import Lean\nexample (witness : True) : True := by\n' + '\n'.join('  '+l for l in proof.splitlines()[1:])
        compiled = _compile(source, self.executable)
        self.assertEqual(compiled['return_code'], 0, compiled['output'])

    def test_native_syntax_error_is_preserved(self):
        result = check_syntax('have h : let result := 1\n         in result = result := by rfl\nexact h', self.executable)
        self.assertEqual(result['status'], 'syntax_error')
        self.assertIn('expected', result['message'])

    def test_larger_proof_tree_is_fully_inspected(self):
        text = '\n'.join(f'have fact{i} : True := by trivial' for i in range(150))
        text += '\nexact fact149'
        self.assertEqual(check_syntax(text, self.executable)['status'], 'accepted')
        # An unsafe tactic at the end must not be missed by a truncated walk.
        self.assertNotEqual(check_syntax(text+'\nfail_if_success trivial', self.executable)['status'], 'accepted')

    def test_nested_unapproved_tactics_are_rejected(self):
        for text in ('intro fail_if_success\nfail_if_success trivial',
                     'exact (by fail_if_success trivial)',
                     'have h : True := by fail_if_success trivial\nexact h',
                     'first | fail_if_success trivial | trivial',
                     'intro customTactic\ncustomTactic'):
            with self.subTest(text=text):
                self.assertNotEqual(check_syntax(text,self.executable)['status'], 'accepted')

    def test_dangerous_words_remain_blocked_before_parsing(self):
        for text in ('run_tac pure ()', 'exact (by native_decide)',
                     'intro run_elab\nexact run_elab', 'exact IO.println', 'sorry', 'axiom bad : False'):
            self.assertIsNotNone(_proof_error(text, lean_parser=True))

    def test_real_verifier_reports_parser_location_without_fake_goal(self):
        packet = load_benchmark('q-algorithm-moments')
        proposal = {'certificate': {'kind':'lean4','target_id':packet['id'],
                    'proof':'have h : let result := 1\n         in result = result := by rfl\nexact h'}}
        checked = verify(proposal,packet)
        self.assertEqual(checked['status'],'failed')
        self.assertEqual(checked['compiler']['phase'],'lean_parser')
        self.assertEqual(checked['repair_feedback']['category'],'lean_syntax')
        self.assertIsNone(checked['repair_feedback']['goal'])


if __name__ == '__main__':
    unittest.main()
