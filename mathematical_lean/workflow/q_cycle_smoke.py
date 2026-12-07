"""Bounded live repair check using one retained failed agent proof, not a reference solution."""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

from .benchmarks import load_benchmark
from .credentials import openrouter_key_configured
from .q_campaign_adapter import create_callbacks, ProofProvider
from .q_dependency import CheckedDependencyContext
from .q_proof_memory import checkpoint
from .records import RunLog, write_json
from .verification import verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-campaign', type=Path, required=True)
    parser.add_argument('--attempts', type=int, default=2, choices=(1, 2, 3))
    args = parser.parse_args()
    if not openrouter_key_configured():
        raise RuntimeError('OpenRouter is not configured; no model calls made.')
    old = json.loads((args.source_campaign/'campaign.json').read_text(encoding='utf-8'))
    target = 'q-finite-sum-swap'
    packet = load_benchmark(target)
    prerequisites = [r for r in old['certificate_records'] if r['target_id'] == 'q-finite-sum-linear']
    provider = ProofProvider()
    checks = provider(prerequisites)['checks']
    context = CheckedDependencyContext(packet, checks)
    retained = [r for r in old['certificate_records'] if r['target_id'] == target][-1]
    checked = verify(retained['proposal'], packet, context=context)
    if checked['status'] != 'failed':
        raise RuntimeError('This smoke check requires a retained proof reaching Lean with an open obligation.')
    folder = RunLog(Path(__file__).parent/'runs', 'proof-cycle-check').path
    seed = RunLog(folder/'attempts', 'historical-replay')
    write_json(seed.path/'manifest.json', {'benchmark': packet,
               'origin': 'Historical agent candidate rechecked locally; zero new model calls.',
               'original_run': retained.get('source_run')})
    checkpoint(seed, packet, {'proposal': retained['proposal'], 'verification': checked}, 'historical_replay')
    prior = [{'iteration': 0, 'target_id': target, 'run_dir': str(seed.path),
              'status': 'replayed', 'summary': checked['summary']}]
    config = {'backend': 'openrouter', 'model': 'openai/gpt-5.1', 'max_output_tokens': 16000}
    attempt, _ = create_callbacks(config, folder)
    deadline = (datetime.now(timezone.utc)+timedelta(minutes=15)).isoformat()
    outcomes = []
    calls = 0
    for number in range(1, args.attempts+1):
        request = {'iteration': number, 'target_id': target, 'strategy': 'repair',
                   'previous_attempts': prior, 'verified_certificates': prerequisites,
                   'campaign_dir': str(folder), 'max_model_calls': 3,
                   'remaining_model_calls': args.attempts*3-calls, 'deadline': deadline}
        write_json(folder/f'{number:03d}.request.json', request)
        outcome = attempt(request)
        calls += outcome['model_calls']
        outcomes.append(outcome)
        write_json(folder/f'{number:03d}.result.json', outcome)
        prior.append({'iteration': number, 'target_id': target, **outcome})
        summary = {'target': target, 'provenance': 'Live model repair of a historical failed agent proof, with its checked linearity prerequisite; no reference solution supplied.',
                   'max_attempts': args.attempts, 'model_calls': calls,
                   'verified': outcome['verification'].get('status') == 'verified',
                   'attempts': [{k: r.get(k) for k in ('roles', 'model_calls', 'status', 'run_dir', 'summary', 'repair_cycle')} for r in outcomes]}
        write_json(folder/'cycle-summary.json', summary)
        if summary['verified'] or outcome['status'] == 'provider_error':
            break
    lines = ['# Live proof repair cycle check', '', summary['provenance'], '',
             f"Target: `{target}`. Verified: **{summary['verified']}**. New model calls: **{calls}**.", '',
             'The seed was a failed proof from the previous campaign. It was rechecked in Lean before being supplied as memory. The original campaign and its 30-iteration cap were unchanged.', '',
             '| Attempt | Roles | Lean result | Evidence |', '| --- | --- | --- | --- |']
    for number, result in enumerate(outcomes, 1):
        native = Path(result['run_dir']).relative_to(folder).as_posix()
        lines.append(f"| {number} | {', '.join(result['roles'])} | {result['verification'].get('status', 'not reached')} | [record]({native}/report.md) · [memory]({native}/repair-memory.json) · [changes]({native}/revision-evidence.json) |")
    (folder/'report.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    print(json.dumps({'report': str(folder/'report.md'), **summary}, indent=2))


if __name__ == '__main__':
    main()
