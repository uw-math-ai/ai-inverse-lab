"""Harness rubric checks, ported from AI-Scientist-v3 (src/investigation/rubric_checks.py, harness mode).

In harness mode the agent-authored metric rubrics are replaced by one canonical gate,
``combined_score > incumbent``, correctness is mandatory, and every implementation rubric carries
``{"verification": {"type": "source_contains", "patterns": [...]}}``: literal snippets that must
occur in the candidate's executable Python tokens (comments, docstrings, whitespace, quote style
and numeric formatting are ignored).
"""
from __future__ import annotations

import ast
import io
import re
import token
import tokenize
from pathlib import Path

from .util import finite, tree_files

MAX_RUBRICS = 32
MAX_PATTERNS = 8
MAX_PATTERN_CHARS = 160
RUBRIC_ID_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")

HARNESS_RUBRIC_REQUIREMENTS = (
    "Harness mode is enabled. The harness injects a canonical structured `combined_score > incumbent` gate "
    "from the evaluator-validated baseline/current best. Do not invent score thresholds or derived metric "
    "expressions; agent-authored metric rubrics are replaced. Correctness is already mandatory. Each "
    "implementation rubric must include `verification` as "
    "`{\"type\": \"source_contains\", \"patterns\": [\"distinct executable snippet\", ...]}`. Use 1 to 8 "
    f"specific literal snippets, each at most {MAX_PATTERN_CHARS} characters, that the implementation agent "
    "will place in `program_1/src/**`. Patterns are matched independent of whitespace, quote style, and numeric "
    "formatting; do not use generic imports, comments, or docstrings as evidence."
)

_SKIP = {token.ENCODING, token.ENDMARKER, token.INDENT, token.DEDENT, token.NEWLINE, token.NL, token.COMMENT}


def _docstring_lines(source: str) -> set[int]:
    lines: set[int] = set()
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return lines
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
                    and isinstance(body[0].value.value, str):
                lines.update(range(body[0].lineno, (body[0].end_lineno or body[0].lineno) + 1))
    return lines


def _tokens(source: str, *, drop_docstrings: bool) -> list[tuple[int, object]]:
    doc_lines = _docstring_lines(source) if drop_docstrings else set()
    out: list[tuple[int, object]] = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(source).readline):
            if tok.type in _SKIP:
                continue
            if tok.type == token.ERRORTOKEN and tok.string.isspace():
                continue
            if tok.type == token.STRING:
                if tok.start[0] in doc_lines:
                    continue
                try:
                    out.append((token.STRING, repr(ast.literal_eval(tok.string))))
                except (SyntaxError, ValueError):
                    out.append((token.STRING, tok.string))
                continue
            if tok.type == token.NUMBER:
                try:
                    value = ast.literal_eval(tok.string)
                    out.append((token.NUMBER, float(value) if isinstance(value, (int, float)) else tok.string))
                except (SyntaxError, ValueError):
                    out.append((token.NUMBER, tok.string))
                continue
            out.append((tok.type, tok.string))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        pass
    return out


def candidate_tokens(program_dir: Path) -> list[list[tuple[int, object]]]:
    return [_tokens(p.read_text(encoding="utf-8", errors="replace"), drop_docstrings=True)
            for p in tree_files(Path(program_dir) / "src", {".py"})]


def _contains(haystack: list, needle: list) -> bool:
    n = len(needle)
    if n == 0:
        return False
    first = needle[0]
    for i in range(len(haystack) - n + 1):
        if haystack[i] == first and haystack[i:i + n] == needle:
            return True
    return False


def missing_patterns(program_dir: Path, patterns: list[str]) -> list[str]:
    files = candidate_tokens(program_dir)
    missing = []
    for pattern in patterns:
        needle = _tokens(pattern, drop_docstrings=False)
        if not needle or not any(_contains(tokens, needle) for tokens in files):
            missing.append(pattern)
    return missing


# ---------------------------------------------------------------------- idea bundle validation
def validate_idea(bundle: dict, *, harness_mode: bool) -> list[str]:
    """Problems with an idea bundle, as human-readable strings (empty list means valid)."""
    errors: list[str] = []
    if not isinstance(bundle, dict):
        return ["idea bundle is not a JSON object"]
    for key in ("idea_id", "title", "hypothesis", "notes_for_agent"):
        if not isinstance(bundle.get(key), str) or not bundle.get(key, "").strip():
            errors.append(f"`{key}` must be a non-empty string")
    plan = bundle.get("implementation_plan")
    if not isinstance(plan, list) or not plan or not all(isinstance(s, str) and s.strip() for s in plan):
        errors.append("`implementation_plan` must be a non-empty array of strings")
    rubrics = bundle.get("target_rubrics")
    if not isinstance(rubrics, list) or not rubrics:
        return errors + ["`target_rubrics` must be a non-empty array"]
    if len(rubrics) > MAX_RUBRICS:
        errors.append(f"at most {MAX_RUBRICS} rubrics")
    seen = set()
    impl = 0
    for i, rubric in enumerate(rubrics):
        if not isinstance(rubric, dict):
            errors.append(f"rubric {i} is not an object")
            continue
        rid, rtype = rubric.get("id"), rubric.get("type")
        if not isinstance(rid, str) or not RUBRIC_ID_RE.match(rid):
            errors.append(f"rubric {i}: id must be snake_case")
        elif rid in seen:
            errors.append(f"rubric id {rid} is duplicated")
        seen.add(rid)
        if rtype not in ("metric", "implementation"):
            errors.append(f"rubric {rid}: type must be 'metric' or 'implementation'")
        if not isinstance(rubric.get("description"), str) or not rubric["description"].strip():
            errors.append(f"rubric {rid}: description required")
        if rtype == "implementation":
            impl += 1
            if harness_mode:
                ver = rubric.get("verification")
                pats = ver.get("patterns") if isinstance(ver, dict) else None
                if not isinstance(ver, dict) or ver.get("type") != "source_contains" or not isinstance(pats, list):
                    errors.append(f"rubric {rid}: verification must be {{\"type\": \"source_contains\", \"patterns\": [...]}}")
                elif not (1 <= len(pats) <= MAX_PATTERNS) or not all(
                        isinstance(p, str) and p.strip() and len(p) <= MAX_PATTERN_CHARS for p in pats):
                    errors.append(f"rubric {rid}: 1-{MAX_PATTERNS} non-empty patterns of at most {MAX_PATTERN_CHARS} characters")
                elif any(re.match(r"^\s*(import|from)\s", p) for p in pats):
                    errors.append(f"rubric {rid}: import statements are not acceptable evidence patterns")
    if impl == 0:
        errors.append("at least one `implementation` rubric is required")
    if not harness_mode and not any(isinstance(r, dict) and r.get("type") == "metric" for r in rubrics):
        errors.append("at least one `metric` rubric is required")
    return errors


def harness_rubrics(bundle: dict, incumbent_score: float | None) -> list[dict]:
    """The rubric set the harness enforces: implementation rubrics plus the canonical incumbent gate."""
    impl = [dict(r) for r in bundle.get("target_rubrics", []) if isinstance(r, dict) and r.get("type") == "implementation"]
    gate = {"id": "combined_score_exceeds_incumbent", "type": "metric", "metric": "combined_score", "operator": ">",
            "threshold": incumbent_score,
            "description": f"combined_score > {incumbent_score} (current incumbent, evaluator-validated)"}
    return impl + [gate]


def check(program_dir: Path, rubrics: list[dict], record: dict) -> dict:
    """Rubric status for one evaluated program, computed by the harness."""
    results = []
    score, correct = record.get("combined_score"), bool(record.get("correct"))
    results.append({"id": "correct", "pass": correct,
                    "evidence": "correct.json: correct=true" if correct else f"not correct ({record.get('failure') or 'incorrect'}): {str(record.get('message') or '')[:200]}"})
    for rubric in rubrics:
        rid = rubric.get("id")
        if rubric.get("type") == "metric":
            threshold = rubric.get("threshold")
            if threshold is None:
                passed = finite(score)
                evidence = f"combined_score={score}; no incumbent"
            else:
                passed = finite(score) and float(score) > float(threshold)
                evidence = f"combined_score={score} vs incumbent {threshold}"
            results.append({"id": rid, "pass": bool(passed and correct), "evidence": evidence})
        else:
            pats = ((rubric.get("verification") or {}).get("patterns")) or []
            if not pats:
                results.append({"id": rid, "pass": False, "evidence": "no verification patterns; not assessed"})
                continue
            missing = missing_patterns(program_dir, pats)
            results.append({"id": rid, "pass": not missing,
                            "evidence": "all source patterns present" if not missing else f"missing patterns: {missing[:3]}"})
    implementation_ok = all(r["pass"] for r in results if r["id"] not in ("correct", "combined_score_exceeds_incumbent"))
    return {"overall_pass": all(r["pass"] for r in results), "implementation_verified": implementation_ok,
            "rubrics": results, "metrics": {"combined_score": score, "correct": correct}}
