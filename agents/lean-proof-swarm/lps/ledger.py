"""The theorem ledger: one durable record per result, per study, that outlives runs.

Discovery runs (research mode) read it as background, so a later run does not rediscover what an earlier one
found, and write new entries. The verification worker (verify mode) takes promoted entries from it, saves the
statement audit, the blueprint (lemma DAG) and every lemma's progress back into it, and resumes from it in the
next job. Proved lemmas go into a per-study library that later blueprints reuse; Lean "gotchas" learned from
failed proofs accumulate in it and are shown to provers.

A result moves forward through ``STATES``; ``SIDE_STATES`` end it. Every change goes through ``update``, which
takes a file lock, re-reads the file and writes it atomically, so a discovery job and a verify job on the same
server can share one ledger.

Storage: ``<root>/<study>/ledger.json`` (plus ``results/<id>/final.lean``). The root is the ``ledger_dir``
input, else ``LPS_LEDGER_DIR``, else ``$AGENT_CACHE_DIR/lean-mathlib/ledger`` (inside the cache this agent already
declares, so it persists on the server), else the run's output (not durable; the run says so). Every run also
exports the ledger to ``output/ledger/`` so it can be committed to git (tools/ledger_cli.py).
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import time
from contextlib import contextmanager
from pathlib import Path

VERSION = 1
STATES = ("conjecture", "numerically_supported", "informal_proof", "referee_accepted", "analysis_checked",
          "statement_frozen", "lemmas_in_progress", "kernel_verified", "human_confirmed")
SIDE_STATES = ("refuted", "disproved", "known", "escalated")
RANK = {s: i for i, s in enumerate(STATES)}
STUDY_OK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")

DEFAULT_GOTCHAS = [
    "Without `open`, scoped notation is unavailable: write `nhds x`, not `𝓝 x`; `Filter.atTop`, not `atTop`.",
    "`Matrix` has no norm instance by default: for norms, limits or derivatives of matrix-valued maps use "
    "`Fin n → Fin n → ℝ` (sup norm), or state the bound entrywise.",
    "`SimpleGraph.Connected` is a structure: build it with `SimpleGraph.Connected.mk` (preconnected proof), "
    "and get reachability with `h.preconnected u v`.",
    "Natural-number subtraction and division truncate: cast to ℝ or ℤ (`(n : ℝ)`) before subtracting or dividing.",
    "`exact?` is a search, not a proof: keep the whole `Try this:` suggestion, never a cut-off line of it.",
]


class LedgerError(ValueError):
    pass


def normalize(text: str) -> str:
    return " ".join(re.sub(r"[^\w∀∃≤≥<>=+\-*/^]+", " ", (text or "").lower()).split())


def _tokens(text: str) -> set[str]:
    return set(normalize(text).split())


def similarity(a: str, b: str) -> float:
    """Token Jaccard similarity of two statements (1.0: the same words)."""
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def default_root(out: Path | None = None) -> tuple[Path, bool]:
    """(root directory, durable). Durable means it outlives this run's output folder."""
    env = os.environ.get("LPS_LEDGER_DIR")
    if env:
        return Path(env), True
    cache = os.environ.get("LPS_CACHE_DIR") or os.environ.get("AGENT_CACHE_DIR")
    if cache:
        d = Path(cache) / "lean-mathlib"
        if d.is_dir() and os.access(d, os.W_OK | os.X_OK):
            return d / "ledger", True
    return Path(out or "output") / "ledger-store", False


def _empty(study: str) -> dict:
    return {"version": VERSION, "study": study, "created": _now(), "results": {}, "lemmas": {},
            "gotchas": [{"text": g, "source": "default", "t": _now()} for g in DEFAULT_GOTCHAS],
            "journal": [], "runs": []}


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class Ledger:
    def __init__(self, study: str, root: Path, durable: bool = True, log=print):
        if not STUDY_OK.match(study or ""):
            raise LedgerError("study must be 1-80 letters, digits, '_', '.' or '-', starting with a letter or digit")
        self.study, self.durable, self.log = study, durable, log
        self.dir = Path(root) / study
        self.dir.mkdir(parents=True, exist_ok=True)
        self.path = self.dir / "ledger.json"
        self._inside: dict | None = None
        self.data = self._read()

    # ------------------------------------------------------------------------------------------- storage
    @classmethod
    def open(cls, study: str, root: str | Path | None = None, out: Path | None = None, seed: dict | None = None,
             log=print, durable: bool = True) -> "Ledger":
        if root:
            led = cls(study, Path(root), durable, log)
        else:
            r, durable = default_root(out)
            led = cls(study, r, durable, log)
        if seed:
            led.merge(seed)
        return led

    def _read(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return _empty(self.study)
        except ValueError as exc:
            raise LedgerError(f"{self.path} is not valid JSON: {exc}") from None
        if not isinstance(data, dict) or data.get("version") != VERSION:
            raise LedgerError(f"{self.path} is not a version-{VERSION} ledger")
        for k, v in _empty(self.study).items():
            data.setdefault(k, v)
        return data

    def _write(self, data: dict) -> None:
        tmp = self.path.with_name(f"ledger.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        for _ in range(40):                     # Windows refuses to replace a file another process reads
            try:
                os.replace(tmp, self.path)
                return
            except PermissionError:
                time.sleep(0.05)
        os.replace(tmp, self.path)

    @contextmanager
    def update(self):
        """Lock, re-read, yield the data for changes, write. Changes made by other jobs are kept."""
        if self._inside is not None:            # nested: the outer update writes
            yield self._inside
            return
        from .lean_env import FileLock
        with FileLock(self.dir / "ledger.lock", timeout=600, log=lambda m: self.log("  waiting for the ledger lock"),
                      every=120, poll=0.1):
            data = self._read()
            self._inside = data
            try:
                yield data
            finally:
                self._inside = None
            self._write(data)
            self.data = data

    def reload(self) -> dict:
        self.data = self._read()
        return self.data

    # ------------------------------------------------------------------------------------------- results
    def results(self) -> list[dict]:
        return list(self.data["results"].values())

    def get(self, rid: str) -> dict | None:
        return self.data["results"].get(rid)

    def find_similar(self, statement: str, threshold: float = 0.85) -> dict | None:
        key = normalize(statement)
        best, score = None, 0.0
        for r in self.results():
            if normalize(r["statement"]) == key:
                return r
            s = similarity(r["statement"], statement)
            if s > score:
                best, score = r, s
        return best if score >= threshold else None

    def add(self, statement: str, *, title: str = "", kind: str = "universal", source: str = "", fixed: bool = False,
            lean_statement: str = "", extra: dict | None = None, threshold: float = 0.85) -> tuple[str, bool]:
        """(result id, is_new). A statement already in the ledger (or nearly the same words) is not added again."""
        statement = (statement or "").strip()
        if not statement:
            raise LedgerError("empty statement")
        with self.update() as data:
            self.data = data
            dup = self.find_similar(statement, threshold)
            if dup is not None:
                if fixed and not dup.get("fixed"):
                    dup["fixed"] = True
                    dup["priority"] = max(dup.get("priority", 0), 100)
                if lean_statement and not (dup.get("lean") or {}).get("given_statement"):
                    dup.setdefault("lean", {})["given_statement"] = lean_statement
                return dup["id"], False
            rid = f"R{len(data['results']) + 1}"
            while rid in data["results"]:
                rid = f"R{int(rid[1:]) + 1}"
            data["results"][rid] = {
                "id": rid, "title": (title or statement[:80])[:200], "statement": statement[:20000], "kind": kind,
                "source": source, "fixed": bool(fixed), "state": "conjecture", "priority": 100 if fixed else 0,
                "history": [{"state": "conjecture", "t": _now(), "note": source}], "flags": [], "evidence": {},
                "informal": {}, "promoted": False, "relevance": None, "novelty": None,
                "lean": {"given_statement": lean_statement} if lean_statement else {}, **(extra or {})}
            return rid, True

    def advance(self, rid: str, state: str, note: str = "", **fields) -> bool:
        """Move a result forward (never back) or into a side state; merge ``fields``. False if nothing changed."""
        if state not in RANK and state not in SIDE_STATES:
            raise LedgerError(f"unknown state {state!r}")
        with self.update() as data:
            r = data["results"].get(rid)
            if r is None:
                raise LedgerError(f"no result {rid}")
            for k, v in fields.items():
                if isinstance(v, dict) and isinstance(r.get(k), dict):
                    r[k].update(v)
                else:
                    r[k] = v
            cur = r["state"]
            if cur == state:
                return bool(fields)
            if state in RANK and (cur in SIDE_STATES or RANK[state] < RANK.get(cur, -1)):
                return bool(fields)         # never move back, and a side state is final unless set explicitly
            if state in SIDE_STATES and cur in ("kernel_verified", "human_confirmed"):
                return bool(fields)         # a kernel-checked result is not undone by later evidence
            r["state"] = state
            r["history"].append({"state": state, "t": _now(), "note": note[:500]})
            return True

    def set_fields(self, rid: str, **fields) -> None:
        self.advance(rid, self.get(rid)["state"] if self.get(rid) else "conjecture", **fields)

    def flag(self, rid: str, kind: str, text: str) -> None:
        with self.update() as data:
            r = data["results"][rid]
            if not any(f["kind"] == kind and f["text"] == text for f in r["flags"]):
                r["flags"].append({"kind": kind, "text": text[:1500], "t": _now()})

    def reopen(self, rid: str, state: str, note: str) -> None:
        """Move a result back (only for a human decision or a refuted proof)."""
        with self.update() as data:
            r = data["results"][rid]
            r["state"] = state
            r["history"].append({"state": state, "t": _now(), "note": note[:500]})

    # ------------------------------------------------------------------------------------- verification
    def queue(self) -> list[dict]:
        """Results the verification worker should work on, best first."""
        live = [r for r in self.results() if r["state"] not in SIDE_STATES
                and RANK.get(r["state"], 0) < RANK["kernel_verified"]
                and (r.get("promoted") or r.get("fixed") or (r.get("lean") or {}).get("given_statement"))]
        return sorted(live, key=lambda r: (-int(r.get("priority") or 0), -float(r.get("relevance") or 0),
                                           -RANK.get(r["state"], 0), int(r["id"][1:]) if r["id"][1:].isdigit() else 0))

    def approve(self, rid: str, sha256: str, by: str = "human") -> str:
        """Freeze the audited statement whose hash is ``sha256``. Returns what happened."""
        self.reload()
        r = self.get(rid)
        if r is None:
            raise LedgerError(f"no result {rid}")
        lean = r.get("lean") or {}
        cands = (lean.get("audit") or {}).get("candidates") or []
        pick = next((c for c in cands if c.get("sha256") == sha256), None)
        if pick is None:
            if (lean.get("statement") or {}).get("sha256") == sha256 and r["state"] == "statement_frozen":
                return f"{rid}: already frozen with this statement"
            raise LedgerError(f"{rid}: no audited statement has hash {sha256[:12]}; run verify to audit it first")
        stmt = {k: pick[k] for k in ("name", "binders", "conclusion", "sha256")}
        self.advance(rid, "statement_frozen", f"approved by {by}",
                     lean={"statement": stmt, "approved_sha": sha256, "approved_by": by, "approved_at": _now()})
        return f"{rid}: statement {sha256[:12]} frozen ({by})"

    # ----------------------------------------------------------------------------------- lemma library
    def library(self) -> dict:
        return self.data["lemmas"]

    def record_lemma(self, name: str, binders: str, conclusion: str, sha256: str, status: str, proof: str | None,
                     deps: list[str], result_id: str) -> str:
        """Add a proved (or disproved) lemma; returns the name it is stored under (unique per study)."""
        with self.update() as data:
            lib = data["lemmas"]
            for n, e in lib.items():
                if e["sha256"] == sha256:
                    if status == "proved" and e["status"] != "proved":
                        e.update(status=status, proof=proof, deps=deps)
                    if result_id not in e["results"]:
                        e["results"].append(result_id)
                    return n
            stored = name
            while stored in lib:
                stored = f"{name}_{result_id}" if stored == name else stored + "'"
            lib[stored] = {"name": stored, "binders": binders, "conclusion": conclusion, "sha256": sha256,
                           "status": status, "proof": proof, "deps": deps, "results": [result_id], "t": _now()}
            return stored

    def proved_lemmas(self) -> list[dict]:
        """Proved library lemmas in an order where every lemma comes after its dependencies."""
        lib = {n: e for n, e in self.library().items() if e["status"] == "proved"}
        out, seen = [], set()

        def visit(n, stack=()):
            if n in seen or n not in lib or n in stack:
                return
            for d in lib[n].get("deps") or []:
                visit(d, stack + (n,))
            seen.add(n)
            out.append(lib[n])
        for n in sorted(lib):
            visit(n)
        return [e for e in out if all(d in seen for d in e.get("deps") or [])]

    def library_lean(self, header: str = "") -> str:
        body = "".join(f"theorem {e['name']}{' ' + e['binders'] if e['binders'] else ''} : {e['conclusion']} :=\n"
                       f"  {_indent(e['proof'] or 'by sorry')}\n\n" for e in self.proved_lemmas())
        return (header or "import Mathlib\n\nset_option autoImplicit false\n\n") + \
            f"-- Proved lemma library of study {self.study} (lean-proof-swarm ledger).\n\nnamespace LPSRun\n\n" + \
            body + "end LPSRun\n"

    # ------------------------------------------------------------------------------------------ gotchas
    def gotchas(self) -> list[str]:
        return [g["text"] for g in self.data["gotchas"]]

    def add_gotcha(self, text: str, source: str) -> bool:
        text = " ".join(str(text or "").split())[:400]
        if len(text) < 12:
            return False
        with self.update() as data:
            if any(similarity(g["text"], text) > 0.8 for g in data["gotchas"]):
                return False
            data["gotchas"].append({"text": text, "source": source, "t": _now()})
            data["gotchas"] = data["gotchas"][-80:]
            return True

    # ------------------------------------------------------------------------------------------ journal
    def note(self, text: str, source: str) -> None:
        if not str(text or "").strip():
            return
        with self.update() as data:
            data["journal"].append({"text": str(text)[:4000], "source": source, "t": _now()})
            data["journal"] = data["journal"][-60:]

    def record_run(self, info: dict) -> None:
        with self.update() as data:
            data["runs"].append({**info, "t": _now()})
            data["runs"] = data["runs"][-200:]

    def digest(self, limit: int = 30, chars: int = 400) -> str:
        """What earlier runs established, for discovery prompts (strongest results first)."""
        rows = sorted(self.results(), key=lambda r: (-(RANK.get(r["state"], -1) if r["state"] in RANK else 0.5),
                                                     r["id"]))
        lines = []
        for r in rows[:limit]:
            extra = ""
            if r["state"] == "lemmas_in_progress":
                p = (r.get("lean") or {}).get("progress") or {}
                extra = f" ({p.get('proved', 0)}/{p.get('total', '?')} lemmas proved in Lean)"
            lines.append(f"- [{r['id']}, {r['state']}{extra}] {r['statement'][:chars]}")
        journal = [f"- {j['text'][:600]}" for j in self.data["journal"][-6:]]
        return ("Results already in the study ledger (do not propose these again; build on them):\n"
                + ("\n".join(lines) or "(none)")
                + ("\n\nResearch journal (latest notes):\n" + "\n".join(journal) if journal else ""))

    # ----------------------------------------------------------------------------------- import/export
    def merge(self, seed: dict) -> int:
        """Merge an exported ledger (for example one kept in git) into this one; returns results added or advanced.
        Results are matched by statement; lemmas by hash; nothing already further along is moved back."""
        if not isinstance(seed, dict) or not isinstance(seed.get("results"), dict):
            raise LedgerError("ledger seed must be an exported ledger.json object")
        changed = 0
        with self.update() as data:
            self.data = data
            for r in seed["results"].values():
                if not isinstance(r, dict) or not r.get("statement"):
                    continue
                mine = self.find_similar(r["statement"], 1.01)          # exact statement match only
                if mine is None:
                    rid = f"R{len(data['results']) + 1}"
                    while rid in data["results"]:
                        rid = f"R{int(rid[1:]) + 1}"
                    data["results"][rid] = {**copy.deepcopy(r), "id": rid}
                    changed += 1
                elif _ahead(r["state"], mine["state"]):
                    keep = mine["id"]
                    data["results"][keep] = {**copy.deepcopy(r), "id": keep}
                    changed += 1
            for n, e in (seed.get("lemmas") or {}).items():
                if isinstance(e, dict) and not any(x["sha256"] == e.get("sha256") for x in data["lemmas"].values()):
                    data["lemmas"].setdefault(n, copy.deepcopy(e))
            have = {g["text"] for g in data["gotchas"]}
            data["gotchas"] += [g for g in seed.get("gotchas") or [] if isinstance(g, dict) and g.get("text") not in have]
            if not data["journal"]:
                data["journal"] = list(seed.get("journal") or [])[-60:]
        return changed

    def export(self, folder: Path, header: str = "") -> Path:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        data = self.reload()
        (folder / "ledger.json").write_text(json.dumps(data, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        (folder / "Library.lean").write_text(self.library_lean(header), encoding="utf-8", newline="\n")
        (folder / "gotchas.md").write_text("# Lean gotchas\n\n" + "".join(f"- {g}\n" for g in self.gotchas()),
                                           encoding="utf-8")
        (folder / "summary.md").write_text(summary(data), encoding="utf-8")
        for r in data["results"].values():
            src = self.dir / "results" / r["id"] / "final.lean"
            if src.is_file():
                (folder / "results" / r["id"]).mkdir(parents=True, exist_ok=True)
                (folder / "results" / r["id"] / "final.lean").write_bytes(src.read_bytes())
        return folder

    def save_file(self, rid: str, name: str, text: str) -> Path:
        d = self.dir / "results" / rid
        d.mkdir(parents=True, exist_ok=True)
        (d / name).write_text(text, encoding="utf-8", newline="\n")
        return d / name


def _ahead(a: str, b: str) -> bool:
    if a == b:
        return False
    if a in SIDE_STATES or b in SIDE_STATES:
        return a in SIDE_STATES and b not in ("kernel_verified", "human_confirmed")
    return RANK.get(a, -1) > RANK.get(b, -1)


def _indent(proof: str) -> str:
    lines = (proof or "").strip().splitlines() or [""]
    return "\n".join([lines[0]] + [("  " + ln) if ln.strip() else "" for ln in lines[1:]])


def statement_hash(binders: str, conclusion: str) -> str:
    norm = " ".join((binders or "").split()) + " : " + " ".join((conclusion or "").split())
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def summary(data: dict) -> str:
    """A short Markdown table of the ledger, for people."""
    rows = []
    for r in sorted(data["results"].values(), key=lambda r: int(r["id"][1:]) if r["id"][1:].isdigit() else 0):
        lean = r.get("lean") or {}
        prog = lean.get("progress") or {}
        status = r["state"] + (f" {prog.get('proved', 0)}/{prog.get('total')}" if prog.get("total") else "")
        wait = ""
        if (lean.get("audit") or {}).get("candidates") and r["state"] == "analysis_checked":
            wait = "awaiting approval: " + ", ".join(c["sha256"][:12] for c in lean["audit"]["candidates"][:2])
        flags = "; ".join(f["text"][:120] for f in r.get("flags") or [])[:300]
        rows.append(f"| {r['id']} | {status} | {'yes' if r.get('promoted') else ''}{' fixed' if r.get('fixed') else ''} | "
                    f"{r['title'][:70].replace('|', '/')} | {(wait or flags).replace('|', '/')} |")
    lib = [e for e in data["lemmas"].values() if e["status"] == "proved"]
    return (f"# Ledger of study {data['study']}\n\n| id | state | queued | title | waiting on / flags |\n|---|---|---|---|---|\n"
            + "\n".join(rows) + f"\n\nProved lemmas in the library: {len(lib)}. Gotchas: {len(data['gotchas'])}.\n")
