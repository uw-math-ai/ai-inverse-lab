"""Acceptance gate: what model-written Lean text may contain, and which axioms a result may use.

Two layers:

1. ``scan`` runs before anything is compiled. Model text (proofs and statements) may not contain a
   command keyword, so it cannot end the declaration and start a new command (``#eval`` would run code
   inside this container, which holds the provider credential), change notation or options for later
   declarations, add axioms, or use ``sorry``/``native_decide``/meta-programming.
2. After compiling, ``#print axioms`` must list only the three standard axioms. Since Lean 4.29,
   ``native_decide`` adds per-proof axioms named ``<decl>._native.native_decide.ax_*`` (confirmed on
   4.36.0-rc2), so an allowlist, never a denylist, is used.
"""
from __future__ import annotations

import re

ALLOWED_AXIOMS = frozenset({"propext", "Classical.choice", "Quot.sound"})

_WORDS = (
    # commands that would end the current declaration or change later ones
    "theorem", "lemma", "def", "example", "instance", "axiom", "axioms", "namespace", "section", "end",
    "variable", "universe", "attribute", "set_option", "open", "export", "macro", "macro_rules", "syntax",
    "elab", "elab_rules", "notation", "infix", "infixl", "infixr", "prefix", "postfix", "initialize",
    "builtin_initialize", "mutual", "opaque", "abbrev", "structure", "class", "inductive", "noncomputable",
    "private", "protected", "local", "scoped", "include", "omit", "deriving", "import", "module", "prelude",
    # unsound or trust-expanding constructs
    "sorry", "admit", "native_decide", "unsafe", "implemented_by", "extern", "ofReduceBool", "ofReduceNat",
    "trustCompiler", "run_tac", "run_cmd", "run_elab", "run_meta", "by_elab", "decreasing_by_sorry",
)
FORBIDDEN = [(re.compile(r"(?<![A-Za-z0-9_'.])" + re.escape(w) + r"(?![A-Za-z0-9_'])"), f"forbidden word '{w}'")
             for w in _WORDS]
FORBIDDEN += [
    (re.compile(r"#"), "'#' commands are not allowed"),
    # both can span lines, so an unclosed one would swallow the next candidates in a batch
    (re.compile(r'["«»]'), "string literals and «» names are not allowed"),
    (re.compile(r"@\["), "attributes '@[...]' are not allowed"),
    (re.compile(r"\+\s*native"), "'+native' is not allowed"),
    (re.compile(r"(?<![A-Za-z0-9_'])(Lean|IO|System|Std\.Internal)\."), "meta-level namespaces are not allowed"),
    (re.compile(r"\bdebug\."), "debug options are not allowed"),
    (re.compile(r"\bmaxHeartbeats\b|\bmaxRecDepth\b"), "resource options are set by the harness"),
    (re.compile(r"/-|-/"), "block comments are not allowed (they can hide text from the scan)"),
    (re.compile(r"[‪-‮⁦-⁩​-‏﻿]"), "invisible or bidirectional control characters"),
]


def strip_comments(text: str) -> str:
    """Drop everything from `--` to the end of the line, even inside a string literal. ``scan`` and
    ``normalize_proof`` both use this, so the text Lean compiles is exactly the text that was scanned
    (a string such as "--" must not hide the rest of its line from the scan)."""
    return re.sub(r"--[^\n]*", "", text)


def scan_statement(text: str) -> list[str]:
    """Like ``scan``, for binders and conclusions. Those are compiled verbatim, so `--` is not allowed at all."""
    return scan(text) + (["comments are not allowed in statements"] if "--" in str(text) else [])


def scan(text: str) -> list[str]:
    """Reasons the text is rejected before compilation (empty list: allowed)."""
    if not isinstance(text, str):
        return ["not a string"]
    stripped = strip_comments(text)
    reasons = []
    for pat, why in FORBIDDEN:
        if pat.search(stripped) and why not in reasons:
            reasons.append(why)
    if len(text) > 20000:
        reasons.append("longer than 20,000 characters")
    return reasons


def mentions(text: str, name: str) -> bool:
    return re.search(r"(?<![A-Za-z0-9_'.])" + re.escape(name) + r"(?![A-Za-z0-9_'])", text) is not None


# A proof search kept as the last alternative of `first` (`first | exact foo | exact?`). In a proof that compiles
# it never ran, since an earlier alternative closed the goal, but the final gate rejects any search left in the
# file, so one such lemma blocked every result built on it (run 2540ae32: 11 proved lemmas, R35 among them).
# Dropping the alternative keeps the proof; if the search was what closed the goal, the proof no longer compiles.
_SEARCH_FALLBACK = re.compile(r"[ \t]*\n?[ \t]*\|[ \t]*(?:exact|apply|rw|simp_all|aesop|hint)\?[ \t]*(?=\n|\)|$)")


def drop_search_fallbacks(proof: str) -> str:
    return _SEARCH_FALLBACK.sub("", proof)


_FENCE = re.compile(r"^```[a-zA-Z0-9]*\s*\n(.*?)\n?```\s*$", re.S)


def normalize_proof(proof: str) -> str:
    """Proof text that follows ':=' in a declaration, indented so no line starts at column 0."""
    p = drop_search_fallbacks(strip_comments(proof or "")).strip()
    m = _FENCE.match(p)
    if m:
        p = m.group(1).strip()
    if p.startswith(":="):
        p = p[2:].strip()
    lines = p.splitlines() or [""]
    return "\n".join([lines[0]] + [("    " + ln) if ln.strip() else "" for ln in lines[1:]])


AXIOMS_RE = re.compile(r"^'(?P<name>[^']+)' depends on axioms: \[(?P<axioms>.*)\]\s*$", re.S)
NO_AXIOMS_RE = re.compile(r"^'(?P<name>[^']+)' does not depend on any axioms", re.S)


def parse_axioms(message: str) -> tuple[str, list[str]] | None:
    m = AXIOMS_RE.match(message.strip())
    if m:
        return m.group("name"), [a.strip() for a in m.group("axioms").split(",") if a.strip()]
    m = NO_AXIOMS_RE.match(message.strip())
    if m:
        return m.group("name"), []
    return None


def disallowed_axioms(axioms: list[str]) -> list[str]:
    return [a for a in axioms if a not in ALLOWED_AXIOMS]
