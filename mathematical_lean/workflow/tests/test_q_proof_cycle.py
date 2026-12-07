"""Real Lean checks across persisted CA/reviewer/repair turns; offline model fixtures."""
import json
from pathlib import Path

from workflow.q_campaign_adapter import create_callbacks
from workflow.q_proof_memory import history, repair_memory, review_grounding
from workflow.benchmarks import load_benchmark
from workflow.verification import _proof_error, verify
from workflow.tests.test_q_campaign_adapter import CampaignAdapterTests, FakeBackend, KERNEL_PROOF, candidate


BAD_PROOF = 'intro N K inst w q x\nexact Eq.refl (q x)'


class ReviewBackend(FakeBackend):
    def __init__(self, proof=BAD_PROOF, fail_review=False):
        super().__init__(proof)
        self.fail_review = fail_review

    def invoke(self, stage, schema, messages):
        if stage != 'SA':
            return super().invoke(stage, schema, messages)
        payload = json.loads(messages[1]['content'])
        self.calls.append((stage, payload))
        if self.fail_review:
            raise RuntimeError('Simulated reviewer interruption')
        output = {'assessment': 'Use the executed compiler mismatch to repair the diagonal step.',
                  'target_preserved': True, 'assumptions_preserved': True, 'simulator_requests': [],
                  'gaps': [{'gap_id': 'diagonal-step', 'description': 'The submitted equality has the wrong sides.',
                            'severity': 'major', 'scope': 'general_proof', 'suggested_repair': 'Unfold firstHit and kernel.',
                            'obligation_id': 'reconstruction', 'claim_excerpt': 'exact Eq.refl (q x)',
                            'scope_justification': 'Direct compiler type mismatch in the submitted target.'}]}
        return {'parsed': schema.model_validate(output).model_dump(), 'parsing_error': None,
                'usage': {'input_tokens': 1, 'output_tokens': 1, 'total_tokens': 2}, 'raw': {}}


class ProofCycleTests(CampaignAdapterTests):
    def prior(self, outcome, iteration=1):
        return {'iteration': iteration, 'target_id': 'q-kernel-diagonal',
                'run_dir': outcome['run_dir'], 'status': outcome['status'], 'summary': outcome['summary']}

    def test_failed_proof_reviews_and_reset_memory_produce_real_verified_repair(self):
        first_backend = ReviewBackend()
        attempt, _ = create_callbacks({}, self.directory, backend=first_backend)
        first = attempt(self.request())
        self.assertEqual(first['verification']['status'], 'failed')
        self.assertEqual(first['roles'], ['CA', 'SA', 'VA'])
        # A new callback represents a process restart; a strategy reset must not erase memory.
        second_backend = FakeBackend(KERNEL_PROOF)
        attempt, _ = create_callbacks({}, self.directory, backend=second_backend)
        second = attempt(self.request(iteration=2, strategy='reset', previous_attempts=[self.prior(first)]))
        payload = second_backend.calls[0][1]
        self.assertEqual(second_backend.calls[0][0], 'Repair')
        self.assertEqual(payload['previous_proposal']['certificate']['proof'], BAD_PROOF)
        self.assertEqual(payload['feedback']['skeptic']['gaps'][0]['gap_id'], 'diagonal-step')
        self.assertTrue(payload['feedback']['review_evidence']['items'][0]['excerpt_located'])
        self.assertTrue(payload['repair_memory']['latest']['compiler_errors'])
        self.assertEqual(payload['proof_interface']['target_id'], 'q-kernel-diagonal')
        self.assertEqual(second['verification']['status'], 'verified')
        sa = second_backend.calls[1][1]
        self.assertTrue(sa['revision_evidence']['proof_changed'])
        self.assertEqual(sa['revision_evidence']['parent_iteration'], 1)
        self.assertIn('-exact Eq.refl', sa['revision_evidence']['diff'])
        self.assertEqual(sa['proof_feedback']['verification']['status'], 'verified')

    def test_reviewer_failure_retains_the_ca_proof_and_lean_result(self):
        attempt, _ = create_callbacks({}, self.directory, backend=ReviewBackend(fail_review=True))
        first = attempt(self.request())
        self.assertEqual(first['status'], 'provider_error')
        saved = json.loads((Path(first['run_dir'])/'repair-state.json').read_text(encoding='utf-8'))
        self.assertEqual(saved['stage'], 'lean_checked')
        second_backend = FakeBackend(KERNEL_PROOF)
        attempt, _ = create_callbacks({}, self.directory, backend=second_backend)
        second = attempt(self.request(iteration=2, strategy='repair', previous_attempts=[self.prior(first)]))
        self.assertEqual(second_backend.calls[0][1]['previous_proposal']['certificate']['proof'], BAD_PROOF)
        self.assertEqual(second['verification']['status'], 'verified')

    def test_verifier_failure_preserves_completed_skeptic_feedback(self):
        class InterruptedVerifier(ReviewBackend):
            def invoke(self, stage, schema, messages):
                if stage == 'VA':
                    raise RuntimeError('Simulated verifier interruption')
                return super().invoke(stage, schema, messages)
        attempt, _ = create_callbacks({}, self.directory, backend=InterruptedVerifier())
        first = attempt(self.request())
        records = history(self.directory, self.request(previous_attempts=[self.prior(first)]),
                          load_benchmark('q-kernel-diagonal'))
        self.assertEqual(records[0]['critique']['gaps'][0]['gap_id'], 'diagonal-step')
        self.assertTrue(records[0]['review_evidence']['items'][0]['excerpt_located'])
        self.assertEqual(records[0]['verification']['status'], 'failed')

    def test_unlocated_reviewer_quote_is_flagged_without_claiming_correctness(self):
        result = review_grounding({'gaps': [{'gap_id': 'invented', 'claim_excerpt': 'invented proof step'}]},
                                  {'proposal': candidate('q-kernel-diagonal', BAD_PROOF)})
        self.assertFalse(result['items'][0]['excerpt_located'])
        self.assertNotIn('verified', result['items'][0])

    def test_sa_repair_is_checked_separately_and_retained_for_next_ca(self):
        class RepairingSkeptic(ReviewBackend):
            def invoke(self, stage, schema, messages):
                result = super().invoke(stage, schema, messages)
                if stage == 'SA':
                    result['parsed']['repair_certificate'] = candidate('q-kernel-diagonal', KERNEL_PROOF)['certificate']
                return result
        backend = RepairingSkeptic()
        attempt, _ = create_callbacks({}, self.directory, backend=backend)
        first = attempt(self.request())
        self.assertEqual(first['verification']['status'], 'failed')
        va = backend.calls[-1][1]['proof_feedback']
        self.assertEqual(va['verification']['status'], 'failed')
        self.assertEqual(va['reviewer_repair']['status'], 'verified')
        next_backend = FakeBackend(KERNEL_PROOF)
        attempt, _ = create_callbacks({}, self.directory, backend=next_backend)
        second = attempt(self.request(iteration=2, strategy='repair', previous_attempts=[self.prior(first)]))
        memory = next_backend.calls[0][1]['repair_memory']['latest']
        self.assertEqual(memory['review_repair_check']['status'], 'verified')
        self.assertEqual(second['verification']['status'], 'verified')

    def test_incorrect_sa_repair_is_reported_failed_to_va(self):
        class IncorrectSkeptic(ReviewBackend):
            def invoke(self, stage, schema, messages):
                result = super().invoke(stage, schema, messages)
                if stage == 'SA':
                    result['parsed']['repair_certificate'] = candidate('q-kernel-diagonal', BAD_PROOF)['certificate']
                return result
        backend = IncorrectSkeptic()
        attempt, _ = create_callbacks({}, self.directory, backend=backend)
        result = attempt(self.request())
        self.assertEqual(result['verification']['status'], 'failed')
        repair = backend.calls[-1][1]['proof_feedback']['reviewer_repair']
        self.assertEqual(repair['status'], 'failed')
        self.assertEqual(repair['repair_feedback']['category'], 'proof_obligation')

    def test_best_compiling_attempt_survives_later_submission_rejection(self):
        attempt, _ = create_callbacks({}, self.directory, backend=ReviewBackend())
        first = attempt(self.request())
        attempt, _ = create_callbacks({}, self.directory, backend=FakeBackend('invented_tactic'))
        second = attempt(self.request(iteration=2, strategy='repair', previous_attempts=[self.prior(first)]))
        request = self.request(previous_attempts=[self.prior(first), self.prior(second, 2)])
        records = history(self.directory, request, load_benchmark('q-kernel-diagonal'))
        memory = repair_memory(records)
        self.assertEqual(memory['latest']['verification']['status'], 'rejected')
        self.assertEqual(memory['best_compiling_attempt']['proposal']['certificate']['proof'], BAD_PROOF)
        self.assertEqual(history(self.directory, request, load_benchmark('q-data-truncation')), [])
        file = Path(second['run_dir'])/'repair-state.json'
        saved = json.loads(file.read_text(encoding='utf-8'))
        saved['binding']['specification_sha256'] = 'changed'
        file.write_text(json.dumps(saved), encoding='utf-8')
        self.assertEqual(len(history(self.directory, request, load_benchmark('q-kernel-diagonal'))), 1)

    def test_ordinary_typed_local_lemmas_reach_real_lean(self):
        packet = load_benchmark('q-kernel-diagonal')
        proof = '''intro N K inst w q x
have identity (fresh : K) : fresh = fresh := by rfl
have same : q x = q x := (identity (q x)).trans (identity (q x))
have selected : q x = q x := (Or.inl same : q x = q x ∨ False).resolve_right (fun impossible => impossible)
simp [firstHit, kernel]'''
        result = verify(candidate(packet['id'], proof), packet)
        self.assertEqual(result['status'], 'verified', result.get('gaps'))
        self.assertIsNotNone(_proof_error('have dangerous (run_tac : Nat) := run_tac\nexact dangerous'))
        self.assertIsNotNone(_proof_error('exact unknown_receiver.resolve_left'))

    def test_multiline_forall_type_is_not_a_tactic(self):
        packet = load_benchmark('q-propagate-contains')
        proof = '''intro N K inst w
have retained :
    ∀ (forces : List (Fin N × Fin N))
      (C : List (Fin N)) (M : Nat → Matrix N K)
      (x : Fin N),
      x ∈ C → x ∈ (propagate w C M forces).1 := by
  intro forces
  induction forces with
  | nil =>
    intro C M x hx
    simpa [propagate] using hx
  | cons edge forces ih =>
    rcases edge with ⟨u, v⟩
    intro C M x hx
    have hxnew : x ∈ v :: C := List.mem_cons_of_mem v hx
    have result : x ∈ (propagate w (v :: C) (extendMoments w C M u v) forces).1 :=
      ih (v :: C) (extendMoments w C M u v) x hxnew
    simpa [propagate] using result
intro C M forces x hx
exact retained forces C M x hx'''
        result = verify(candidate(packet['id'], proof), packet)
        self.assertEqual(result['status'], 'verified', result.get('gaps'))
        self.assertIsNotNone(_proof_error('intro malicious\nhave h :\n  True := by\n  malicious\nexact h'))


if __name__ == '__main__':
    import unittest
    unittest.main()
