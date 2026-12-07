"""Real structural Lean proofs and binder/tactic boundary regressions."""
import unittest

from workflow.proof_language import public_language, introduced_names
from workflow.verification import _axioms, _compile, _proof_error, _source, lean_status


TRUSTED = frozenset({
    'Nat', 'List', 'Nat.succ', 'Nat.strongRecOn', 'omega',
    'Nat.zero_add', 'Nat.add_zero', 'Nat.succ_add', 'Nat.add_succ',
    'List.cons_append', 'List.mem_cons_self', 'List.mem_cons', 'List.Nodup', 'if_pos', 'if_neg',
})


class StructuralLanguageTests(unittest.TestCase):
    def test_public_contract_documents_structural_binders(self):
        language = public_language()
        self.assertEqual(language['version'], 8)
        for word in ('induction', 'cases', 'generalizing', 'rename_i', 'cons', 'ind'):
            self.assertIn(word, language['allowed_identifiers'])
        self.assertIn('tuple', language['local_names'])
        # A recursor/library lemma must still come from the trusted packet.
        proof = 'intro n\ninduction n using Nat.strongRecOn with\n| ind n ih => rfl'
        self.assertIn('Nat.strongRecOn', _proof_error(proof))
        self.assertIsNone(_proof_error(proof, extra_identifiers=TRUSTED))

    def test_new_binders_cannot_enable_tactics_or_commands(self):
        attempts = [
            'intro n\ninduction n with\n| zero => trivial\n| succ customTactic ih => customTactic',
            'intro n\ncases n\ncase succ customTactic => customTactic',
            'intro n\ncases n\nnext customTactic => customTactic',
            'intro h\nrcases h with ⟨customTactic, secondProof⟩\n· customTactic',
            'intro h\nrename_i customTactic\nall_goals customTactic',
            'intro n\ninduction n with\n| succ run_tac ih => run_tac',
            'intro h\nrcases h with ⟨sorry, hProof⟩\nexact sorry',
            'intro h\nobtain ⟨axiom, hProof⟩ := h\nexact axiom',
            'intro h\nrename_i native_decide\nnative_decide',
            'intro n\ncases n with\n| madeUpConstructor hiddenName => exact hiddenName',
            'intro n\ncases n with\n| zero => IO.println "secret"',
            'intro n\ncases n with\n| zero => rfl\nend MathAILab',
        ]
        for proof in attempts:
            with self.subTest(proof=proof):
                self.assertIsNotNone(_proof_error(proof, extra_identifiers=TRUSTED))

    def test_comments_do_not_introduce_names(self):
        proof = 'intro h\n/- rcases h with ⟨inventedProof, secondProof⟩ -/\nexact inventedProof'
        self.assertIn('inventedProof', _proof_error(proof))

    def test_named_argument_labels_are_occurrence_local(self):
        proof = 'intro xs x\nexact (List.mem_cons_self (a := x) (l := xs))'
        self.assertIsNone(_proof_error(proof, extra_identifiers=TRUSTED))
        for suffix in ('\nl', '\nexact l'):
            self.assertIn('l', _proof_error(proof+suffix, extra_identifiers=TRUSTED))
        self.assertNotIn('l', introduced_names(proof))
        for label in ('native_decide', 'run_tac', 'sorry', 'axiom'):
            attack = 'intro xs x\nexact (List.mem_cons_self ('+label+' := x))'
            self.assertIn('Disallowed', _proof_error(attack, extra_identifiers=TRUSTED))

    def test_wildcards_keep_other_binders_without_authorizing_tactics(self):
        self.assertEqual(introduced_names('intro _ retainedProof'), {'retainedProof'})
        self.assertEqual(introduced_names('rcases h with ⟨_, retainedProof⟩'), {'retainedProof'})
        for proof in (
            'intro n\ninduction n with\n| zero => trivial\n| succ _ customTactic => customTactic',
            'intro h\nrcases h with ⟨_, customTactic⟩\ncustomTactic',
            'by_cases customTactic : True\n· customTactic\n· trivial',
            'by_cases run_tac : True\ntrivial',
        ):
            self.assertIsNotNone(_proof_error(proof, extra_identifiers=TRUSTED))

    def test_term_continuations_do_not_hide_nested_or_following_tactics(self):
        for proof in (
            'intro customTactic\nhave kept := Eq.refl\n  customTactic\ncustomTactic',
            'intro customTactic\nhave kept := Eq.refl\n  customTactic; customTactic',
            'intro customTactic\nhave kept := Eq.refl\n  (by customTactic)',
            'intro customTactic\nhave kept :=\n  (by\n    customTactic)',
            'intro customTactic\nhave kept :=\n  (by\n    · customTactic)',
            'intro n\nhave kept :=\n  (by\n    cases n with\n    | zero => trivial\n    | succ customTactic => customTactic)',
            'intro customTactic\nhave kept := Eq.refl\n  customTactic\nall_goals customTactic',
            'intro n\nhave kept := Eq.refl\n  (by run_tac)',
        ):
            with self.subTest(proof=proof):
                self.assertIsNotNone(_proof_error(proof, extra_identifiers=TRUSTED))

    def test_logical_notation_does_not_authorize_unknown_names_or_commands(self):
        for proof in (
            'have h : ¬ False := by run_tac',
            'have h : ¬ False := by native_decide',
            'exact (fun run_tac => run_tac)',
            'intro customTactic\nexact (fun fresh => by customTactic)',
            'intro h\nexact h.run_tac',
            'exact UnknownProof.mp',
            'exact (UnknownProof).mp',
            'intro h\nexact h.imaginaryProjection',
            'intro customTactic\nhave h :\n  True :=\n    (by customTactic)',
            'intro P\nhave h : ¬ P := by\n  axiom bad : False',
        ):
            with self.subTest(proof=proof):
                self.assertIsNotNone(_proof_error(proof, extra_identifiers=TRUSTED))
        self.assertIn('List.Nodup', _proof_error('intro xs h\nhave kept : xs.Nodup := h\nexact kept'))


class StructuralLeanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        status = lean_status()
        if not status['available']:
            raise unittest.SkipTest(status['reason'])
        cls.executable = status['executable']

    def compile_proof(self, goal, proof, succeeds=True):
        self.assertIsNone(_proof_error(proof, extra_identifiers=TRUSTED, extra_symbols='∈∉'))
        contract = {
            'target': 'MathAILab.StructuralGoal',
            'specification': 'import Lean\nnamespace MathAILab\ndef StructuralGoal : Prop :=\n  '
                             + goal + '\nend MathAILab\n',
        }
        result = _compile(_source(contract, proof), self.executable)
        self.assertFalse(result['timed_out'], result)
        self.assertFalse(result['output_truncated'], result)
        if succeeds:
            self.assertEqual(result['return_code'], 0, result['output'])
            self.assertIsNotNone(_axioms(result['output']), result['output'])
            self.assertLessEqual(set(_axioms(result['output'])), {'propext', 'Classical.choice', 'Quot.sound'})
        else:
            self.assertNotEqual(result['return_code'], 0, result['output'])
        return result

    def test_list_induction_uses_branch_bound_names(self):
        self.compile_proof('∀ (xs : List Nat), xs ++ [] = xs', '''intro xs
induction xs with
| nil => rfl
| cons head tail ih =>
  simpa only [List.cons_append] using congrArg (fun xs => head :: xs) ih''')

    def test_nat_induction_generalizes_second_argument(self):
        self.compile_proof('∀ (n m : Nat), n + m = m + n', '''intro n m
induction n generalizing m with
| zero => simp only [Nat.zero_add, Nat.add_zero]
| succ n ih =>
  simpa only [Nat.succ_add, Nat.add_succ] using congrArg Nat.succ (ih m)''')

    def test_strong_induction_with_nested_cases(self):
        self.compile_proof('∀ (n : Nat), n + 0 = n', '''intro n
induction n using Nat.strongRecOn with
| ind n ih =>
  cases n with
  | zero => rfl
  | succ predecessor =>
    have smaller : predecessor + 0 = predecessor := ih predecessor (by omega)
    simpa only [Nat.succ_add] using congrArg Nat.succ smaller''')

    def test_tuple_destructuring_handles_nested_conjunction(self):
        self.compile_proof('∀ (P Q R : Prop), P ∧ (Q ∧ R) → R ∧ P', '''intro P Q R hypotheses
rcases hypotheses with ⟨firstProof, ⟨secondProof, thirdProof⟩⟩
exact And.intro thirdProof firstProof''')
        self.compile_proof('∀ (P Q : Prop), P ∧ Q → Q ∧ P', '''intro P Q hypotheses
obtain ⟨firstProof, secondProof⟩ := hypotheses
exact And.intro secondProof firstProof''')

    def test_named_cases_next_and_rename_i(self):
        for proof in (
            '''intro n
cases n
case zero => rfl
case succ predecessor => exact Eq.refl (Nat.succ predecessor)''',
            '''intro n
cases n
next => rfl
next predecessor => exact Eq.refl (Nat.succ predecessor)''',
            '''intro n
cases n
· rfl
· rename_i predecessor
  exact Eq.refl (Nat.succ predecessor)''',
        ):
            with self.subTest(proof=proof):
                self.compile_proof('∀ (n : Nat), n = n', proof)

    def test_lean_still_rejects_branch_name_used_outside_its_scope(self):
        result = self.compile_proof('∀ (n : Nat), n = n', '''intro n
have equality : n = n := by
  cases n with
  | zero => rfl
  | succ predecessor => exact Eq.refl (Nat.succ predecessor)
exact Eq.refl predecessor''', succeeds=False)
        self.assertIn('predecessor', result['output'])

    def test_named_list_arguments_and_inferred_argument_check_in_lean(self):
        self.compile_proof('∀ (xs : List Nat) (x : Nat), x ∈ x :: xs', '''intro xs x
exact (List.mem_cons_self (a := x) (l := xs))''')
        self.compile_proof('∀ (n : Nat), n = n', '''intro n
exact Eq.refl _''')
        self.compile_proof('∀ (P Q : Prop), P ∧ Q → Q', '''intro P Q hypotheses
rcases hypotheses with ⟨_, retainedProof⟩
exact retainedProof''')

    def test_by_cases_membership_proves_both_if_branches(self):
        self.compile_proof('∀ (xs : List Nat) (x : Nat), if x ∈ xs then True else True', '''intro xs x
by_cases membership : x ∈ xs
· simpa only [if_pos membership] using True.intro
· simpa only [if_neg membership] using True.intro''')

    def test_unresolved_holes_do_not_verify(self):
        for proof in ('exact _', 'refine ?_'):
            with self.subTest(proof=proof):
                self.compile_proof('False', proof, succeeds=False)

    def test_multiline_have_and_parenthesized_term_arguments(self):
        goal = '∀ (n m : Nat), n = m → n = m'
        for proof in (
            '''intro n m equality
have transported := Eq.trans
  equality (Eq.refl m)
exact transported''',
            '''intro n m equality
have transported :=
  (Eq.trans
    equality (Eq.refl m))
exact transported''',
            '''intro n m equality
let transported := Eq.trans
  equality (Eq.refl m)
exact transported''',
            '''intro n m equality
have transported : n = m := by
  have inner := Eq.trans
    equality (Eq.refl m)
  exact inner
exact transported''',
        ):
            with self.subTest(proof=proof):
                self.compile_proof(goal, proof)

    def test_negation_and_if_notation(self):
        self.compile_proof('∀ (P : Prop), ¬ P → ¬ P', '''intro P notP
have kept : ¬ P := by
  intro proofP
  exact notP proofP
exact kept''')
        self.compile_proof('∀ (n : Nat), if n = 0 then n = 0 else ¬ n = 0', '''intro n
by_cases hz : n = 0
· simpa only [if_pos hz] using hz
· have hnz : ¬ n = 0 := hz
  simpa only [if_neg hz] using hnz''')

    def test_lambda_binders_and_logical_projections(self):
        self.compile_proof('∀ (n : Nat), n = n', '''intro n
exact (fun freshNumber => Eq.refl freshNumber) n''')
        self.compile_proof('∀ (P Q : Prop), (P ↔ Q) → P → Q', '''intro P Q equivalent proofP
exact equivalent.mp proofP''')
        self.compile_proof('∀ (P Q : Prop), (P ↔ Q) → Q → P', '''intro P Q equivalent proofQ
exact (equivalent).mpr proofQ''')
        self.compile_proof('∀ (n m : Nat), n = m → m = n', '''intro n m equality
exact equality.symm''')
        self.compile_proof('∀ (xs : List Nat), xs.Nodup → xs.Nodup', '''intro xs hnodup
have kept : xs.Nodup := hnodup
exact kept''')

    def test_typed_multiline_have_term_continuation(self):
        self.compile_proof('∀ (n m : Nat), n = m → n = m', '''intro n m equality
have kept :
    n = m :=
  Eq.trans
    equality (Eq.refl m)
exact kept''')
        self.compile_proof('∀ (n m : Nat), n = m → n = m', '''intro n m equality
have kept : n = m := Eq.trans
  equality (Eq.refl m)
exact kept''')


if __name__ == '__main__':
    unittest.main()
