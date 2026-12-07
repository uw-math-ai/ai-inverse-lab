"""Recover q with the implemented algorithm and an explicitly supplied proof library.

Reference proofs of the six campaign targets are withheld. Foundation sources
are compiled as part of every candidate's fixed specification, never assumed.
"""
from copy import deepcopy
from pathlib import Path
import re
import inspect

from .lean_input import strip_comments
from .q_obligations import packet as original_packet, specification_source
from .records import digest
from .q_zero_forcing import recover, boundary_moments, forcing_sequence

NODES = {
    'q-algorithm-moments': ('q-recovered-moment-invariant', []),
    'q-algorithm-reconstruction': ('q-recovered-reconstruction', ['q-algorithm-moments']),
    'q-algorithm-error-sum': ('q-summed-midpoint-bound', []),
    'q-algorithm-error': ('q-recovered-error-bound', ['q-algorithm-reconstruction', 'q-algorithm-error-sum']),
    'q-algorithm-full': ('q-full-recovery', ['q-algorithm-reconstruction']),
    'q-algorithm-main': ('q-hidden-goal-assembly', ['q-algorithm-reconstruction', 'q-algorithm-error', 'q-algorithm-full']),
}
IDS = tuple(NODES)
ROOT = Path(__file__).with_name('lean')


def supplied_library():
    pieces = []
    for filename in ('HiddenQFiniteSums.lean', 'HiddenQMoments.lean', 'HiddenQForcing.lean', 'HiddenQRenewal.lean'):
        pieces.append((ROOT/filename).read_text(encoding='utf-8'))
    propagation = strip_comments((ROOT/'HiddenQPropagation.lean').read_text(encoding='utf-8'))
    # Explicit cutoff: no observed-data reconstruction, error-bound assembly,
    # full-recovery or main-theorem proof can enter the supplied library.
    prefix = propagation.split('theorem recovered_moment_invariant_of', 1)[0]
    order = propagation.split('theorem midpoint_error', 1)[1].split('theorem summed_midpoint_bound_of', 1)[0]
    pieces.append(prefix + '\ntheorem midpoint_error' + order + '\nend MathAILab.HiddenQProof\n')
    clean = '\n'.join(strip_comments(p) for p in pieces)
    clean = '\n'.join(line for line in clean.splitlines()
                      if not line.startswith('import ') and not line.startswith('#'))
    forbidden = ('recovered_moment_invariant_of', 'recovered_reconstruction_of',
                 'summed_midpoint_bound_of', 'summed_midpoint_bound', 'recovered_error_bound_of',
                 'full_recovery_of_reconstruction', 'hidden_q_recovery_of', 'hidden_q_recovery')
    names = re.findall(r'\btheorem\s+(\w+)', clean)
    if set(forbidden) & set(names):
        raise ValueError('A withheld recovery proof entered the supplied foundation.')
    return clean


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
        headers.append({'name': 'MathAILab.HiddenQProof.'+name,
                        'declaration': 'theorem '+name+match[2],
                        'origin': 'Supplied assistant-developed library; recompiled with each candidate.'})
    names = re.findall(r'\btheorem\s+(\w+)', library)
    extra = names + ['MathAILab.HiddenQProof.'+name for name in names]
    result.update(id=identifier, theorem_name='MathAILab.Agent'+result['theorem_name'].split('Checked')[-1],
                  dependency_ids=dependencies, proof_dependencies=dependencies,
                  is_main=identifier=='q-algorithm-main', research_family='algorithm-recovery-campaign',
                  supplied_library=headers, supplied_library_sha256=digest(library),
                  prompt_specification=definitions,
                  research_question='Given the implemented zero-forcing reconstruction, prove recovery of hidden q from exact first-hit observations, its finite-horizon squared-error bound, and full recovery with sufficient observations.',
                  algorithm_source='\n\n'.join(inspect.getsource(fn) for fn in (forcing_sequence, boundary_moments, recover)),
                  context_note='The algorithm definitions and listed foundational lemmas are supplied. The six recovery/assembly proofs are withheld. Prove the focused target using the supplied library and newly checked agent dependencies.')
    contract = result['verification_contract']
    contract.update(target_id=identifier, specification=definitions+'\n'+library+'\nopen MathAILab.HiddenQProof\n',
                    theorem_name=result['theorem_name'], dependency_ids=dependencies, proof_parser='lean-ast-v1')
    contract['proof_language']['validation'] = 'Lean parses tactic and term boundaries. The host supplies the theorem wrapper; Lean elaborates term names and checks the proof. Only the closed supported tactic syntax is allowed; unsafe commands remain forbidden.'
    # Registry names for unproved obligations are not usable theorem constants.
    # Newly proved agent dependencies are added by CheckedDependencyContext.
    def available(names):
        return {name for name in names if not name.startswith(('MathAILab.Checked', 'MathAILab.Agent'))}
    contract['trusted_extra_identifiers'] = sorted(available(contract['trusted_extra_identifiers']) | set(extra))
    contract['proof_language']['allowed_identifiers'] = sorted(available(contract['proof_language']['allowed_identifiers']) | set(extra))
    return result


def catalog():
    return [{'id': key, 'title': packet(key)['title'], 'dependencies': list(value[1]),
             'is_main': key=='q-algorithm-main'} for key, value in NODES.items()]
