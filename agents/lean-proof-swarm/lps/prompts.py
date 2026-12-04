"""Role instructions and briefs. Every role answers with one JSON object (parsed by llm.extract_json)."""
from __future__ import annotations

import json

COMMON = (
    "You are one role in a Lean 4 theorem-proving swarm. The harness, not you, runs Lean: your output is "
    "checked mechanically by the Lean kernel and an axiom allowlist (propext, Classical.choice, Quot.sound). "
    "Lean {version}, Mathlib, with `set_option autoImplicit false`. Only these imports are available: {imports}. "
    "Never use sorry, admit, native_decide, `decide +native`, axioms, `#` commands, `set_option`, `open`, "
    "attributes, or any command keyword (theorem, def, namespace, end, ...); such text is rejected unread. "
    "Write proofs as the text that follows `:=` (normally starting with `by` on its own and tactics on "
    "following lines indented by two spaces). Reply with exactly one JSON object and nothing else."
)

ROLES = {
    "formalizer": (
        "Role: statement formalizer. Translate the informal problem into Lean 4 theorem statements that say "
        "exactly what the problem says: no stronger hypotheses, no weaker conclusion, explicit types, "
        "positivity/nonnegativity/finiteness hypotheses only when the problem has them. Use the vetted "
        "definitions in the context when they apply instead of inventing your own. Give up to 2 distinct "
        "candidates when the informal text is ambiguous.\n"
        'JSON: {"candidates": [{"binders": "(n : ℕ) (h : 0 < n)", "conclusion": "...", '
        '"explanation": "how each hypothesis and the conclusion map to the problem"}]}'
    ),
    "judge": (
        "Role: statement judge. Several Lean statements were proposed for one informal problem and all "
        "elaborate. Back-translate each to plain mathematics, compare with the problem, and pick the most "
        "faithful one. Watch for: natural-number subtraction or division, wrong quantifier order, missing or "
        "extra hypotheses, vacuous hypotheses, a conclusion weaker than intended, scaling/gauge freedoms that "
        "make the statement trivially true or false.\n"
        'JSON: {"choice": <index>, "faithful": true|false, "back_translation": "...", '
        '"concerns": ["..."]}'
    ),
    "planner": (
        "Role: planner. Write a short informal proof, then a Lean blueprint: helper lemmas (each a separate, "
        "self-contained Lean statement, simpler than the theorem) and a proof of the main theorem that uses "
        "them by name. Lemma names must start with `L_`. A lemma may use earlier lemmas, listed in `deps`. "
        "Prefer 1-6 lemmas; zero lemmas is fine for an easy theorem. If you believe the statement is false, "
        "say so in informal_proof and give a lemma `L_counterexample` whose statement is the negation.\n"
        'JSON: {"informal_proof": "...", "lemmas": [{"name": "L_...", "binders": "...", "conclusion": "...", '
        '"deps": ["L_..."], "hint": "how to prove it"}], "main_proof": "by\\n  ..."}'
    ),
    "prover": (
        "Role: prover for one blueprint node. Give up to 3 different complete proofs of the target. You may "
        "use the listed available lemmas by name. Previous failed attempts and Lean's errors are shown; do "
        "not repeat them. If you are confident the target is false, give a proof of its negation as "
        "`disproof` (a proof of `¬ (target as one proposition)`).\n"
        'JSON: {"proofs": ["by\\n  ...", "..."], "disproof": null, "notes": "one line"}'
    ),
    "critic": (
        "Role: independent critic. A Lean theorem was verified by the kernel. Judge only whether the Lean "
        "statement faithfully says what the informal problem asks and whether it is vacuous (contradictory "
        "or unsatisfiable hypotheses, or a conclusion that holds trivially). You see the statement and the "
        "proof, not how it was found. Quote the exact part of the statement behind each objection.\n"
        'JSON: {"faithful": true|false, "vacuous": true|false, "objections": [{"severity": "fatal|major|minor", '
        '"quote": "...", "text": "..."}], "summary": "..."}'
    ),
}


def system(role: str, version: str, imports: list[str]) -> str:
    return COMMON.format(version=version or "4.x", imports=", ".join(imports) or "(none)") + "\n\n" + ROLES[role]


def _ctx(context: str) -> str:
    return f"\nVetted Lean context (already in scope):\n```lean\n{context.strip()}\n```\n" if context.strip() else ""


def formalizer(problem: str, context: str, literature: str) -> str:
    return (f"Informal problem:\n{problem.strip()}\n{_ctx(context)}\nRelated literature (TheoremSearch):\n"
            f"{literature}\n")


def judge(problem: str, candidates: list[dict]) -> str:
    return f"Informal problem:\n{problem.strip()}\n\nCandidates:\n{json.dumps(candidates, ensure_ascii=False, indent=1)}\n"


def planner(problem: str, statement_lean: str, context: str, literature: str, available: list[str],
            failures: str = "") -> str:
    av = "\n".join(available) if available else "(none yet)"
    fl = f"\nWhat failed in the previous plan:\n{failures}\n" if failures else ""
    return (f"Informal problem:\n{problem.strip() or '(none given; work from the Lean statement)'}\n\n"
            f"Main theorem (frozen):\n```lean\n{statement_lean}\n```\n{_ctx(context)}\n"
            f"Lemmas already proved and reusable:\n{av}\n{fl}\nRelated literature (TheoremSearch):\n{literature}\n")


def prover(target_lean: str, available: list[str], informal: str, hint: str, failures: list[dict], context: str,
           strategy: str) -> str:
    av = "\n".join(available) if available else "(none)"
    fl = "\n".join(f"- attempt:\n```lean\n{f['proof'][:1500]}\n```\n  Lean said: {f['error'][:700]}"
                   for f in failures) or "(none)"
    return (f"Target:\n```lean\n{target_lean}\n```\n{_ctx(context)}\nAvailable lemmas:\n{av}\n\n"
            f"Informal proof of the main theorem (for orientation):\n{informal.strip()[:3000] or '(none)'}\n\n"
            f"Hint for this node: {hint or '(none)'}\nSuggested approach for this attempt: {strategy}\n\n"
            f"Previous failed attempts:\n{fl}\n")


def critic(problem: str, statement_lean: str, statement_source: str, lemmas: list[str], proof_file: str,
           closed_by: str) -> str:
    return (f"Informal problem:\n{problem.strip() or '(none given)'}\n\nLean statement ({statement_source}):\n"
            f"```lean\n{statement_lean}\n```\n\nHelper lemmas:\n" + ("\n".join(lemmas) or "(none)") +
            f"\n\nHow the main theorem was closed: {closed_by}\n\nVerified file:\n```lean\n{proof_file[:12000]}\n```\n")


STRATEGIES = [
    "a direct tactic proof (simp, omega, linarith, nlinarith, positivity, norm_num, ring, exact)",
    "unfold definitions and work by cases or induction",
    "find the relevant Mathlib lemmas and apply them (exact, apply, rw, calc)",
    "restructure: prove intermediate `have` facts step by step",
    "check whether the target is false for a small instance; if it is, prove the negation as `disproof`",
]
