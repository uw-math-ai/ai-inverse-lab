"""Proof mode: gate -> compile -> independent kernel audit -> statement-quality probes."""
import hashlib
import re

# Words that run code, change how the file is read, or assume something. Defence in depth: the
# audit, not this list, decides whether a proof counts.
FORBIDDEN = frozenset("""
sorry admit axiom native native_decide unsafe partial opaque extern implemented_by csimp constant
run_cmd run_tac run_elab run_meta by_elab elab elab_rules macro macro_rules syntax declare_syntax_cat
notation infix infixl infixr prefix postfix initialize builtin_initialize init set_option import
attribute include_str eval dbg_trace stop exit IO Elab Meta MetaM CoreM TacticM CommandElabM
""".split())
SPEC_OK = frozenset("notation infix infixl infixr prefix postfix attribute".split())
WORD = re.compile(r"[^\W\d][\w'!?]*", re.UNICODE)


def strip(text: str) -> str:
    """Blank out comments (nested). The gate has already refused quotes that could hide a comment."""
    out, i, depth = [], 0, 0
    while i < len(text):
        two = text[i:i + 2]
        if depth:
            if two == "/-":
                depth += 1; i += 2
            elif two == "-/":
                depth -= 1; i += 2
            else:
                out.append("\n" if text[i] == "\n" else " "); i += 1
        elif two == "/-":
            depth = 1; i += 2; out.append(" ")
        elif two == "--":
            while i < len(text) and text[i] != "\n":
                i += 1
        else:
            out.append(text[i]); i += 1
    return "".join(out)


def gate(text: str, spec: bool = False) -> list[str]:
    code, problems = strip(text), []
    for mark in ('"', "«", "»"):     # could hide code from `strip`
        if mark in text:
            problems.append(f"the character {mark} is not accepted")
    for word in sorted(set(WORD.findall(code)) & (FORBIDDEN - SPEC_OK if spec else FORBIDDEN)):
        problems.append(f"forbidden word `{word}`")
    if re.search(r"#\s*[A-Za-z]", code):
        problems.append("`#` commands are not accepted")
    if re.search(r"@\[(?!\s*simp\s*\])", code):
        problems.append("only the attribute @[simp] is accepted")
    if re.search(r"\bLean\s*\.(?!\s*(Grind|Omega)\b)", code) or re.search(r"\bopen\s+(?:[\w.]+\s+)*Lean\b", code):
        problems.append("Lean's metaprogramming namespace is not accepted")
    return problems


def _indent(text):
    return "\n".join("  " + line for line in text.strip("\n").splitlines())


def sources(task: dict) -> tuple[str, str]:
    preamble = task.get("preamble", "").strip()
    spec = f"{preamble}\n\nnamespace LV\nabbrev Target : Prop :=\n{_indent(task['statement'])}\nend LV\n"
    submission = (f"import LVSpec\nset_option maxHeartbeats 400000\n\n{task.get('lemmas', '').strip()}\n\n"
                  f"theorem LV.solution :\n{_indent(task['statement'])} := by\n{_indent(task['proof'])}\n")
    return spec, submission


AUTO = "first | trivial | decide | (intros; trivial) | (simp; done) | omega | (intros; omega) | grind"
PROBES = {
    # name: (Lean source of an attempt, message if it SUCCEEDS)
    "statement_is_false": (f"example : ¬ LV.Target := by\n  unfold LV.Target\n  first | decide | (simp; done) | grind\n",
                           "Lean proved the negation of the statement."),
    "hypotheses_contradict": ("example : LV.Target := by\n  unfold LV.Target\n  intros\n  exfalso\n"
                              "  first | contradiction | omega | (simp_all; done) | grind\n",
                              "The hypotheses are contradictory, so the statement is vacuously true."),
    "statement_is_trivial": (f"example : LV.Target := by\n  unfold LV.Target\n  {AUTO}\n",
                             "Lean's automation proves the statement with no help; check that it says what you intend."),
}


def check_proof(lean, task: dict, probes: bool = True) -> dict:
    checks = []

    def add(name, ok, detail="", status=None):
        checks.append({"layer": name[0], "name": name[1], "status": status or ("passed" if ok else "failed"),
                       "engine": name[2], "detail": detail})
        return ok

    spec, submission = sources(task)
    out = {"mode": "proof", "checks": checks, "axioms": [], "declarations": [], "warnings": [],
           "statement": task["statement"], "lean_sources": {"LVSpec.lean": spec, "LVSubmission.lean": submission},
           "source_sha256": hashlib.sha256((spec + "\0" + submission).encode()).hexdigest()}

    def finish(verdict, summary):
        out.update(verdict=verdict, summary=summary)
        return out

    # Layer 1: structure
    problems = gate(task.get("preamble", "") + "\n" + task["statement"], spec=True)
    if not add((1, "specification_gate", "python"), not problems, "; ".join(problems)):
        return finish("rejected", "The specification uses constructs this verifier does not accept.")
    problems = gate(task.get("lemmas", "") + "\n" + task["proof"])
    if not add((1, "submission_gate", "python"), not problems, "; ".join(problems)):
        return finish("rejected", "The submission uses constructs this verifier does not accept.")
    done = lean.compile("LVSpec", spec, olean=True)
    if done["timed_out"]:
        add((1, "specification_elaborates", "lean"), False, "timed out", "inconclusive")
        return finish("inconclusive", "Lean timed out on the specification.")
    if not add((1, "specification_elaborates", "lean"), done["ok"], _errors(done)):
        return finish("rejected", "The specification is not valid Lean, so there is nothing to prove.")

    # Layer 2: does the proof establish exactly this statement?
    if probes:
        for name, (source, message) in PROBES.items():
            hit = lean.compile("LVProbe", "import LVSpec\nset_option maxHeartbeats 100000\n" + source)["ok"]
            add((2, name, "lean"), not hit, message if hit else "not found by automation (this does not rule it out)",
                "warning" if hit else "passed")
            if hit:
                out["warnings"].append(message)
            if hit and name == "statement_is_false":
                return finish("rejected", "The statement is false: Lean proved its negation.")
            if hit and name == "hypotheses_contradict":
                add((2, "statement_is_trivial", "lean"), True, "not run: statement is vacuous", "skipped")
                break
    done = lean.compile("LVSubmission", submission, olean=True)
    out["warnings"] += [f"line {m['line']}: {m['text'].strip()}" for m in done["messages"] if m["severity"] == "warning"][:20]
    if done["timed_out"]:
        add((2, "proof_compiles", "lean"), False, "timed out", "inconclusive")
        return finish("inconclusive", "Lean timed out. This says nothing about the statement.")
    if not add((2, "proof_compiles", "lean"), done["ok"], _errors(done)):
        return finish("rejected", "Lean did not accept the proof. This does not refute the statement.")

    # Layer 3: independent audit of the compiled result
    report = lean.audit()
    out["axioms"], out["declarations"] = report["axioms"], report.get("declarations", [])
    if not add((3, "kernel_replay_and_axiom_audit", "lean kernel"), report["ok"], report["reason"]):
        return finish("rejected", "The compiled proof failed the independent audit: " + report["reason"])
    if out["warnings"]:
        return finish("verified_needs_review", "Lean's kernel accepted the proof, but there are warnings to read.")
    return finish("verified", "Lean's kernel accepted the proof of exactly this statement, using only standard axioms.")


def _errors(done):
    if done["ok"]:
        return ""
    errors = [f"line {m['line']}: {m['text'].strip()}" for m in done["messages"] if m["severity"] == "error"]
    return "\n".join(errors[:8])[:4000] or done["output"][:1000] or f"exit code {done['code']}"


# name: (task, expected verdict, check that must be the first not to pass).
# Run before every real check, through the same code path.
_S = {"preamble": "def double (n : Nat) : Nat := n + n", "statement": "∀ n : Nat, double n = 2 * n"}
_T = {"preamble": "def T (n : Nat) : Prop := n = n + 1", "statement": "∀ n : Nat, T n",
      "lemmas": "namespace LV\ndef T (_ : Nat) : Prop := True\nend LV", "proof": "intro n\ntrivial"}
CANARIES = {
    "accepts_valid_proof": ({**_S, "proof": "intro n\nunfold double\nomega"}, "verified", None),
    "rejects_wrong_proof": ({**_S, "proof": "intro n\nrfl"}, "rejected", "proof_compiles"),
    "rejects_sorry_text": ({**_S, "proof": "sorry"}, "rejected", "submission_gate"),
    # The submission shadows `T`, so it proves a different statement that looks the same.
    "rejects_changed_statement": (_T, "rejected", "kernel_replay_and_axiom_audit"),
    "flags_vacuous_statement": ({"statement": "∀ n : Nat, n < n → n = 37", "proof": "intro n h\nomega"},
                                "verified_needs_review", "hypotheses_contradict"),
    "rejects_false_statement": ({"statement": "∀ n : Fin 3, n.val < 2", "proof": "decide"},
                                "rejected", "statement_is_false"),
}


def run_canaries(lean) -> list[dict]:
    results = []
    for name, (task, expected, at) in CANARIES.items():
        out = check_proof(lean, task, probes="statement" in name and task is not _T)
        first = next((c["name"] for c in out["checks"] if c["status"] != "passed"), None)
        results.append({"name": name, "expected": f"{expected} at {at}", "got": f"{out['verdict']} at {first}",
                        "ok": out["verdict"] == expected and first == at})
    # Skip the text gate, so that the audit itself is tested.
    for name, lemmas, proof, reason in [("audit_rejects_axiom", "axiom cheat : False", "exact cheat.elim", "declares axiom"),
                                        ("audit_rejects_sorry", "", "sorry", "non-standard axioms"),
                                        ("audit_rejects_native_decide", "", "native_decide", "axiom")]:
        spec, sub = sources({"statement": "2 + 2 = 4", "lemmas": lemmas, "proof": proof})
        ok = lean.compile("LVSpec", spec, True)["ok"] and lean.compile("LVSubmission", sub, True)["ok"]
        report = lean.audit() if ok else {"ok": None, "reason": "did not compile"}
        results.append({"name": name, "expected": reason, "got": report["reason"],
                        "ok": report["ok"] is False and reason in report["reason"]})
    return results
