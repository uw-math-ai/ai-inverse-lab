"""Conservative application of the existing ordinal rubric to graph research records."""
from .agent_evaluation import RUBRIC
from .records import digest


def assess(record, retrospective=True):
    proposal = record.get('proposal') or {}
    review = record.get('review') or {}
    proof_attempted = bool(proposal.get('theorem') and any(proposal.get('proof_steps', [])))
    critique_recorded = bool(review.get('assessment'))
    return {
        'rubric': RUBRIC['version'], 'retrospective': retrospective,
        'record_sha256': digest({'proposal': proposal, 'review': review, 'tests': record.get('tests', [])}),
        'CA': {'score': int(proof_attempted), 'maximum': 3, 'provisional': True,
               'rationale': 'Proof argument recorded; no independent complete-proof validation or confirmed repair.' if proof_attempted else 'No proof argument recorded.'},
        'SA': {'score': int(critique_recorded), 'maximum': 3, 'provisional': True,
               'rationale': 'Critique recorded; its mathematical findings have not been independently adjudicated.' if critique_recorded else 'No critique recorded.'},
        'FA': {'status': 'not_run', 'reason': 'Graph research did not invoke a formalizer.'},
        'Lean': {'status': 'not_run', 'score': None, 'reason': 'No executable formal graph target was supplied.'},
        'limits': 'A score of 1 records an attempt, not correctness. Exact graph calculations do not raise proof or critique scores. No scores 2 or 3 without the required independent evidence.'}
