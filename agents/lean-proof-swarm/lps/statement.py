"""Lean theorem statements as (name, binders, conclusion).

A statement is frozen once chosen: workers only ever submit proof text, and the scheduler writes every
declaration header itself from the frozen statement, so a worker cannot weaken or edit what is proved.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass

OPEN = {"(": ")", "[": "]", "{": "}", "⦃": "⦄", "⟨": "⟩"}
CLOSE = {v: k for k, v in OPEN.items()}
DECL = re.compile(r"^\s*(?:theorem|lemma)\s+([^\s(\[{⦃:]+)\s*", re.S)
NAME_OK = re.compile(r"^[A-Za-z_][A-Za-z0-9_']*$")


class StatementError(ValueError):
    pass


@dataclass(frozen=True)
class Statement:
    name: str
    binders: str
    conclusion: str

    def prop(self) -> str:
        """The statement as one closed proposition: ∀ binders, conclusion."""
        b = self.binders.strip()
        return f"∀ {b}, {self.conclusion.strip()}" if b else self.conclusion.strip()

    def header(self, name: str | None = None) -> str:
        b = self.binders.strip()
        return f"theorem {name or self.name}{' ' + b if b else ''} : {self.conclusion.strip()}"

    def lean(self) -> str:
        return self.header()

    def sha256(self) -> str:
        norm = " ".join(self.binders.split()) + " : " + " ".join(self.conclusion.split())
        return hashlib.sha256(norm.encode("utf-8")).hexdigest()

    def to_dict(self) -> dict:
        return {**asdict(self), "prop": self.prop(), "sha256": self.sha256()}


def _consume_group(text: str, i: int) -> int:
    """Index just past the balanced bracket group starting at text[i]."""
    stack = [text[i]]
    j = i + 1
    while j < len(text):
        c = text[j]
        if c in OPEN:
            stack.append(c)
        elif c in CLOSE:
            if not stack or stack[-1] != CLOSE[c]:
                raise StatementError(f"unbalanced bracket {c!r} at offset {j}")
            stack.pop()
            if not stack:
                return j + 1
        j += 1
    raise StatementError("unbalanced brackets in binders")


_BINDS = re.compile(r"(?<![A-Za-z0-9_'.])(?:let|have)(?![A-Za-z0-9_'])")


def _strip_proof(text: str) -> str:
    """Drop a trailing ':= proof' at bracket depth 0 (users often paste ':= by sorry').

    A ':=' that closes a `let x := v` or `have h : P := p` in the statement itself is not the proof: each
    `let`/`have` at depth 0 owns the next ':=' at depth 0.
    """
    depth, owed, i = 0, 0, 0
    while i < len(text):
        c = text[i]
        if c in OPEN:
            depth += 1
        elif c in CLOSE:
            depth -= 1
        elif depth == 0 and (c == "l" or c == "h"):
            m = _BINDS.match(text, i)
            if m:
                owed += 1
                i = m.end()
                continue
        elif c == ":" and depth == 0 and text[i:i + 2] == ":=":
            if owed:
                owed -= 1
                i += 2
                continue
            return text[:i]
        i += 1
    return text


def split_binders(rest: str) -> tuple[str, str]:
    """Split 'binders : conclusion' where binders is a sequence of bracket groups."""
    i, groups = 0, []
    while True:
        while i < len(rest) and rest[i].isspace():
            i += 1
        if i < len(rest) and rest[i] in "([{⦃":
            j = _consume_group(rest, i)
            groups.append(rest[i:j])
            i = j
            continue
        break
    if i >= len(rest) or rest[i] != ":":
        raise StatementError("expected ':' after the binders (binders must be bracketed groups)")
    conclusion = rest[i + 1:].strip()
    if not conclusion:
        raise StatementError("empty conclusion")
    return " ".join(groups), conclusion


def parse_statement(text: str, default_name: str = "main_theorem") -> Statement:
    """Accepts 'theorem name binders : concl [:= ...]', 'binders : concl', or a bare proposition."""
    if not isinstance(text, str) or not text.strip():
        raise StatementError("empty statement")
    body = _strip_proof(text.strip()).strip()
    m = DECL.match(body)
    if m:
        name = m.group(1)
        binders, concl = split_binders(body[m.end():])
    elif body[:1] in "([{⦃":
        name = default_name
        binders, concl = split_binders(body)
    else:
        name, binders, concl = default_name, "", body
    name = name.split(".")[-1]
    if not NAME_OK.match(name):
        name = default_name
    return Statement(name, binders, concl)


def from_parts(name: str, binders: str | None, conclusion: str) -> Statement:
    binders = (binders or "").strip()
    if binders:
        b, c = split_binders(binders + " : " + conclusion)   # validates the binder groups
        return Statement(name, b, c)
    if not (conclusion or "").strip():
        raise StatementError("empty conclusion")
    return Statement(name, "", conclusion.strip())


def safe_lemma_name(raw: str, index: int, taken: set[str]) -> str:
    """Planner lemma names get an 'L_' prefix so they cannot collide with Mathlib or core names."""
    base = re.sub(r"[^A-Za-z0-9_]", "_", (raw or "").strip()) or f"lemma{index}"
    if not base.startswith("L_"):
        base = "L_" + base
    name, k = base[:60], 2
    while name in taken:
        name = f"{base[:56]}_{k}"
        k += 1
    taken.add(name)
    return name
