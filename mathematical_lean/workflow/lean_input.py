"""Bounded proof rendering. No declarations, tactics or proof facts are invented."""
import re
import textwrap

from .proof_language import LOCAL_NAME


def strip_comments(source: str) -> str:
    """Erase Lean line/nested block comments, preserving separators and newlines."""
    out = list(source)
    i, depth = 0, 0
    while i < len(source):
        pair = source[i:i+2]
        if depth:
            if pair == '/-':
                depth += 1
            elif pair == '-/':
                depth -= 1
            else:
                if source[i] not in '\r\n': out[i] = ' '
                i += 1
                continue
            out[i:i+2] = [' ', ' ']; i += 2
        elif pair == '/-':
            depth = 1; out[i:i+2] = [' ', ' ']; i += 2
        elif pair == '--':
            while i < len(source) and source[i] not in '\r\n':
                out[i] = ' '; i += 1
        elif pair == '-/':
            raise ValueError('Unmatched block-comment terminator in proof.')
        else:
            i += 1
    if depth:
        raise ValueError('Unclosed block comment in proof.')
    return ''.join(out)


def normalize_proof(raw: str) -> tuple[str, list[str]]:
    if not isinstance(raw, str) or not raw.strip() or len(raw) > 16000:
        raise ValueError('Supply a nonempty Lean proof of at most 16000 characters.')
    changes = []
    text = raw.replace('\r\n', '\n').replace('\r', '\n')
    cleaned = strip_comments(text)
    if cleaned != text: changes.append('comments_removed')
    text = textwrap.dedent(cleaned).strip()
    if re.match(r'^by(?:\s|$)', text):
        text = textwrap.dedent(text[2:].lstrip('\n')).strip()
        changes.append('outer_by_removed')
    lines = text.splitlines()
    # A plain intro cannot open a nested proof. Correct the observed single
    # overindented suffix, retaining the relative indentation of all child blocks.
    if len(lines) > 1 and re.fullmatch(r'intros?\s+.+', lines[0]):
        names = lines[0].split()[1:]
        rest = '\n'.join(lines[1:])
        nonblank = [line for line in lines[1:] if line.strip()]
        if (all(LOCAL_NAME.fullmatch(name) for name in names) and nonblank
                and all(line.startswith('  ') for line in nonblank)):
            lines = [lines[0], *textwrap.dedent(rest).splitlines()]
            changes.append('intro_suffix_dedented')
    text = '\n'.join(line.rstrip() for line in lines).strip()
    if not text:
        raise ValueError('The proof contains no tactics after comments and wrapper removal.')
    return text, changes


def render_plan(steps: list[dict], *, strict: bool = False) -> str:
    """The strict form requires each deeper level to belong to a typed have."""
    from .schemas import LeanStep
    if not isinstance(steps, list) or len(steps) > 200:
        raise ValueError('A structured proof must contain at most 200 steps.')
    if not steps: return ''
    steps = [LeanStep.model_validate(step).model_dump() for step in steps]
    lines, previous_indent = [], 0
    for index, step in enumerate(steps):
        tactic, arguments, indent = step['tactic'], step['arguments'].strip(), step['indent']
        if '\n' in arguments or '\r' in arguments:
            raise ValueError(f'Step {index+1}: put each tactic on its own structured step.')
        if tactic in ('grind','rfl','constructor','assumption','omega') and arguments:
            raise ValueError(f'The structured {tactic} step takes no arguments.')
        if tactic == 'intro' and (not arguments or not all(LOCAL_NAME.fullmatch(n) for n in arguments.split())):
            raise ValueError('intro arguments must be simple names separated by spaces.')
        if not lines and indent:
            raise ValueError('The first tactic must have indent 0.')
        if strict and index and indent > previous_indent:
            if indent != previous_indent+1 or not lines[-1].rstrip().endswith(':= by'):
                raise ValueError(f'Step {index+1}: indent may increase by one only after a have proof block.')
        children = index+1 < len(steps) and steps[index+1]['indent'] > indent
        if tactic == 'have' and ':=' not in arguments and ':' in arguments and children:
            arguments += ' := by'
        if strict and arguments.endswith(':= by') and not children:
            raise ValueError(f'Step {index+1}: this have proof block needs child steps.')
        lines.append('  '*indent+tactic+(' '+arguments if arguments else ''))
        previous_indent = indent
    return '\n'.join(lines)


def prepare_certificate(certificate: dict) -> tuple[str, dict]:
    raw, steps = certificate.get('proof'), certificate.get('steps')
    if (raw is None) == (steps is None):
        raise ValueError('Supply exactly one of proof text or structured steps; set the other to null.')
    source = render_plan(steps, strict=True) if steps is not None else raw
    proof, changes = normalize_proof(source)
    return proof, {'input_format':'steps' if steps is not None else 'text',
                   'changes':changes, 'rendered_proof':proof}
