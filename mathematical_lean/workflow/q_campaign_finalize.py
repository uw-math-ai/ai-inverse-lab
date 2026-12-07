"""Independently recheck a completed campaign and produce its final analysis (no API calls)."""
from collections import Counter
from datetime import datetime, timezone, timedelta
import argparse
import json
from pathlib import Path
import time

from .q_campaign import campaign_lock, _refresh, _save, now
from .q_campaign_adapter import ProofProvider


def finalize(directory):
    directory = Path(directory).resolve()
    with campaign_lock(directory):
        state = json.loads((directory/'campaign.json').read_text(encoding='utf-8'))
        if state['status'] in ('ready', 'running'):
            raise RuntimeError('Campaign has not finished.')
        original_status = state['status']
        previous = set(state['verified_targets'])
        provider = ProofProvider(state['config'].get('target_contracts'), state['config'].get('target_ids'))
        _refresh(state, provider)
        main = next(row['id'] for row in state['targets'] if row['is_main'])
        full = main in provider.checks
        if original_status == 'succeeded' and not full:
            state.update(status='failed', stop_reason='post_run_recheck_failed')
        exports = {}
        for key, check in provider.checks.items():
            relative = 'checked-proofs/'+key+'.lean'
            path = directory/relative
            path.parent.mkdir(exist_ok=True)
            path.write_text(check['receipt']['source'], encoding='utf-8')
            exports[key] = relative
        statuses = Counter(a.get('verification_status') or 'no completed check' for a in state['attempts'])
        unresolved = [row['id'] for row in state['targets'] if row['status'] != 'verified']
        findings = [
            ('The agents produced a proof of the exact full recovery target, independently rechecked with all supplied and agent-proved prerequisites.' if full else
             'The agents did not complete the main recovery proof in this campaign. Supporting progress is listed separately.'),
            f"Consumed {state['iterations_reserved']}/{state['max_iterations']} iteration slots; {state['model_calls_reported']} reported model calls and {state['model_calls_charged']} conservatively charged call slots.",
            f"Freshly verified campaign targets: {len(provider.checks)}. Supplied foundational theorems: {len(state['config'].get('supplied_theorems', []))}; these are not agent discoveries.",
            'Original in-cycle checker outcomes: '+', '.join(f'{key}: {value}' for key,value in sorted(statuses.items()))+'.',
            'This evaluates proof construction for the supplied algorithm and exact-data zero-forcing assumptions. It does not establish Python-to-Lean execution equivalence or noisy-data stability.',
        ]
        state['post_run_audit'] = {'checked_at': now(), 'additional_verified_targets': sorted(set(provider.checks)-previous),
            'model_calls_added': 0, 'iteration_slots_added': 0, 'proof_exports': exports,
            'note': 'Fresh local Lean replay; no model calls, new proof text, or budget resets. Original iteration outcomes remain in the report.',
            'findings': findings,
            'next_steps': (['Assess the agent-generated proof against the supplied-library provenance before making a claim of independent proof discovery.'] if full else
                           ['Resolve the remaining obligations before claiming full recovery certification: '+', '.join(unresolved)+'.'])}
        _save(directory,state)
        lines = ['# Final q recovery campaign analysis', '', *[text+'\n' for text in findings],
                 '## Target results', '', '| Target | Final status |', '| --- | --- |']
        lines += [f"| {row['id']} | {row['status']} |" for row in state['targets']]
        lines += ['', '## Final attempt', '']
        if state['attempts']:
            last = state['attempts'][-1]
            lines += [f"Iteration {last['iteration']}: `{last['target_id']}`. {last.get('summary','No completed output.')}", '']
        lines += ['## Interpretation', '',
                  'A verified supporting lemma is not a proof of the whole algorithm. The main result is credited only when the fixed main target has a fresh Lean receipt. SA/VA agreement alone is not certification.', '',
                  'This run used supplied foundational mathematics. The reference recovery/assembly proofs were withheld; the report distinguishes provided context from new agent results.', '',
                  '[Detailed workflow, representative outputs, compiler diagnostics and proof exports](report.md)']
        (directory/'analysis.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
        return {'main_verified': full, 'verified_targets': list(provider.checks), 'report': str(directory/'analysis.md')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--wait', action='store_true')
    args = parser.parse_args()
    while args.wait:
        state = json.loads((args.directory/'campaign.json').read_text(encoding='utf-8'))
        if state['status'] not in ('ready','running'):
            break
        if datetime.now(timezone.utc) > datetime.fromisoformat(state['deadline'])+timedelta(minutes=10):
            raise RuntimeError('Runner still marked active after deadline; inspect worker before finalizing.')
        time.sleep(15)
    for retry in range(10):
        try:
            print(json.dumps(finalize(args.directory), indent=2))
            break
        except RuntimeError as exc:
            if not args.wait or 'active runner' not in str(exc) or retry == 9:
                raise
            time.sleep(2)


if __name__ == '__main__':
    main()
