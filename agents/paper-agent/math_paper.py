"""Write a theorem-and-proof paper from math research swarm (lean-proof-swarm) runs.

The input is one archived swarm run, or a study folder whose ``runs/`` subfolder holds several. The study's theorem
ledger (exported by every run under ``artifacts/ledger/``) is the evidence: each result's statement, informal proof,
search and implementation evidence, ledger state and, when the Lean kernel accepted it, its ``final.lean``.

The model writes an outline and then one section per call. Validation keeps the paper honest about status:
only results whose informal proof was accepted by the referee and the analyst (or that Lean verified) may appear as
Theorem, Lemma, Proposition or Corollary; only Lean-verified results may be called verified, checked or proved in
Lean. The status appendix and the recorded statements are written by this module, not by the model.
"""
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from tempfile import mkdtemp

from writing_test import sha256

VERIFIED = ("kernel_verified", "human_confirmed")
PROVED = ("analysis_checked", "statement_frozen", "lemmas_in_progress")
REFEREE_ONLY = ("referee_accepted", "informal_proof")
NUMERICAL = ("numerically_supported", "conjecture")
THEOREM_STATES = VERIFIED + PROVED + ("disproved",)
ENVIRONMENTS = ("Theorem", "Lemma", "Proposition", "Corollary")
LEAN_CLAIM = re.compile(r"(?:verified|checked|proved|proven|certified|formali[sz]ed)\s+in\s+Lean|"
                        r"Lean[- ](?:verified|checked|certified)|formally verified|machine[- ]checked", re.I)
RESULT_ID = re.compile(r"\bR\d+\b")
ENVIRONMENT = re.compile(r"\*\*(Theorem|Lemma|Proposition|Corollary)\b[^*\n]*\*\*([^\n]{0,80})")


def _json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _is_run(folder):
    meta = _json(folder / "run.json") or {}
    return (folder / "artifacts" / "ledger" / "ledger.json").is_file() and \
        meta.get("agent_id", "lean-proof-swarm") == "lean-proof-swarm"


def swarm_runs(folder):
    """Archived swarm runs in ``folder``: the folder itself, or its ``runs/`` (or direct) subfolders, oldest first."""
    folder = Path(folder)
    if _is_run(folder):
        return [folder]
    found = []
    for parent in (folder / "runs", folder):
        if parent.is_dir():
            found += [p for p in parent.iterdir() if p.is_dir() and _is_run(p)]
    return sorted(set(found), key=lambda p: p.name)


def is_math_run(folder):
    return bool(swarm_runs(folder))


def _clip(text, limit):
    text = str(text or "")
    return text if len(text) <= limit else text[:limit] + " [...]"


def _section(markdown, words):
    """The first level-2 section of a report whose heading contains one of ``words``."""
    for match in re.finditer(r"^## (.+)$", markdown, re.M):
        if any(w in match.group(1).lower() for w in words):
            end = re.search(r"^## ", markdown[match.end():], re.M)
            return markdown[match.start(): match.end() + (end.start() if end else len(markdown))]
    return ""


def extract(folder):
    runs = swarm_runs(folder)
    if not runs:
        raise ValueError("No math research swarm run (artifacts/ledger/ledger.json) found in the selected folder.")
    latest = runs[-1]
    ledger = _json(latest / "artifacts" / "ledger" / "ledger.json")
    study = ledger.get("study")
    run_records = []
    research = None
    for run in runs:
        meta = _json(run / "run.json") or {}
        result = _json(run / "artifacts" / "result.json") or {}
        led = _json(run / "artifacts" / "ledger" / "ledger.json") or {}
        if led.get("study") != study:
            continue
        run_records.append({"folder": run.name, "id": meta.get("id") or run.name, "mode": result.get("mode"),
                            "verification": result.get("verification"), "seconds": result.get("seconds"),
                            "status": meta.get("status") or result.get("status")})
        if result.get("mode") == "research":
            research = (run, result)
    topic = summary = director = ""
    if research:
        topic = _clip(research[1].get("topic"), 20000)
        report = (research[0] / "artifacts" / "report.md")
        text = report.read_text(encoding="utf-8") if report.is_file() else ""
        summary = _clip(_section(text, ("summary", "final", "conclusion", "main theorem")), 20000)
        director = _clip(_section(text, ("research director",))[-6000:], 6000)
    results = []
    export = latest / "artifacts" / "ledger"
    for rid, r in sorted((ledger.get("results") or {}).items(), key=lambda kv: int(kv[0][1:] or 0)):
        state = r.get("state", "")
        item = {"id": rid, "title": r.get("title", ""), "state": state, "kind": r.get("kind"),
                "novelty": r.get("novelty"), "flags": r.get("flags") or []}
        full = state in THEOREM_STATES or state in REFEREE_ONLY
        item["statement"] = _clip(r.get("claim") or r.get("statement"), 6000 if full else 900)
        if full:
            informal = r.get("informal") or {}
            item["informal_status"] = informal.get("status")
            item["proof"] = _clip(informal.get("proof"), 9000)
            if informal.get("proved_statement"):
                item["proved_statement"] = _clip(informal.get("proved_statement"), 2000)
        evidence = r.get("evidence") or {}
        item["evidence"] = {k: _clip((v or {}).get("summary"), 400) for k, v in evidence.items() if isinstance(v, dict)}
        final = export / "results" / rid / "final.lean"
        if state in VERIFIED:
            item["lean"] = {"final_lean": _clip(final.read_text(encoding="utf-8"), 8000) if final.is_file() else None,
                            "record": _clip(json.dumps(r.get("lean") or {}), 1500)}
        results.append(item)
    library = export / "Library.lean"
    return {
        "study": study, "runs": run_records, "topic": topic, "run_summary": summary, "director_journal": director,
        "results": results, "lean_library": _clip(library.read_text(encoding="utf-8"), 8000) if library.is_file() else "",
        "verified_ids": [r["id"] for r in results if r["state"] in VERIFIED],
        "theorem_ids": [r["id"] for r in results if r["state"] in THEOREM_STATES],
    }


GUIDE = """Write for mathematicians. Plain, exact English; define every symbol at first use; one notation throughout.
Status rules (they are checked automatically and a violation rejects the response):
- Cite results by their ledger id in parentheses, e.g. "**Theorem 2** (R32).".
- Only ids in theorem_ids may appear as **Theorem**, **Lemma**, **Proposition** or **Corollary**. A result in state
  "disproved" may appear only as the counterexample or the corrected statement it proves.
- Other results are **Conjecture** or **Numerical observation**, with their evidence (search sizes, implementations).
- Only ids in verified_ids may be called verified, checked, proved or formalized in Lean. Results proved informally
  were checked by AI referees, not by a person: say so once in the introduction and in the limitations.
- Results in state "known" are prior work: describe them as known, never as new.
- Give proofs from the supplied informal proofs. You may reorganize and shorten them, but do not invent steps; if a
  step is only sketched in the evidence, say it is a sketch.
- Use $...$ and $$...$$ for mathematics. No run bookkeeping in the prose beyond the ledger ids."""


def _index(data):
    return [{"id": r["id"], "title": r["title"], "state": r["state"]} for r in data["results"]]


def planning_view(data):
    """All results, proofs shortened: enough to plan the paper."""
    results = [{**r, "proof": _clip(r.get("proof"), 1200)} if r.get("proof") else r
               for r in data["results"] if r["state"] not in ("refuted",)]
    return {**data, "results": results, "refuted": [x for x in _index(data) if x["state"] == "refuted"]}


def section_view(data, cites):
    """Full evidence for the results a section cites, and an index of the rest."""
    return {**data, "results": [r for r in data["results"] if r["id"] in set(cites)], "index": _index(data)}


def outline_prompt(data):
    return ("You are writing a research paper from the theorem ledger of a mathematical research study.\n" + GUIDE +
            "\n\nPlan the paper. Choose the main theorem(s) and the algorithm, order the sections so that each result"
            " is stated before it is used, and end with limitations and open problems. Return only a JSON object:\n"
            '{"title": str, "abstract": str (150-250 words), "sections": [{"heading": str, "plan": str (what the'
            ' section states and proves, 2-6 sentences), "cites": [ledger ids]}]} with 5 to 12 sections.\n\nEvidence:\n'
            + json.dumps(planning_view(data), ensure_ascii=False))


def section_prompt(data, outline, index):
    section = outline["sections"][index]
    return ("You are writing one section of a research paper from the theorem ledger of a mathematical study.\n"
            + GUIDE + "\n\nPaper outline:\n" + json.dumps(outline, ensure_ascii=False)
            + f"\n\nWrite section {index + 1}: \"{section['heading']}\". Plan: {section['plan']}\n"
            "Return only the Markdown body of this section (no section heading; ### subheadings are allowed)."
            " Number theorems and equations consistently with the outline order. Cite only results whose evidence is"
            " supplied below or listed in the index.\n\nEvidence:\n"
            + json.dumps(section_view(data, section.get("cites") or []), ensure_ascii=False))


def _parse_json(raw):
    text = raw.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    if fenced:
        text = fenced.group(1)
    start, end = text.find("{"), text.rfind("}")
    return json.loads(text[start:end + 1])


def validate_outline(raw, data, warn):
    outline = _parse_json(raw)
    known = {r["id"] for r in data["results"]}
    if not isinstance(outline.get("title"), str) or not outline["title"].strip():
        raise ValueError("The outline needs a title.")
    if not isinstance(outline.get("abstract"), str) or len(outline["abstract"].split()) < 60:
        raise ValueError("The abstract must have at least 60 words.")
    sections = outline.get("sections")
    if not isinstance(sections, list) or not 5 <= len(sections) <= 12:
        raise ValueError("The outline needs 5 to 12 sections.")
    headings = [s.get("heading", "").strip() for s in sections]
    if not all(headings) or len(set(headings)) != len(headings):
        raise ValueError("Section headings must be non-empty and distinct.")
    for s in sections:
        unknown = [c for c in s.get("cites") or [] if c not in known]
        if unknown:
            raise ValueError(f"Section '{s['heading']}' cites ids that are not in the ledger: {unknown}.")
        if not isinstance(s.get("plan"), str) or not s["plan"].strip():
            raise ValueError(f"Section '{s['heading']}' needs a plan.")
    check_status(outline["abstract"], data, warn, "abstract")
    return outline


def check_status(text, data, warn, where):
    states = {r["id"]: r["state"] for r in data["results"]}
    cited = set(RESULT_ID.findall(text))
    unknown = sorted(cited - set(states))
    if unknown:
        raise ValueError(f"{where}: ids not in the ledger: {unknown}.")
    for match in ENVIRONMENT.finditer(text):
        ids = RESULT_ID.findall(match.group(0))
        bad = [i for i in ids if states[i] not in THEOREM_STATES]
        if bad:
            raise ValueError(f"{where}: {match.group(1)} environment used for {bad} (states "
                             f"{[states[i] for i in bad]}); use Conjecture or Numerical observation.")
        if not ids:
            warn(f"{where}: a {match.group(1)} has no ledger id.")
    verified = set(data["verified_ids"])
    for line in text.splitlines():
        if LEAN_CLAIM.search(line):
            ids = set(RESULT_ID.findall(line))
            if not verified:
                raise ValueError(f"{where}: claims Lean verification, but no result is Lean-verified: {line[:160]}")
            if ids and not ids & verified:
                raise ValueError(f"{where}: claims Lean verification for {sorted(ids)}, which Lean has not verified.")
    return cited


def status_appendix(data, cited):
    rows = [r for r in data["results"] if r["id"] in cited]
    label = {**{s: "Lean kernel verified" for s in VERIFIED},
             **{s: "informal proof accepted by AI referee and analyst" for s in PROVED},
             **{s: "informal proof, referee only" for s in REFEREE_ONLY},
             **{s: "numerical evidence only" for s in NUMERICAL},
             "disproved": "disproved (informal disproof accepted)", "refuted": "refuted by a counterexample search",
             "known": "known in the literature", "escalated": "escalated to a person"}
    lines = ["## Appendix A. Status of the cited results", "",
             "Generated from the study ledger, not written by the model. AI-referee acceptance is not a substitute"
             " for a check by a person.", "", "| Id | Result | Status |", "|---|---|---|"]
    lines += [f"| {r['id']} | {r['title'].replace('|', '/')} | {label.get(r['state'], r['state'])} |" for r in rows]
    lines += ["", "## Appendix B. Statements as recorded in the ledger", ""]
    for r in rows:
        if r["state"] in THEOREM_STATES:
            lines += [f"**{r['id']}. {r['title']}.** {r['statement']}", ""]
    return "\n".join(lines)


def run_math_pipeline(run_dir, output_parent, generate, *, llm_review=False):
    output_parent.mkdir(parents=True, exist_ok=True)
    out = Path(mkdtemp(prefix=datetime.now().strftime("paper_%Y%m%d_%H%M%S_"), dir=output_parent))
    record = {"status": "running", "kind": "math_swarm", "source": str(Path(run_dir).resolve()), "calls": [],
              "warnings": []}

    def save():
        (out / "run.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def checked(name, prompt, validate):
        request = prompt
        for attempt in (1, 2):
            call = {"stage": name, "attempt": attempt, "prompt_sha256": sha256(request),
                    "prompt_characters": len(request)}
            record["calls"].append(call)
            record["stage"] = name
            save()
            print(name, flush=True)
            raw, metadata = generate(request)
            call.update(metadata)
            (out / f"{name}_response_{attempt}.txt").write_text(raw, encoding="utf-8")
            try:
                warnings = []
                value = validate(raw, warnings.append)
                record["warnings"] += [f"{name}: {w}" for w in warnings]
                return value
            except (ValueError, TypeError, KeyError) as exc:
                call["validation_error"] = str(exc)
                print(f"{name} attempt {attempt} failed validation: {exc}", file=sys.stderr, flush=True)
                if attempt == 2:
                    raise
                request = (prompt + "\n\nPrevious response:\n" + raw + "\n\nValidation feedback:\n" + str(exc)
                           + "\nCorrect the response using only the supplied evidence. Return the full response.")

    try:
        record["stage"] = "extract"
        data = extract(run_dir)
        record.update(study=data["study"], runs=data["runs"], verified_ids=data["verified_ids"],
                      theorem_ids=data["theorem_ids"])
        (out / "paper_input.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        outline = checked("outline", outline_prompt(data), lambda raw, warn: validate_outline(raw, data, warn))
        lines = [f"# {outline['title']}", "", outline["abstract"], ""]
        for s in outline["sections"]:
            lines += [f"## {s['heading']}", "", s["plan"], "", "Cites: " + ", ".join(s.get("cites") or []), ""]
        (out / "outline.md").write_text("\n".join(lines), encoding="utf-8")
        parts, cited = [], set(RESULT_ID.findall(outline["abstract"]))
        for index, section in enumerate(outline["sections"]):
            def validate(raw, warn, heading=section["heading"]):
                body = re.sub(r"^```(?:markdown)?\s*|\s*```$", "", raw.strip())
                body = re.sub(r"^#{1,2} [^\n]*\n", "", body)
                if len(body.split()) < 80:
                    raise ValueError("The section is too short (under 80 words).")
                return body, check_status(body, data, warn, heading)
            body, ids = checked(f"section_{index + 1}", section_prompt(data, outline, index), validate)
            parts.append(f"## {index + 1}. {section['heading']}\n\n{body}\n")
            cited |= ids
        paper = "\n".join([f"# {outline['title']}", "", "## Abstract", "", outline["abstract"], ""] + parts
                          + [status_appendix(data, cited)])
        (out / "paper.md").write_text(paper, encoding="utf-8")
        if llm_review:
            prompt = ("Review this mathematics manuscript. Check statements against the ledger evidence, unsupported"
                      " claims of novelty or verification, gaps in proofs, and undefined notation. Name the section,"
                      " quote the wording and suggest a correction. Plain-text notes only.\nEvidence:\n"
                      + json.dumps(data, ensure_ascii=False) + "\nManuscript:\n" + paper)
            try:
                notes, metadata = generate(prompt)
                record["review"] = {"status": "completed", "notes": notes.strip(), **metadata}
            except Exception as exc:  # an optional review never invalidates the saved paper
                record["review"] = {"status": "unavailable", "error": str(exc)}
        prose = paper.partition("## Appendix A.")[0]
        record.update(stage="complete", status="completed", cited=sorted(cited, key=lambda i: int(i[1:])),
                      prose_words=sum(len(line.split()) for line in prose.splitlines() if not line.startswith("#")))
    except Exception as exc:
        record.update(status="failed", error=str(exc))
        raise
    finally:
        save()
    return out
