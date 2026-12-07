"""Persistent checked obligations for model-selected lemma applications.

Each call attempts at most one new obligation. Stored proofs are rechecked before
reuse; the assembled proof must independently pass the original frozen target.
"""
from copy import deepcopy

from .conjecture_statements import FrozenConjecture, application_obligations, verify_frozen, expression, lean_expression
from .records import digest
from .verification import is_verified_receipt


def obligation_target(frozen, relation):
    draft = deepcopy(frozen.value()['draft'])
    draft.update(title='Checked application obligation', claim='Diagnostic consequence of frozen assumptions.',
                 conclusions=[relation])
    return FrozenConjecture.create(draft, {'kind': 'assistant', 'note': 'Derived obligation, not a replacement research target.'})


def advance(frozen, supporting, applications, memory):
    """Return evidence and optional checked assembled certificate. No API calls."""
    context = frozen.fingerprint
    if memory.get('context') != context:
        memory.clear()
        memory.update(context=context, verified={}, attempts=[])
    if not applications:
        return {'status': 'needs_application', 'next_action': 'Choose a supporting-lemma substitution.'}, None
    application = applications[0]
    try:
        obligations = application_obligations([application], supporting[0])[0]['obligations']
        if len(obligations) != len(supporting[0].packet()['assumptions']):
            raise ValueError('The application must supply every hypothesis.')
    except (ValueError, IndexError, KeyError) as exc:
        return {'status': 'invalid_application', 'next_action': str(exc)}, None
    checked_facts, new_check = [], False
    evidence = []
    for index, obligation in enumerate(obligations):
        attempted_here = False
        target = obligation_target(frozen, obligation['relation'])
        key = digest({'context': context, 'statement': target.packet()['statement']})
        stored = memory['verified'].get(key)
        if stored:
            # Disk booleans are not receipts. Check both context and proof again.
            cert = {'certificate': {'kind': 'lean4', 'target_id': target.packet()['id'], 'proof': stored['proof']}}
            receipt = verify_frozen(cert, target)
            if stored.get('context') != context or not is_verified_receipt(cert, receipt):
                del memory['verified'][key]
                stored = None
        if not stored and not new_check:
            new_check = True
            attempted_here = True
            proof = target.packet()['intro_scaffold'] + '\ngrind'
            cert = {'certificate': {'kind': 'lean4', 'target_id': target.packet()['id'], 'proof': proof}}
            receipt = verify_frozen(cert, target)
            memory['attempts'].append({'key': key, 'status': receipt['status'], 'source_sha256': receipt.get('source_sha256')})
            if is_verified_receipt(cert, receipt):
                stored = {'context': context, 'statement': target.packet()['statement'], 'relation': obligation['relation'],
                          'proof': proof, 'source_sha256': receipt['source_sha256']}
                memory['verified'][key] = stored
        status = 'verified' if stored else ('unresolved' if attempted_here else 'pending')
        evidence.append({'index': index + 1, 'expected_type': obligation['expected_type'], 'status': status,
                         'supplied_reference': obligation['supplied_proof']})
        if not stored:
            return {'status': 'obligation_pending', 'obligations': evidence,
                    'next_obligation': {'index': index + 1, 'relation': obligation['relation'], 'expected_type': obligation['expected_type']},
                    'next_action': 'Keep the checked facts. Prove this obligation or revise the substitution; a failed grind attempt is not a refutation.',
                    'new_obligation_checked': new_check}, None
        checked_facts.append(obligation)
    # Rebuild in the frozen context. No model-local names, guessed placement or
    # imported axioms enter this certificate. Lean checks every local bridge again.
    lines = [frozen.packet()['intro_scaffold']]
    names = []
    for i, obligation in enumerate(checked_facts, 1):
        name = f'hbridge{i}'
        names.append(name)
        lines.append(f"have {name} : {obligation['expected_type']} := by grind")
    scalar = ['(' + lean_expression(expression(s)) + ')' for s in application['scalar_arguments']]
    lines.append('have happlication := MathAILab.lemma0 K ' + ' '.join(scalar + names))
    base = '\n'.join(lines)
    trace = []
    for finish in ('exact happlication', 'grind'):
        proposal = {'certificate': {'kind': 'lean4', 'target_id': frozen.packet()['id'], 'proof': base + '\n' + finish}}
        receipt = verify_frozen(proposal, frozen, supporting)
        trace.append({'completion': finish, 'status': receipt['status'], 'source_sha256': receipt.get('source_sha256')})
        if is_verified_receipt(proposal, receipt) and receipt.get('reused_lemma_in_printed_term'):
            return {'status': 'assembled_verified', 'obligations': evidence, 'checks': trace}, (proposal['certificate'], receipt)
    return {'status': 'conclusion_pending', 'obligations': evidence, 'checks': trace,
            'next_action': 'Hypotheses are checked, but this application did not yield a verified proof with reuse. Revise the substitution or connect its conclusion to the target.'}, None


def memory_brief(memory):
    return {'context': memory.get('context'), 'checked_facts': [
        {'statement': item['statement'], 'relation': item['relation']} for item in memory.get('verified', {}).values()],
        'scope': 'Checked consequences of these frozen assumptions. Rechecked before reuse; no novelty claim.'}
