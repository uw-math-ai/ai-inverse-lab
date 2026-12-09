"""Counterexample and construction search: a model writes the program, agents/lean-proof-sandbox runs it.

The sandbox has no network and no credential. Its verdict is evidence, not proof: the program may misread the
claim. Verdicts: hit (exact counterexample, or witness for an existence claim), suspect (found, but not
confirmed exactly), none (nothing found, and the search did find its control), no_power (nothing found, control
included), no_cases (almost nothing satisfied the hypotheses), error, untested.
"""
from __future__ import annotations

import json

from . import prompts
from .llm import extract_json

RETRY = ("error", "no_power", "no_cases")


def run(d, items: list[dict], req, seconds: float, log=print, role: str = "experimenter") -> dict[str, dict]:
    """items: {id, title, statement, kind, test_plan, lens?}. One repair round for programs that did not work.
    ``role`` is experimenter, or refuter (an adversarial search after a proof was accepted; ``lens`` says where)."""
    records = {i["id"]: {"verdict": "untested", "kind": i["kind"], "program": "", "notes": ""} for i in items}
    todo, failure = list(items), {}
    for attempt in range(2):
        if not todo:
            break
        replies = d.gather([(role, req(role, prompts.experimenter(
            i["statement"], i["kind"], i.get("test_plan") or "", failure.get(i["id"], "")),
            {"title": i["title"], "attempt": attempt, "lens": i.get("lens", "")}), f"{i['id']}-{attempt}")
            for i in todo])
        jobs, empty = [], []
        for i, f in zip(todo, replies):
            data = extract_json((f.response or {}).get("text") or "")
            data = data if isinstance(data, dict) else {}
            program = data.get("program")
            if isinstance(program, str) and program.strip():
                records[i["id"]].update(program=program, notes=str(data.get("notes") or "")[:1000])
                jobs.append((i, program))
            elif not records[i["id"]]["program"]:
                records[i["id"]]["notes"] = str(data.get("notes") or f.error or "no program returned")[:1000]
                if f.ok:
                    empty.append(i)
        done = d.gather([("sandbox", {"job": {"kind": i["kind"], "seconds": seconds, "seed": attempt}, "program": p},
                          f"{i['id']}-{attempt}") for i, p in jobs])
        # A weak model sometimes declines because it cannot think of a control (a smoke run with a small model
        # declined "n^3 <= 3^n for n >= 3" this way): ask once more, saying how to pick one.
        todo = list(empty)
        for i in empty:
            failure[i["id"]] = (f"You returned no program ({records[i['id']]['notes'][:300]}). A claim about finite "
                                "objects can always be tested. For `control`, take the claim and make it slightly "
                                "too strong, so that it is false for some small case: a strict inequality instead of "
                                "<=, a constant shifted by one, a threshold moved by one, or dropping a hypothesis. "
                                "For an existence claim, use a weaker property that small objects have. Write the "
                                "program.")
        for (i, program), f in zip(jobs, done):
            res = (f.response or {}).get("result")
            if not isinstance(res, dict):
                res = {"verdict": "error", "error": f.error or "no result from the sandbox"}
            records[i["id"]].update({"verdict": "error", "error": None, **res})
            log(f"  search {i['id']} ({i['title'][:60]}): {records[i['id']]['verdict']}, {res.get('cases_tested', 0)} cases")
            if records[i["id"]]["verdict"] in RETRY:
                todo.append(i)
                why = {"no_power": "the search did not find a hit for `control` either",
                       "no_cases": f"only {res.get('cases_tested')} of {res.get('cases_seen')} instances met the hypotheses"}
                failure[i["id"]] = f"{res.get('error') or why.get(res['verdict'], '')}\n\n{program[:12000]}"
    return records


def evidence(r: dict) -> str:
    """One sentence on what the search showed."""
    v, n, exists = r.get("verdict"), r.get("cases_tested") or 0, r.get("kind") == "existence"
    if v == "hit":
        return f"it found an exact {'witness' if exists else 'counterexample'}: {r.get('hit')}"
    if v == "suspect":
        return f"it found a possible {'witness' if exists else 'counterexample'}, not confirmed exactly: {(r.get('suspects') or ['?'])[0]}"
    if v == "none":
        near = f" Closest case: {r['closest']['instance'][:500]}." if r.get("closest") else ""
        return f"it found no {'witness' if exists else 'counterexample'} in {n} cases.{near}"
    return f"it was inconclusive ({v}); {r.get('notes') or r.get('error') or ''}"[:600]


def implement(d, items: list[dict], req, topic: str, seconds: float, log=print) -> dict[str, dict]:
    """Implementers: a model codes the algorithm or construction of each claim, the sandbox runs it on synthetic
    data (job kind numerics). items: {id, title, statement, evidence}. Verdicts: ok, contradicts, error, skipped."""
    records = {i["id"]: {"verdict": "skipped", "program": "", "notes": ""} for i in items}
    todo, failure = list(items), {}
    for attempt in range(2):
        if not todo:
            break
        replies = d.gather([("implementer", req("implementer", prompts.implementer(
            topic, i["statement"], i.get("evidence") or "", failure.get(i["id"], "")),
            {"title": i["title"], "attempt": attempt}), f"{i['id']}-impl{attempt}") for i in todo])
        jobs = []
        for i, f in zip(todo, replies):
            data = extract_json((f.response or {}).get("text") or "")
            data = data if isinstance(data, dict) else {}
            program = data.get("program")
            if isinstance(program, str) and program.strip():
                records[i["id"]].update(program=program, notes=str(data.get("notes") or "")[:1000])
                jobs.append((i, program))
            elif not records[i["id"]]["program"]:
                records[i["id"]]["notes"] = str(data.get("notes") or f.error or "no program (nothing to implement)")[:1000]
        done = d.gather([("sandbox", {"job": {"kind": "numerics", "seconds": seconds, "seed": attempt}, "program": p},
                          f"{i['id']}-impl{attempt}") for i, p in jobs])
        todo = []
        for (i, program), f in zip(jobs, done):
            res = (f.response or {}).get("result")
            if not isinstance(res, dict):
                res = {"verdict": "error", "error": f.error or "no result from the sandbox"}
            records[i["id"]].update({"verdict": "error", "error": None, **res})
            log(f"  implementer {i['id']} ({i['title'][:60]}): {records[i['id']]['verdict']}")
            if records[i["id"]]["verdict"] == "error":
                todo.append(i)
                failure[i["id"]] = f"{res.get('error') or ''}\n\n{program[:12000]}"
    return records


def numerics_evidence(r: dict | None) -> str:
    if not r or r.get("verdict") in (None, "skipped"):
        return ""
    if r["verdict"] == "error":
        return f"the implementation failed ({str(r.get('error') or '')[:200]})"
    bad = [c["claim"] for c in r.get("checks") or [] if not c["holds"]]
    metrics = json.dumps(r.get("metrics"), ensure_ascii=False, default=str)[:700]
    return (f"implemented and run on synthetic data: {'checks FAILED: ' + '; '.join(bad)[:400] if bad else 'every check held'}"
            f" ({len(r.get('checks') or [])} checks); results {metrics}")
