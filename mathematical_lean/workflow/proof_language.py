"""Shared, explicit language contract for model prompts and the Lean gate."""
import re

VERSION = 9
# Constructor/recursor alternatives accepted by the structural tactics below.
# They are syntax labels, not a permission to call arbitrary named tactics.
BRANCH_LABELS = frozenset("nil cons zero succ ind mk intro inl inr some none true false refl head tail left right".split())
ALLOWED_WORDS = frozenset("""
intro intros have let show from by exact apply refine simpa simp simp_all only
rw rfl constructor funext calc at using all_goals assumption trivial change dsimp
grind first next case obtain rcases with h₁ h₂
induction cases generalizing rename_i subst revert by_cases if then else _
a b c d y u v ha hc hd h1 h2 hy
K inst V B h rate q observed hh data x hx hxdata q₁ q₂
oneStepReturn recoverPotential RecoveryGoal FullObservationGoal
MathAILab.oneStepReturn MathAILab.recoverPotential MathAILab.RecoveryGoal
MathAILab.FullObservationGoal
MathAILab.AffineGoal AffineGoal
Eq Eq.refl Eq.symm Eq.trans congrArg congrFun And.intro Or.inl Or.inr this
True False True.intro False.elim fun
""".split()) | BRANCH_LABELS
# Binding one of these names must never make a command executable.
FORBIDDEN_WORDS = frozenset("""
sorry admit sorryAx axiom axioms constant opaque theorem def abbrev example
import namespace end section variable variables universe universes
set_option option open export include omit attribute instance deriving
syntax macro macro_rules elab elab_rules initialize builtin_initialize
unsafe partial mutual termination_by decreasing_by run_tac run_elab
native_decide eval trace run_meta by_elab elabTerm do return IO Lean Meta Elab
""".split())
WORDS = re.compile(r"[^\W\d]\w*'*(?:\.[^\W\d]\w*'*)*", re.UNICODE)
SAFE_CHARACTERS = re.compile(r"[A-Za-z0-9_'\s.,:(){}\[\]=+*/<>!?|;^\-₁₂→←↔≠≤≥∀∃λ⟨⟩·∧∨¬×]*\Z")
LOCAL_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_₁₂]*'*\Z")
_NAME = r"[A-Za-z][A-Za-z0-9_₁₂]*'*"
_BINDER = rf"(?:{_NAME}|_)"
_LABEL = "(?:" + "|".join(sorted(BRANCH_LABELS)) + ")"
_BRANCH_HEADER = rf"(?:(?:case\s+)?{_LABEL}(?:\s+{_BINDER})*\s*=>|next(?:\s+{_BINDER})*\s*=>)"
NAMED_ARGUMENT = re.compile(rf"\(\s*({_NAME})\s*:=")
# Check the first tactic after a branch arrow too. Do not treat arbitrary `=>`
# as a tactic boundary: `exact fun x => hypothesis` is an ordinary term.
TACTIC_HEAD = re.compile(rf"(?=(?:^|[\n;|·]|\b(?:by|all_goals|first)\b)\s*(?:{_BRANCH_HEADER}\s*)?[>(]*\s*({_NAME}))")


def tactic_heads(proof: str) -> set[str]:
    """Find tactic heads, excluding a narrow ordinary term-continuation form.

    A `have h := term`, typed `have`, or `let` may put application
    arguments on more-indented following lines. Those argument positions are
    terms, not tactics. We never exempt a block containing `by`, tactic
    separators, bullets, or constructor alternatives: nested tactic blocks
    retain the same closed-language checks. Lean still checks the whole term.
    """
    lines = proof.splitlines(keepends=True)
    offsets = []
    offset = 0
    for line in lines:
        offsets.append(offset)
        offset += len(line)
    term_heads = set()
    for index, line in enumerate(lines):
        header = re.match(rf"([ \t]*)(?:have|let)\s+{_NAME}\s*(?=:)", line)
        if not header:
            continue
        indentation = len(header[1].expandtabs(8))
        end = index + 1
        while end < len(lines):
            following = lines[end]
            leading = len(following)-len(following.lstrip(' \t'))
            if following.strip() and len(following[:leading].expandtabs(8)) <= indentation:
                break
            end += 1
        declaration = ''.join(lines[index:end])
        # Find the declaration's assignment, not a named argument inside its
        # type. This also admits typed, multiline have statements. An unmatched
        # delimiter fails closed; no attempt is made to parse arbitrary Lean.
        stack = []
        assignment = None
        pairs = {')':'(', ']':'[', '}':'{', '⟩':'⟨'}
        for position in range(header.end(), len(declaration)):
            char = declaration[position]
            if char in '([{⟨':
                stack.append(char)
            elif char in pairs:
                if not stack or stack.pop() != pairs[char]:
                    break
            elif not stack and declaration[position:position+2] == ':=':
                assignment = position+2
                break
        if assignment is None:
            continue
        # A multiline type before `:= by` is not a tactic block. Classify only
        # that prefix; the proof after `by` keeps the ordinary tactic guard.
        type_prefix = declaration[header.end():assignment-2]
        if (type_prefix.lstrip().startswith(':') and
                not re.search(r'\b(?:by|have|let)\b|[;|·]', type_prefix)):
            for row in range(index+1, end):
                first = re.match(rf"[ \t]*\(*[ \t]*({_NAME})", lines[row])
                if first and offsets[row]+first.start(1) < offsets[index]+assignment-2:
                    term_heads.add(offsets[row]+first.start(1))
        term = declaration[assignment:]
        if (end == index+1 or not re.match(rf"\s*\(*\s*{_NAME}\b", term)
                or re.search(r'\bby\b|[;|·]', term)
                or re.search(r'\b(?:by|have|let)\b|[;|·]', declaration[header.end():assignment-2])
                or re.search(r'^\s*(?:case|next|cases|induction)\b', term, re.M)):
            continue
        for row in range(index+1, end):
            first = re.match(rf"[ \t]*\(*[ \t]*({_NAME})", lines[row])
            # A continued type annotation is also a term, e.g. `have h :\n
            #   n = m := ...`; the guards above exclude nested tactic syntax.
            if first and offsets[row]+first.start(1) >= offsets[index]+header.end():
                term_heads.add(offsets[row]+first.start(1))
    return {match[1] for match in TACTIC_HEAD.finditer(proof) if match.start(1) not in term_heads}


def _simple_names(text: str) -> set[str]:
    tokens = text.strip().split()
    return set(tokens)-{'_'} if tokens and all(token=='_' or LOCAL_NAME.fullmatch(token) for token in tokens) else set()


def referenced_words(proof: str) -> set[str]:
    """Exclude only named-argument label occurrences from identifier lookup.

    A label is not a new local binding. The same spelling elsewhere must still
    pass the normal allowlist. The verifier scans forbidden words independently,
    before calling this function, so labels cannot hide dangerous identifiers.
    """
    label_spans = {match.span(1) for match in NAMED_ARGUMENT.finditer(proof)}
    result = set()
    for match in WORDS.finditer(proof):
        if match.span() in label_spans:
            continue
        word = match.group()
        if word in {'mp', 'mpr', 'symm', 'trans', 'resolve_left', 'resolve_right', 'Nodup'} and re.search(r'\)\s*\.\s*$', proof[:match.start()]):
            if word == 'Nodup':
                result.add('List.Nodup')
            continue
        # Closed logical projections require their receiver to pass the normal
        # gate. They do not authorize arbitrary suffixes or unknown receivers.
        while (word not in {'Eq.symm', 'Eq.trans', 'Ne.symm', 'Or.resolve_left', 'Or.resolve_right'}
               and word.rsplit('.', 1)[-1] in {'mp', 'mpr', 'symm', 'trans', 'resolve_left', 'resolve_right'} and '.' in word):
            word = word.rsplit('.', 1)[0]
        if word.endswith('.Nodup') and word != 'List.Nodup':
            result.add('List.Nodup')
            word = word.removesuffix('.Nodup')
        result.add(word)
    return result


def _tuple_names(text: str) -> set[str]:
    """Bind only the supported nested tuple pattern, not arbitrary Lean terms."""
    if any(c not in "⟨⟩," and not (c.isalnum() or c in "_'" or c.isspace()) for c in text):
        return set()
    depth = 0
    for char in text:
        depth += (char == '⟨') - (char == '⟩')
        if depth < 0:
            return set()
    if depth:
        return set()
    return _simple_names(re.sub('[⟨⟩,]', ' ', text))


def introduced_names(proof: str) -> set[str]:
    """Recognize bounded binder syntax; Lean still checks actual binding/scope."""
    names = set()
    for match in re.finditer(r"\b(?:intros?|rename_i)\s+([^\n;]+)", proof):
        names.update(_simple_names(match[1]))
    for match in re.finditer(r"\b(?:have|let)\s+([A-Za-z][A-Za-z0-9_₁₂]*'*)\s*(?::|\()", proof):
        names.add(match[1])
    for match in re.finditer(rf"\(\s*({_BINDER}(?:\s+{_BINDER})*)\s*:(?!=)", proof):
        names.update(_simple_names(match[1]))
    for match in re.finditer(rf"∀\s+({_BINDER}(?:\s+{_BINDER})*)\s*(?:,|:(?!=))", proof):
        names.update(_simple_names(match[1]))
    for match in re.finditer(rf"\bby_cases\s+({_NAME})\s*:", proof):
        names.add(match[1])
    for match in re.finditer(rf"\bfun\s+({_BINDER}(?:\s+{_BINDER})*)\s*(?::[^\n=>]*)?=>", proof):
        names.update(_simple_names(match[1]))
    # Alternatives must use a known constructor/recursor label. A purported
    # unknown label cannot whitelist itself or the body following it.
    for match in re.finditer(rf"(?:\||\bcase\s+)\s*{_LABEL}\b\s*([^\n=>]*)=>", proof):
        names.update(_simple_names(match[1]))
    for match in re.finditer(r"\bnext\s+([^\n=>]*)=>", proof):
        names.update(_simple_names(match[1]))
    for match in re.finditer(r"\brcases\s+[^\n;]+?\s+with\s+(⟨[^\n;]+⟩)", proof):
        names.update(_tuple_names(match[1]))
    for match in re.finditer(r"\b(?:obtain|have)\s+(⟨[^\n;]+⟩)\s*(?::|:=)", proof):
        names.update(_tuple_names(match[1]))
    return names - FORBIDDEN_WORDS


def public_language() -> dict:
    return {"version": VERSION, "allowed_identifiers": sorted(ALLOWED_WORDS),
            "local_names": "Simple names, including trailing apostrophes, introduced by intro/intros/have/let/rename_i/by_cases, simple fun binders, constructor branches, next, and nested tuple rcases/obtain/have patterns are allowed; Lean checks binding and scope. Wildcard binders do not create local names. Constructor labels are a closed list, not arbitrary tactic names.",
            "library": "Lean core only, not Mathlib. Do not invent field lemma names. grind is available for field and propositional reasoning.",
            "syntax": "Lean 4 tactic body or structured steps. induction/cases with constructor branches, induction ... using a trusted recursor, generalizing, rename_i, by_cases h : proposition, tuple destructuring, logical negation (¬), and if/then/else are supported. Named arguments such as (l := xs) are syntax labels, not global names. Inferred arguments and wildcard binders (_) are supported; Lean must solve every proof goal. Typed or untyped have/let assignments may continue ordinary term arguments on more-indented lines, including parentheses. Logical .mp/.mpr/.symm projections require an allowed receiver; list .Nodup also requires the trusted List.Nodup definition. Keep sibling tactics at the same indentation and indent child proofs or term continuations. An optional outer by and ordinary comments are normalized and recorded before checking. simpa ... using is supported.",
            "additional_syntax": "Typed local-function binders, forall binders and product types (×) are supported. Logical .trans/.resolve_left/.resolve_right projections require an allowed receiver. Lean checks types and scope; these forms do not authorize new tactics.",
            "restrictions": "No imports, commands, strings, new axioms, unresolved proof holes, or executable metaprogramming. Comments are removed before the same closed-language gate; they cannot enable commands."}
