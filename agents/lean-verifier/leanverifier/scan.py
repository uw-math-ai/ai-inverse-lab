"""Scan mode: find Lean in text other agents wrote (replies, notes, logs, reports) and check each piece.

The statements come from the agents too, so the best verdict is `verified_needs_review`: the kernel
says what was proved, and a human says whether that is what was claimed."""
import json
import re
import time

from .proof import _errors, gate, strip

TEXT = frozenset(".lean .md .markdown .txt .log .json .jsonl .ndjson .tex .yaml .yml".split())
MAX_FILE, MAX_FILES, MAX_CODE = 16 * 1024 * 1024, 2000, 100_000
BUDGET = 5400           # seconds for all pieces; the manifest allows 7200 for the run
HEAD = r"(?:@\[[^\]\n]*\][ \t]*)?(?:(?:private|protected|noncomputable)[ \t]+)*(?:theorem|lemma|example)\b"
CLAIM = re.compile(rf"^[ \t]*{HEAD}", re.M)
NAMED = re.compile(r"(?<![\w.])theorem[ \t\n]+([^\s:({\[⦃.]+(?:\.[^\s:({\[⦃.]+)*)")
LEAN_FENCE = re.compile(r"^[ \t>]*(?:`{3,}|~{3,})[ \t]*\{?\.?lean4?\b", re.M | re.I)
FENCE = re.compile(r"^[ \t>]*(`{3,}|~{3,})[ \t]*\{?\.?([\w+#-]*)[^\n]*$", re.M)
TEX = re.compile(r"\\begin\{(lstlisting|minted)\}([^\n]*)\n(.*?)(?:\\end\{\1\}|\Z)", re.S)
COMMAND = re.compile(r"(?:theorem|lemma|example|def|abbrev|structure|inductive|class|instance|open|namespace|section|end|variable|"
                     r"private|protected|noncomputable|universe|@\[|\||/-|--)")
MATHLIB = re.compile(r"\b(?:Mathlib|ring|ring_nf|linarith|nlinarith|norm_num|positivity|field_simp|push_neg|gcongr|aesop|Real|Complex|"
                     r"Finset|Filter|Topology|MeasureTheory|Polynomial|tauto|interval_cases|fun_prop|Set|Matrix)\b|[ℝℂℚ∑∏∫]")
# Status of one piece:
#   verified, failed, incomplete (sorry), refused (gate), unsupported (imports, Mathlib), unclear (a fragment,
#   loose or cut-off text that did not compile), inconclusive (time or memory), not_checked (over a limit), superseded
EXHAUSTED = ("excessive memory", "memory limit", "deterministic) timeout", "maximum recursion depth", "deep recursion")
SETTLED = ("verified", "superseded")


def pieces(text: str) -> list[dict]:
    """Lean found in one text, in order: fenced blocks, then LaTeX listings, then loose theorems."""
    found, covered, i = [], [], 0
    while m := FENCE.search(text, i):
        mark, lang = m[1], m[2].lower()
        close = re.compile(rf"^[ \t>]*{mark[0]}{{{len(mark)},}}[ \t]*$", re.M).search(text, m.end())
        end = close.start() if close else len(text)
        body = text[m.end() + 1:end]
        if lang not in ("lean", "lean4") and LEAN_FENCE.search(body):
            i = m.end()                 # a wrapper around Lean, or a stray mark: look inside
            continue
        if lang in ("lean", "lean4") or (lang in ("", "text", "txt", "plaintext") and CLAIM.search(body) and ":=" in body):
            if all(line.startswith(">") for line in body.split("\n") if line.strip()):
                body = re.sub(r"^> ?", "", body, flags=re.M)
            found.append({"at": m.end() + 1, "code": body, "kind": "block" if close else "cut_off"})
        i = close.end() if close else len(text)
        covered.append((m.start(), i))
    for m in TEX.finditer(text):
        if "lean" in m[2].lower() and not any(a <= m.start() < b for a, b in covered):
            found.append({"at": m.start(3), "code": m[3], "kind": "block"})
            covered.append(m.span())
    last = -1
    for m in CLAIM.finditer(text):
        if m.start() < last or any(a <= m.start() < b for a, b in covered):
            continue
        lines, rest = [], text[m.start():m.start() + MAX_CODE + 1].split("\n")
        for k, line in enumerate(rest):
            if k and line.strip() and line[0] not in " \t" and not COMMAND.match(line):
                break
            lines.append(line)
        code = "\n".join(lines)
        last = m.start() + len(code)
        if ":=" in code:
            found.append({"at": m.start(), "code": code, "kind": "loose"})
    for p in found:
        p["line"] = text.count("\n", 0, p["at"]) + 1
    return sorted(found, key=lambda p: p["at"])


def strings(value, path=""):
    stack = [(value, path)]
    while stack:
        v, p = stack.pop()
        if isinstance(v, str):
            yield p, v
        elif isinstance(v, dict):
            stack += [(x, f"{p}.{k}") for k, x in reversed(v.items())]
        elif isinstance(v, list):
            stack += [(x, f"{p}[{k}]") for k, x in reversed(list(enumerate(v)))]


def units(name: str, text: str):
    """Independent texts in one file. JSON is decoded first, because it hides line breaks."""
    if name.endswith(".lean"):
        yield name, text, True
        return
    try:
        whole = json.loads(text)
    except (ValueError, RecursionError):
        whole = None
    if isinstance(whole, (dict, list)):
        for p, s in strings(whole):
            yield f"{name}{p}", s, False
        return
    plain = []
    for k, line in enumerate(text.split("\n"), 1):
        item = None
        if line.lstrip().startswith(("{", "[")):
            try:
                item = json.loads(line)
            except (ValueError, RecursionError):
                pass
        if isinstance(item, (dict, list)):
            for p, s in strings(item):
                yield f"{name}:{k}{p}", s, False
            plain.append("")
        else:
            plain.append(line)
    yield name, "\n".join(plain), False


def collect(texts: list[tuple[str, str]]) -> list[dict]:
    out = []
    for name, text in texts:
        for unit, body, whole in units(name, text):
            body = body.replace("\r\n", "\n")
            for p in ([{"code": body, "line": 1, "kind": "block"}] if whole else pieces(body)):
                out.append({**p, "file": name, "unit": unit, "where": unit if whole else f"{unit} line {p['line']}"})
    return out


def read_tree(root) -> tuple[list[tuple[str, str]], list[str]]:
    texts, skipped = [], []
    for path in sorted(p for p in root.rglob("*") if p.is_file() and not p.is_symlink()):
        name = path.relative_to(root).as_posix()
        if path.suffix.lower() not in TEXT:
            continue
        if len(texts) >= MAX_FILES or path.stat().st_size > MAX_FILE:
            skipped.append(f"{name}: over the file limits")
            continue
        texts.append((name, path.read_text(encoding="utf-8", errors="replace")))
    return texts, skipped


def normalize(raw: str) -> tuple[str, list[str], bool]:
    """What is compiled: comments and display commands removed, `lemma` and `example` named as theorems."""
    code = strip(raw)
    code = re.sub(r"^[ \t]*#(?:check|print|eval|reduce)\b[^\n]*$", "", code, flags=re.M)
    code = re.sub(r"^[ \t]*import[ \t]+Init[ \t]*$", "", code, flags=re.M)
    imports = bool(re.search(r"^[ \t]*(?:public[ \t]+)?import\b", code, re.M))
    n = 0

    def rename(m):
        nonlocal n
        if m[2] == "lemma":
            return f"{m[1]}theorem"
        n += 1
        return f"{m[1]}theorem LVExample{n}"
    code = re.sub(r"(?<![\w.])()(lemma(?=\s+[^\s:=])|example)(?![\w'])", rename, code)
    code = "\n".join(line.rstrip() for line in code.split("\n")).strip("\n")
    return code, NAMED.findall(code), imports


def header(code: str, name: str) -> str:
    """The text of a declaration up to its `:=`, to tell whether two attempts state the same thing."""
    m = re.search(rf"(?<![\w.])theorem\s+{re.escape(name)}(?![\w.'])", code)
    if not m:
        return ""
    depth = 0
    for i in range(m.end(), len(code)):
        depth += (code[i] in "([{⟨⦃") - (code[i] in ")]}⟩⦄")
        if depth == 0 and code.startswith(":=", i):
            return " ".join(code[m.end():i].split())
    return ""


SPEC = "namespace LV\nabbrev Target : Prop := True\nend LV\n"
LIMIT = "set_option maxHeartbeats 400000\n"


def check_code(lean, code: str, names: list[str], use_gate: bool = True) -> dict:
    """Compile and audit one file. `code` is exactly what the gate saw."""
    if use_gate:
        if strip(code) != code:
            return {"status": "refused", "detail": "comment markers remain after comments were removed"}
        problems = gate(code)
        if problems:
            unfinished = [p for p in problems if p in ("forbidden word `sorry`", "forbidden word `admit`")]
            return {"status": "incomplete" if unfinished else "refused", "detail": "; ".join(problems)}
    lean.compile("LVSpec", SPEC, olean=True)        # afresh, so that no earlier piece can have changed it
    done = lean.compile("LVSubmission", f"import LVSpec\n{LIMIT}{code}\n", olean=True)
    text = done["output"]
    if done["timed_out"] or done["truncated"] or not done["ok"] and any(w in text for w in EXHAUSTED):
        return {"status": "inconclusive", "detail": "Lean ran out of time or memory"}
    if not done["ok"]:
        return {"status": "failed", "detail": _errors(done)}
    report = lean.audit("AuditAll.lean")
    if not report["ok"]:
        timed_out = report["reason"].startswith(("audit timed out", "audit did not finish"))
        return {"status": "inconclusive" if timed_out else "failed", "detail": report["reason"]}
    theorems = [t for t in report["theorems"] if any(t["name"] == n or t["name"].endswith("." + n) for n in names)]
    missing = [n for n in names if not any(t["name"] == n or t["name"].endswith("." + n) for t in theorems)]
    bad = [f"{t['name']} uses {', '.join(t['bad_axioms'])}" for t in theorems if t["bad_axioms"]]
    if missing or bad:
        return {"status": "failed", "detail": "; ".join(bad + [f"{n} is not in the compiled file" for n in missing])}
    return {"status": "verified", "detail": "", "theorems": theorems}


def probe_vacuous(lean, name: str) -> bool:
    return lean.compile("LVProbe", "import LVSubmission\nset_option maxHeartbeats 100000\n"
                        f"example : type_of% @{name} := by\n  intros\n  exfalso\n"
                        "  first | contradiction | omega | (simp_all; done) | grind\n")["ok"]


def check_all(lean, texts, skipped=(), max_pieces: int = 60, log=lambda m: None, budget: float = BUDGET) -> dict:
    started, found = time.monotonic(), collect(texts)
    cache, context, results = {}, {}, []
    for p in found:
        code, names, imports = normalize(p["code"])
        row = {"where": p["where"], "file": p["file"], "kind": p["kind"], "names": names, "theorems": [],
               "code": code, "own_code": code}
        before = context.get(p["unit"], "")
        if not names and not before and p["kind"] == "loose":
            continue
        key = (before, code, p["kind"])
        if key in cache:
            row = {**cache[key], "where": p["where"], "file": p["file"], "repeat": True}
        elif len(code) > MAX_CODE or sum(not r.get("repeat") for r in results) >= max_pieces or time.monotonic() - started > budget:
            row.update(status="not_checked", detail="over the limit on size, number of pieces or time")
        else:
            if imports:
                row.update(status="unsupported", detail="imports a library; only core Lean is available")
            else:
                out, used = check_code(lean, code, names), ""
                # A piece may build on earlier ones in the same text.
                if out["status"] == "failed" and before:
                    again = check_code(lean, before + "\n\n" + code, names)
                    if again["status"] == "verified":
                        out, used = again, before
                row.update(out)
                if used:
                    row["code"] = used + "\n\n" + code
                if row["status"] == "failed" and MATHLIB.search(code):
                    row["status"], row["detail"] = "unsupported", "seems to need Mathlib, which is not available. " + row["detail"]
                elif row["status"] == "failed" and (p["kind"] != "block" or not names):
                    row["status"] = "unclear"
                if row["status"] == "verified":
                    for t in row["theorems"][:10]:
                        if time.monotonic() - started < budget:
                            t["vacuous"] = probe_vacuous(lean, t["name"])
                    context[p["unit"]] = row["code"]
                if row["status"] == "verified" and not names:
                    row["status"] = "no_theorem"
            cache[key] = row
            log(f"  {row['status']}: {p['where']} {', '.join(names)} {row.get('detail', '')}"[:400].replace("\n", " "))
        results.append(row)
    for i, r in enumerate(results):
        # Same file, same name and same statement: the author finished the proof later.
        later = {(n, header(s["own_code"], n)) for s in results[i + 1:] if s["file"] == r["file"] and s["status"] == "verified" for n in s["names"]}
        mine = {(n, header(r["own_code"], n)) for n in r["names"]}
        if r["status"] in ("failed", "incomplete", "unclear") and mine and mine <= later and all(h for _, h in mine) \
                and not any(n.startswith("LVExample") for n in r["names"]):
            r["detail"] = f"({r['status']}) the same statement was proved later in this file"
            r["status"] = "superseded"
    return summarize(results, list(skipped))


def summarize(results, skipped) -> dict:
    counts = {}
    claims = [r for r in results if r["status"] != "no_theorem"]        # no_theorem: definitions only
    for r in claims:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    warnings = []
    for r in results:
        for t in r.get("theorems", []) if r["status"] == "verified" and not r.get("repeat") else []:
            if t["own_definitions"]:
                warnings.append(f"{r['where']}: `{t['name']}` depends on its author's own definitions ({', '.join(t['own_definitions'][:8])}); read them too")
            if t.get("vacuous"):
                warnings.append(f"{r['where']}: `{t['name']}` is vacuous: its hypotheses are contradictory")
    if not claims:
        verdict, text = "no_proofs_found", "No Lean was found, so nothing was verified."
    elif counts.get("failed"):
        verdict, text = "rejected", f"Lean did not accept {counts['failed']} of {len(claims)} pieces."
    elif set(counts) <= set(SETTLED):
        verdict, text = "verified_needs_review", (f"Lean's kernel accepted {counts.get('verified', 0)} of {len(claims)} pieces"
                                                  f"{' (the rest were completed by a later attempt)' if counts.get('superseded') else ''}. "
                                                  "The authors chose the statements, so compare them with what was claimed.")
    else:
        verdict, text = "partial", f"Lean accepted {counts.get('verified', 0)} of {len(claims)} pieces; the others were not settled either way."
    if skipped and verdict in ("verified_needs_review", "no_proofs_found"):
        verdict, text = "partial", f"{len(skipped)} file(s) were too large or too many to read. " + text
    sources = {f"checked/piece-{i:03d}.lean": r["code"] for i, r in enumerate(results, 1) if not r.get("repeat")}
    for i, r in enumerate(results, 1):
        r["id"] = i
        r.pop("code", None)
        r.pop("own_code", None)
    return {"mode": "scan", "verdict": verdict, "summary": text, "checks": [], "pieces": results, "counts": counts,
            "skipped_files": skipped, "warnings": warnings, "lean_sources": dict(list(sources.items())[:80])}


# text, expected statuses. Run before every scan.
F = "```lean\n%s\n```\n"
CANARIES = {
    "accepts_block": (F % "theorem t (a b : Nat) : a + b = b + a := by omega", ["verified"]),
    "accepts_json_transcript": (json.dumps({"reply": "Here:\n" + F % "lemma t : 2 + 2 = 4 := rfl"}), ["verified"]),
    "uses_earlier_block": (F % "def d (n : Nat) := n + n" + "so\n" + F % "example (n : Nat) : d n = 2 * n := by unfold d; omega", ["no_theorem", "verified"]),
    "rejects_wrong_proof": (F % "theorem t : 1 = 2 := by rfl", ["failed"]),
    "rejects_sorry": (F % "theorem t : 1 = 2 := by sorry", ["incomplete"]),
    "refuses_axiom": (F % "axiom a : False\ntheorem t : 1 = 2 := a.elim", ["refused"]),
    "does_not_judge_mathlib": ("```lean\nimport Mathlib\ntheorem t (x : ℝ) : x = x := rfl\n```", ["unsupported"]),
}


def run_canaries(lean) -> list[dict]:
    out = []
    for name, (text, want) in CANARIES.items():
        got = [r["status"] for r in check_all(lean, [("canary.txt", text)])["pieces"]]
        out.append({"name": name, "expected": str(want), "got": str(got), "ok": got == want})
    for name, code, names, want in [
            ("audit_rejects_axiom", "axiom a : False\ntheorem t : 1 = 2 := a.elim", ["t"], "declares axiom"),
            ("audit_rejects_sorry", "theorem t : 1 = 2 := sorry", ["t"], "sorryAx"),
            ("audit_notices_missing_theorem", "theorem u : 1 = 1 := rfl", ["t"], "not in the compiled file")]:
        got = check_code(lean, code, names, use_gate=False)
        out.append({"name": name, "expected": want, "got": f"{got['status']}: {got['detail']}", "ok": got["status"] == "failed" and want in got["detail"]})
    got = check_code(lean, "local notation \"Fermat\" => True\ntheorem t : Fermat := trivial", ["t"], use_gate=False)
    shown = [t["statement"] for t in got.get("theorems", [])]
    out.append({"name": "shows_the_real_statement", "expected": "['True']", "got": str(shown), "ok": shown == ["True"]})
    got = check_code(lean, "local instance : Add Nat := ⟨fun _ _ => 0⟩\ntheorem t : (1 : Nat) + 1 = 0 := rfl", ["t"])
    own = any(t["own_definitions"] for t in got.get("theorems", []))
    out.append({"name": "flags_redefined_addition", "expected": "True", "got": str(own), "ok": own})
    return out
