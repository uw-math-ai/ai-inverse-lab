"""Host-side closing of leftover subgoals before a failed proof is returned to the agent.

When Lean reports an unsolved goal or a failing single-line tactic, the host tries a fixed
closer at that spot. A changed proof is kept only if Lean verifies it, or if it removes the
targeted error without adding new ones. The submitted proof is preserved separately, and
every change is recorded, so a verified result always states which lines the host added.
"""
from copy import deepcopy
import json
import re

from .lean_input import prepare_certificate

CLOSER = 'first | rfl | omega | grind | simp_all'

_TACTIC_LINE = re.compile(r'^(simp|simpa|simp_all|rw|exact|apply|refine|rfl|omega|grind|constructor|'
                          r'assumption|trivial|dsimp|show|change)\b')
_INLINE_BY = re.compile(r'^(?P<head>.*:= by )(?P<tactic>[^\n]+)$')


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(' '))


def lean_errors(result: dict) -> list[dict]:
    output = (result.get('compiler') or {}).get('output') or ''
    errors = []
    for line in output.splitlines():
        line = line.strip()
        if not line.startswith('{'):
            continue
        try:
            message = json.loads(line)
        except ValueError:
            continue
        if message.get('severity') == 'error':
            errors.append(message)
    return errors


def open_goals_only(result: dict) -> bool | None:
    """True when Lean elaborated the proof and only left goals open; None if Lean never ran."""
    if not (result.get('compiler') or {}).get('output'):
        return None
    errors = lean_errors(result)
    return bool(errors) and all(str(e.get('data', '')).startswith('unsolved goals') for e in errors)


def _close_block(lines: list[str], i: int) -> list[str] | None:
    """Append the closer at the end of the tactic block opened on line i."""
    nxt = next((j for j in range(i + 1, len(lines)) if lines[j].strip()), None)
    if nxt is None:
        body_indent, end = _indent(lines[i]) + 2, len(lines)
    else:
        if _indent(lines[nxt]) > _indent(lines[i]):
            body_indent = _indent(lines[nxt])
        else:
            # Continuation line, e.g. "    = rhs := by" under "have h :": the body is deeper
            # than the statement start, which is the nearest earlier line indented less.
            start = next((k for k in range(i, -1, -1) if _indent(lines[k]) < _indent(lines[nxt])), None)
            if start is None:
                return None
            body_indent = _indent(lines[nxt])
        end = nxt
        while end < len(lines) and (not lines[end].strip() or _indent(lines[end]) >= body_indent):
            end += 1
        while end > i + 1 and not lines[end - 1].strip():
            end -= 1
    return lines[:end] + [' ' * body_indent + 'all_goals ' + CLOSER] + lines[end:]


def _replace_tactic(lines: list[str], i: int) -> list[str] | None:
    line = lines[i]
    inline = _INLINE_BY.match(line)
    if inline and not inline['tactic'].rstrip().endswith(('by', '=>', 'with')):
        return lines[:i] + [f"{inline['head']}first | ({inline['tactic'].strip()}) | {CLOSER.removeprefix('first | ')}"] + lines[i + 1:]
    nxt = next((j for j in range(i + 1, len(lines)) if lines[j].strip()), None)
    single = nxt is None or _indent(lines[nxt]) <= _indent(line)
    if single and _TACTIC_LINE.match(line.strip()) and not line.rstrip().endswith(('by', '=>', 'with', ':=')):
        return lines[:i] + [' ' * _indent(line) + f'first | ({line.strip()}) | {CLOSER.removeprefix("first | ")}'] + lines[i + 1:]
    return None


def candidate(text: str, number: int, message: str) -> str | None:
    lines = text.splitlines()
    if type(number) is not int or not 1 <= number <= len(lines):
        return None
    i = number - 1
    edited = _close_block(lines, i) if message.startswith('unsolved goals') else _replace_tactic(lines, i)
    return '\n'.join(edited) if edited else None


def error_sites(result: dict) -> list[tuple[int, str]]:
    """Proof-relative (line, message) for every Lean error, anchored on the reported first error."""
    feedback = result.get('repair_feedback') or {}
    first = feedback.get('proof_line')
    if feedback.get('category') != 'proof_obligation' or type(first) is not int:
        return []
    errors = sorted((e for e in lean_errors(result) if isinstance(e.get('pos'), dict)),
                    key=lambda e: (e['pos'].get('line', 0), e['pos'].get('column', 0)))
    message = str(feedback.get('local_context') or '')
    if not errors or not str(errors[0].get('data', '')).startswith(message[:40]):
        return [(first, message)]
    offset = errors[0]['pos']['line'] - first
    return [(e['pos']['line'] - offset, str(e.get('data', ''))) for e in errors]


def auto_close(proposal: dict, result: dict, check, max_checks: int = 8) -> tuple[dict, dict, list[dict]]:
    """Return (proposal, result, trail). ``check(proposal)`` runs the real Lean verifier."""
    if result.get('status') == 'verified' or not proposal.get('certificate'):
        return proposal, result, []
    try:
        text, _ = prepare_certificate(proposal['certificate'])
    except ValueError:
        return proposal, result, []
    current, current_result, trail, tried = proposal, result, [], set()
    while len(trail) < max_checks:
        improved = False
        for number, message in error_sites(current_result):
            key = (text, number)
            if key in tried or len(trail) >= max_checks:
                continue
            tried.add(key)
            edited = candidate(text, number, message)
            if edited is None:
                continue
            attempt = deepcopy(current)
            attempt['certificate'] = {**attempt['certificate'], 'proof': edited, 'steps': None}
            checked = check(attempt)
            before, after = len(lean_errors(current_result)), len(lean_errors(checked))
            kept = checked.get('status') == 'verified' or bool(lean_errors(checked) and after < before)
            trail.append({'proof_line': number, 'error': message[:200], 'status': checked.get('status'),
                          'errors_before': before, 'errors_after': after, 'kept': kept})
            if kept:
                current, current_result, text = attempt, checked, edited
                improved = True
                break
        if not improved or current_result.get('status') == 'verified':
            break
    return current, current_result, trail
