"""Persistent target-scoped repair history. Memory is context, never proof authority."""
from copy import deepcopy
from difflib import unified_diff
import json
from pathlib import Path

from .lean_input import prepare_certificate
from .records import digest, write_json
from .repair_feedback import diagnostics


def binding(packet):
    contract = packet['verification_contract']
    return {'id': packet['id'], 'target': contract['target'],
            'specification_sha256': digest(contract['specification']),
            'dependencies': packet.get('dependency_ids', [])}


def body(proposal):
    try:
        return prepare_certificate(proposal['certificate'])[0]
    except (ValueError, TypeError, KeyError):
        return str((proposal.get('certificate') or {}).get('proof') or '')


def checkpoint(log, packet, state, stage):
    if not state.get('proposal'):
        return
    write_json(log.path / 'repair-state.json', {
        'binding': binding(packet), 'stage': stage,
        'record': {key: deepcopy(state.get(key)) for key in
                   ('proposal', 'verification', 'critique', 'verification_advice',
                    'scope_review', 'revision_evidence', 'review_evidence', 'review_repair_check')},
    })


def history(directory, request, packet):
    """Recover completed or partial attempts; reject other targets/specifications."""
    root = Path(directory).resolve()
    records = []
    for attempt in request.get('previous_attempts', []):
        if attempt.get('target_id') != packet['id'] or not attempt.get('run_dir'):
            continue
        path = Path(attempt['run_dir']).resolve()
        if not path.is_relative_to(root / 'attempts'):
            continue
        try:
            manifest = json.loads((path / 'manifest.json').read_text(encoding='utf-8'))
            if binding(manifest['benchmark']) != binding(packet):
                continue
            partial = path / 'repair-state.json'
            if partial.exists():
                saved = json.loads(partial.read_text(encoding='utf-8'))
                if saved.get('binding') != binding(packet):
                    continue
                record = saved['record']
            else:
                summary = json.loads((path / 'summary.json').read_text(encoding='utf-8'))
                record = summary['records'][-1]
            if ((record.get('proposal') or {}).get('certificate') or {}).get('target_id') != packet['id']:
                continue
            recheck_path = path / 'local-recheck.json'
            if recheck_path.exists():
                recheck = json.loads(recheck_path.read_text(encoding='utf-8'))
                if (recheck.get('binding') == binding(packet) and
                        recheck.get('proposal_sha256') == digest(record['proposal'])):
                    record['verification'] = recheck['verification']
                    record['rechecked_after_validator_update'] = True
            records.append({**record, 'campaign_iteration': attempt['iteration'], 'run_dir': str(path)})
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
            continue
    return records


def compact(record):
    result = record.get('verification') or {}
    return {'campaign_iteration': record['campaign_iteration'], 'proposal': record['proposal'],
            'verification': {key: result.get(key) for key in
                             ('status', 'summary', 'repair_feedback', 'gaps')},
            'compiler_errors': diagnostics(result),
            'critique': record.get('critique'), 'scope_review': record.get('scope_review'),
            'verification_advice': record.get('verification_advice'),
            'review_evidence': record.get('review_evidence'),
            'review_repair_check': record.get('review_repair_check'),
            'proof_sha256': digest(body(record['proposal']))}


def repair_memory(records):
    if not records:
        return {'history': [], 'latest': None, 'best_compiling_attempt': None,
                'note': 'No previous proof for this exact target. Only live Lean receipts authorize theorem reuse.'}
    latest = compact(records[-1])
    compiled = [r for r in records if (r.get('verification') or {}).get('compiler')
                and (r.get('verification') or {}).get('repair_feedback', {}).get('category') != 'lean_syntax']
    best = next((r for r in reversed(compiled) if r['verification'].get('status') == 'verified'),
                compiled[-1] if compiled else None)
    return {'latest': latest,
            'best_compiling_attempt': compact(best) if best and best is not records[-1] else None,
            'history': [{'iteration': r['campaign_iteration'],
                         'proof_sha256': digest(body(r['proposal'])),
                         'status': (r.get('verification') or {}).get('status', 'not_checked'),
                         'errors': diagnostics(r.get('verification') or {}),
                         'review_gap_ids': [g['gap_id'] for g in (r.get('critique') or {}).get('gaps', [])]}
                        for r in records[-8:]],
            'note': 'Saved reviews and status labels are memory, not certified facts. Reset means change strategy while retaining this evidence.'}


def revision(previous, proposal):
    current = body(proposal)
    before = body(previous['proposal']) if previous else ''
    return {'parent_iteration': previous.get('campaign_iteration') if previous else None,
            'parent_proof_sha256': digest(before) if previous else None,
            'proof_sha256': digest(current), 'proof_changed': current != before if previous else None,
            'diff': '\n'.join(unified_diff(before.splitlines(), current.splitlines(),
                                           fromfile='previous', tofile='current', lineterm=''))[:10000],
            'note': 'A textual change is not evidence of mathematical progress.'}


def proof_interface(packet):
    return {'certificate_kind': 'lean4', 'target_id': packet['id'],
            'host_owned_declaration': 'theorem MathAILab.candidate : ' + packet['verification_contract']['target'] + ' := by',
            'opened_namespaces': ['MathAILab'] + (['MathAILab.HiddenQ'] if 'namespace MathAILab.HiddenQ' in packet['verification_contract']['specification'] else []),
            'submission': 'Supply only the tactic body in certificate.proof with certificate.steps=null. The host supplies imports, definitions, namespaces, theorem header and indentation. For straight-line proofs structured steps are also supported.',
            'failure_policy': 'Submit a concrete attempt even if goals remain. Lean reports the actual open obligation. Do not add sorry, imports, axioms or substitute theorem statements.',
            'core_algebra_guidance': 'Lean.Grind.Field is not Mathlib. simp alone may leave field arithmetic unchanged. Keep a recursive sum in the form used by the induction hypothesis with change, rewrite that hypothesis, then use grind for algebra. Unfolding every occurrence of sum into foldr can prevent a rewrite from matching.',
            'syntax': packet['verification_contract']['proof_language']}


def review_grounding(critique, state):
    proposal = state['proposal']
    sources = [proposal.get('claim', ''), proposal.get('proof', ''), body(proposal)]
    sources += [entry['message'] for entry in diagnostics(state.get('verification') or {})]
    normalized = [' '.join(text.split()) for text in sources]
    return {'items': [{'gap_id': gap['gap_id'],
                       'excerpt_located': bool(gap.get('claim_excerpt', '').strip()) and
                           any(' '.join(gap['claim_excerpt'].split()) in source for source in normalized)}
                      for gap in critique.get('gaps', [])],
            'note': 'An exact excerpt locates the objection; it does not prove the reviewer is correct. Unlocated excerpts need clarification. Lean remains the authority on formal correctness.'}
