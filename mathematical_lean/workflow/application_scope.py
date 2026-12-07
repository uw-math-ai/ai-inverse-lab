"""Conservative scope checks for linear structured lemma applications.

This validates placement and name availability, not Lean types or proof validity.
Applications are inserted at top level; nested proof-local names never escape.
"""
import re


class ApplicationScopeError(ValueError):
    def __init__(self, detail):
        self.detail = detail
        super().__init__(f"Application {detail['result_name']} after step {detail['after_step']}: "
                         f"{detail['reason']} Missing names: {', '.join(detail['missing_names']) or 'none'}. "
                         f"Available names: {', '.join(detail['available_names']) or 'none'}. "
                         f"Eligible later positions: {detail['eligible_later_positions']}.")


def insertion_sites(steps):
    """Only closed top-level boundaries of the supported linear fragment qualify."""
    names, sites = set(), []
    pending = None
    uncertain = False
    terminal = False
    for offset, step in enumerate(steps):
        indent = step['indent']
        following = steps[offset + 1]['indent'] if offset + 1 < len(steps) else 0
        tactic, args = step['tactic'], step['arguments'].strip()
        if indent == 0:
            if tactic in ('apply', 'refine', 'constructor'):
                uncertain = True
            if tactic == 'intro':
                names.update(args.split())
            if tactic == 'have':
                match = re.match(r'([A-Za-z][A-Za-z0-9_₁₂]*)\s*(?::|:=)', args)
                if match:
                    if following > 0:
                        pending = match.group(1)
                    elif ':=' in args and not args.endswith('by'):
                        names.add(match.group(1))
                    else:
                        uncertain = True
            if tactic in ('exact', 'grind', 'rfl', 'assumption'):
                terminal = True
        if following == 0 and pending:
            names.add(pending)
            pending = None
        reason = ('Application would interrupt an unfinished proof block' if following > 0 else
                  'Placement after branching or unsupported binding requires a simpler linear plan' if uncertain else
                  'Application follows a goal-closing tactic; place it before that tactic' if terminal else '')
        sites.append({'after_step': offset + 1, 'available_names': sorted(names), 'reason': reason})
    return sites


def validate_application(application, sites, required_names, earlier_results):
    index = application['after_step']
    site = sites[index - 1]
    available = set(site['available_names']) | earlier_results
    missing = sorted(required_names - available)
    collision = application['result_name'] in available
    reason = site['reason'] or ('Result name would shadow an existing local; choose a fresh name' if collision else
                               'Referenced facts or scalars are not available at this position' if missing else '')
    if reason:
        later = [s['after_step'] for s in sites[index:] if not s['reason']
                 and required_names <= set(s['available_names']) | earlier_results
                 and application['result_name'] not in set(s['available_names']) | earlier_results]
        raise ApplicationScopeError({'result_name': application['result_name'], 'after_step': index,
            'reason': reason, 'missing_names': missing, 'available_names': sorted(available),
            'eligible_later_positions': later,
            'scope': 'Static placement check only; Lean must verify the completed proof.'})


def place_applications(steps, applications, parent_packet):
    """Move only misplaced applications; never change mathematical arguments or proofs."""
    from copy import deepcopy
    from .conjecture_statements import render_research_plan
    placed, moves = deepcopy(applications), []
    for _ in range(len(placed) + 1):
        try:
            render_research_plan(steps, placed, parent_packet)
            return placed, moves
        except ApplicationScopeError as exc:
            detail = exc.detail
            current = next(a for a in placed if a['result_name'] == detail['result_name'])
            name, old = current['result_name'], current['after_step']
            target = None
            for later in detail['eligible_later_positions']:
                used_in_steps = any(name in re.findall(r'[A-Za-z][A-Za-z0-9_₁₂]*', s['arguments']) for s in steps[old:later])
                used_in_applications = any(a is not current and name in a['hypothesis_proofs']
                    and (old <= a['after_step'] < later or
                         (a['after_step'] == later and placed.index(a) < placed.index(current))) for a in placed)
                if not used_in_steps and not used_in_applications:
                    target = later
                    break
            if target is None:
                raise
            current['after_step'] = target
            moves.append({'kind': 'scope_placement', 'status': 'placement_adjusted',
                          'result_name': name, 'from_step': old, 'to_step': target,
                          'reason': detail['reason'], 'missing_names': detail['missing_names'],
                          'note': 'Only placement changed; Lean must check types and the final proof.'})
    raise ValueError('No stable application placement found within the bounded assembly pass.')
