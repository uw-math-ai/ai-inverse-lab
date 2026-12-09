"""Ablation of the 2026-12-07 algorithm campaign: the three hard steps are withheld.

The 2026-12-07 campaign (q_algorithm_campaign) supplied 41 checked theorems, including
first-hit renewal, the single forcing step and the propagation induction, and asked the
agents only for the recovery/assembly proofs on top. This campaign removes those three
steps (the whole Renewal and Forcing modules and ``propagation_invariant_of_step``) from
the supplied library. The agents must prove them, then the observed-data moment
invariant, which the earlier agents obtained by calling the withheld lemmas.

Supplied: finite-sum algebra, ordinary-moment facts (orders zero/one, right recurrence,
symmetry), structural forcing-list bookkeeping, and the midpoint lemma. Reference proofs
of every campaign target are withheld from prompts.
"""
from copy import deepcopy
from pathlib import Path
import inspect
import re

from .lean_input import strip_comments
from .q_obligations import packet as original_packet, specification_source
from .records import digest
from .q_zero_forcing import recover, boundary_moments, forcing_sequence

PREFIX = 'q-hardstep-'
# id: (obligation providing the exact goal statement, campaign dependencies)
NODES = {
    'q-hardstep-first-hit-renewal': ('q-first-hit-renewal', []),
    'q-hardstep-boundary-renewal': ('q-boundary-renewal', ['q-hardstep-first-hit-renewal']),
    'q-hardstep-cross-recovery': ('q-cross-recovery', []),
    'q-hardstep-forcing-step': ('q-single-forcing-step', ['q-hardstep-cross-recovery']),
    'q-hardstep-propagation': ('q-propagation-invariant', ['q-hardstep-forcing-step']),
    'q-hardstep-moments': ('q-recovered-moment-invariant', ['q-hardstep-boundary-renewal', 'q-hardstep-propagation']),
}
IDS = tuple(NODES)
MAIN_ID = 'q-hardstep-moments'
ROOT = Path(__file__).with_name('lean')

WITHHELD = (
    # HiddenQRenewal.lean
    'renewal_sum_map', 'renewal_sum_fin_succ', 'renewal_sum_split', 'renewal_occupancy_one',
    'first_hit_renewal', 'boundary_renewal',
    # HiddenQForcing.lean
    'isolate_nonzero', 'knownRow_eq', 'crossRecovery_of_prerequisites', 'forcing_row_equation',
    'singleForcingStep_of_prerequisites', 'finite_sum_support', 'finite_sum_congr',
    'cross_recovery', 'single_forcing_step',
    # HiddenQPropagation.lean: the induction and everything the 2026-12-07 campaign also withheld
    'propagation_invariant_of_step', 'propagation_invariant',
    'recovered_moment_invariant_of', 'recovered_moment_invariant', 'recovered_reconstruction_of',
    'summed_midpoint_bound_of', 'summed_midpoint_bound', 'recovered_error_bound_of',
    'full_recovery_of_reconstruction', 'hidden_q_recovery_of', 'hidden_q_recovery',
)

RESEARCH_QUESTION = ('Prove the hard steps of the zero-forcing hidden-q recovery yourself: the first-hit '
                     'renewal identity, correctness of the observed boundary-moment table, the single '
                     'forcing step, its induction along a forcing list, and finally that the implemented '
                     'reconstruction has correct moments from exact observations.')


def supplied_library():
    pieces = [(ROOT / name).read_text(encoding='utf-8') for name in ('HiddenQFiniteSums.lean', 'HiddenQMoments.lean')]
    propagation = strip_comments((ROOT / 'HiddenQPropagation.lean').read_text(encoding='utf-8'))
    prefix = propagation.split('theorem recovered_moment_invariant_of', 1)[0]
    before, rest = prefix.split('theorem propagation_invariant_of_step', 1)
    after = 'theorem recovered_contains' + rest.split('theorem recovered_contains', 1)[1]
    midpoint = propagation.split('theorem midpoint_error', 1)[1].split('theorem summed_midpoint_bound_of', 1)[0]
    pieces.append(before + after + '\ntheorem midpoint_error' + midpoint + '\nend MathAILab.HiddenQProof\n')
    clean = '\n'.join(strip_comments(p) for p in pieces)
    clean = '\n'.join(line for line in clean.splitlines()
                      if not line.startswith('import ') and not line.startswith('#'))
    names = set(re.findall(r'\btheorem\s+(\w+)', clean))
    leaked = names & set(WITHHELD)
    if leaked:
        raise ValueError('Withheld proofs entered the supplied library: ' + ', '.join(sorted(leaked)))
    return clean


def supplied_theorem_names():
    return re.findall(r'\btheorem\s+(\w+)', supplied_library())


def packet(identifier):
    original, dependencies = NODES[identifier]
    result = deepcopy(original_packet(original))
    library = supplied_library()
    definitions = specification_source()
    headers = []
    for match in re.finditer(r'\btheorem\s+(\w+)([\s\S]*?)(?=\s:=)', library):
        name = match[1]
        if name.startswith(('sum_', 'finRange_')):
            continue  # Goal-shaped constants below have fully explicit binders.
        headers.append({'name': 'MathAILab.HiddenQProof.' + name,
                        'declaration': 'theorem ' + name + match[2],
                        'origin': 'Supplied assistant-developed library; recompiled with each candidate.'})
    names = re.findall(r'\btheorem\s+(\w+)', library)
    extra = names + ['MathAILab.HiddenQProof.' + name for name in names]
    result.update(id=identifier, theorem_name='MathAILab.Agent' + result['theorem_name'].split('Checked')[-1],
                  dependency_ids=dependencies, proof_dependencies=dependencies,
                  is_main=identifier == MAIN_ID, research_family='hard-step-ablation-campaign',
                  supplied_library=headers, supplied_library_sha256=digest(library),
                  prompt_specification=definitions, research_question=RESEARCH_QUESTION,
                  algorithm_source='\n\n'.join(inspect.getsource(fn) for fn in (forcing_sequence, boundary_moments, recover)),
                  context_note=('The algorithm definitions and a reduced foundational library are supplied: finite-sum '
                                'algebra, ordinary-moment facts and forcing-list bookkeeping. The renewal identity, '
                                'the forcing-step identities and the propagation induction are NOT supplied; prove '
                                'them as campaign targets. Reference proofs of every target are withheld.'))
    contract = result['verification_contract']
    contract.update(target_id=identifier, specification=definitions + '\n' + library + '\nopen MathAILab.HiddenQProof\n',
                    theorem_name=result['theorem_name'], dependency_ids=dependencies, proof_parser='lean-ast-v1')
    contract['proof_language']['validation'] = ('Lean parses tactic and term boundaries. The host supplies the theorem '
        'wrapper; Lean elaborates term names and checks the proof. Only the closed supported tactic syntax is '
        'allowed; unsafe commands remain forbidden.')

    def available(words):
        return {w for w in words if not w.startswith(('MathAILab.Checked', 'MathAILab.Agent'))
                and w.split('.')[-1] not in WITHHELD}
    contract['trusted_extra_identifiers'] = sorted(available(contract['trusted_extra_identifiers']) | set(extra))
    contract['proof_language']['allowed_identifiers'] = sorted(available(contract['proof_language']['allowed_identifiers']) | set(extra))
    return result


def catalog():
    return [{'id': key, 'title': packet(key)['title'], 'dependencies': list(value[1]),
             'is_main': key == MAIN_ID} for key, value in NODES.items()]


def campaign_config(improved: bool = False):
    """Same model settings as the 2026-12-07 campaign; only the targets and library differ.

    ``improved`` turns on the two workflow changes made after the first ablation run:
    host-side closing of leftover subgoals, and no strategy reset (plus two extra tries)
    while the latest proof fails only on open goals.
    """
    from .q_campaign_adapter import contract_identity
    extra = {'auto_close_subgoals': True, 'progress_aware_reset': True,
             'previous_run': 'q-hardstep-ablation-20-20261209T020718'} if improved else {}
    return {**extra,
        'backend': 'openrouter', 'model': 'openai/gpt-5.1', 'max_output_tokens': 16000,
        'reasoning_effort': 'medium', 'keep_awake': True,
        'target_ids': list(IDS),
        'target_contracts': {key: contract_identity(packet(key)) for key in IDS},
        'research_question': RESEARCH_QUESTION,
        'supplied_theorems': supplied_theorem_names(),
        'withheld_theorems': list(WITHHELD),
        'ablation_of': 'q-recover-algorithm-20-20261207T005107',
        'provenance': ('Ablation of the 2026-12-07 campaign. The known Python algorithm, its unchanged Lean definitions '
                       'and a reduced assistant-developed library are supplied. Renewal, the single forcing step and '
                       'the propagation induction are withheld and are agent targets.'),
        'review_reasoning_effort': 'low', 'review_max_output_tokens': 8000,
    }
