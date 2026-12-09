"""report.md from the result dictionary (everything in it is also in result.json)."""
from __future__ import annotations

from . import experiments


MEANING = {                     # strongest result first; also the order of the report
    "kernel_verified": "Lean proved it. Check by hand that the Lean statement says the same thing.",
    "kernel_disproved": "Lean proved its negation. Check by hand that the Lean statement says the same thing.",
    "lean_statement_doubtful": "Lean accepted a proof, but the Lean statement may not match the conjecture.",
    "informal_proof": "Written proof accepted by an AI referee. Not verified: a person must check it.",
    "informal_disproof": "Written disproof accepted by an AI referee. Not verified: a person must check it.",
    "constructed": "The search built an exact example. Check that the program states the claim correctly.",
    "survived_search": "No counterexample found. This is evidence, not proof.",
    "suspected_witness": "Possible example, not confirmed exactly.",
    "suspected_counterexample": "Possible counterexample, not confirmed exactly.",
    "untested": "The search was inconclusive.",
    "no_witness_found": "The search found no example.",
    "known": "Judged to be known, or to follow easily from something known.",
    "refuted": "The search found an exact counterexample. Check that the program states the claim correctly.",
}


def models_section(sub: dict | None) -> list[str]:
    """Which connection/model served the calls, and the fallbacks taken."""
    m = (sub or {}).get("models") or {}
    calls = m.get("calls_by_route") or {}
    if not calls and not m.get("fallbacks"):
        return []
    L = ["", "## Model routing", "", "| Route (connection/model@tier) | Calls | Failed | Models reported | Roles |",
         "|---|---|---|---|---|"]
    for route, c in sorted(calls.items(), key=lambda kv: -kv[1]["calls"]):
        served = ", ".join(f"{k} ({v})" for k, v in c.get("served_models", {}).items()) or "-"
        roles = ", ".join(f"{k} {v}" for k, v in c.get("roles", {}).items())
        L += [f"| `{route}` | {c['calls']} | {c['failed']} | {served} | {roles} |"]
    L += ["", f"Fallbacks taken: {m.get('fallbacks', 0)}."]
    for e in m.get("fallback_events") or []:
        L += [f"- {e.get('role')}: {e.get('kind')} on `{e.get('from')}` -> `{e.get('to') or 'none left'}` "
              f"({str(e.get('reason') or '')[:160]})"]
    dead = (m.get("routing") or {}).get("dead") or []
    if dead:
        L += ["", "Routes used up during the run: " + "; ".join(f"`{'/'.join(str(x) for x in d['route'] if x)}`"
                                                             for d in dead)]
    return L


def render_research(r: dict, cfg: dict) -> str:
    order = list(MEANING)
    items = sorted(r["conjectures"], key=lambda c: order.index(c["outcome"].removeprefix("partial_")))
    L = ["# Research report", "", f"**Topic:** {r['topic']}", "",
         f"{len(items)} conjectures, {r['seconds']:.0f} s, {r['subagents']['spawned']} subagents, "
         f"${r['subagents']['cost_usd']} reported.", "",
         "Nothing here is established as new. The novelty check covers TheoremSearch and the model's own knowledge, "
         "so search the literature before claiming a result.", "",
         "| ID | Conjecture | Outcome | Novelty |", "|---|---|---|---|"]
    L += [f"| {c['id']} | {c['title'].replace('|', '/')} | {c['outcome']} | {c.get('novelty') or '-'} |" for c in items]
    for c in items:
        o = c["outcome"]
        L += ["", f"## {c['id']}: {c['title']}", "", c["statement"], "",
              f"**{o}.** " + ("Only for the weaker statement below. " if o.startswith("partial_") else "")
              + MEANING[o.removeprefix("partial_")], "", f"- Computer search: {experiments.evidence(c['search'])}"]
        if c.get("fixed"):
            L += ["- Mandatory target (from the input)."]
        if c.get("reason"):
            L += [f"- Selector: novelty {c.get('novelty')}, constructive {c.get('constructive') or '?'}/5, provable "
                  f"{c.get('provable') or '?'}/5, interest {c.get('interest')}/5. {c['reason']}"]
        if (c.get("library") or {}).get("status") not in (None, "no_match_found"):
            L += [f"- Librarian: {c['library']['status']} ({', '.join(c['library']['references']) or 'no reference'}). "
                  f"{c['library']['note']}"]
        if c.get("numerics"):
            L += [f"- Implementation: {experiments.numerics_evidence(c['numerics']) or c['numerics'].get('notes') or '-'}"]
        if c.get("refuters"):
            x = c["refuters"]
            L += [f"- Refuters: {x['searches']} adversarial searches, "
                  + (f"COUNTEREXAMPLE {x['hits'][0]}" if x["hits"] else "no counterexample")]
        if c.get("promotion"):
            pr = c["promotion"]
            L += [f"- Verification queue: " + (f"promoted as {c.get('ledger_id')}" if pr["promoted"] else
                                                "not promoted (" + "; ".join(pr["reasons"]) + ")")]
        for h in ((c.get("literature") or {}).get("hits") or [])[:3]:
            L += [f"- Related: [{h.get('title') or h.get('id')}]({h.get('link') or ''}) ({h.get('year') or '?'}) {h.get('name') or ''}"]
        f, i = c.get("formal"), c.get("informal")
        if f:
            L += [f"- Lean: {f.get('status')}" + (f" ({f['error'][:300]})" if f.get("error") else "")
                  + (f"; files in `{c['id']}/`" if f.get("claim_type") else "")]
            st = f.get("statement")
            if st:
                L += ["", "```lean", f"theorem {st['name']} {st['binders']} : {st['conclusion']}", "```"]
        if i and i.get("proof"):
            if i["status"] == "partial":
                L += ["", f"Statement actually proved: {i['proved_statement'] or '(not given)'}"]
            L += ["", f"### Informal {i['status']} ({'accepted by the referee and the analyst' if i['accepted'] else 'NOT accepted'})",
                  "", i["proof"], ""]
            L += [f"- analyst, **{x.get('severity')}** ({x.get('line', '')}): {x.get('text')}"
                  for x in (i.get("analysis") or {}).get("issues") or [] if isinstance(x, dict)]
            L += [f"- **{x.get('severity')}**: {x.get('text')}" for x in (i.get("referee") or {}).get("objections") or []
                  if isinstance(x, dict)]
    ref = r.get("refutation") or {}
    if ref.get("claims"):
        L += ["", "## Refutation rate", "", f"{ref['refuted']} of {ref['claims']} referee-accepted claims were broken by "
              f"{ref['searches']} adversarial searches (rate {ref['rate']:.0%}). A rate that stays at 0% means the "
              "refuters are too weak, not that the proofs are right."]
    if r.get("directions"):
        L += ["", "## Research director", ""]
        for d in r["directions"]:
            L += [f"- Round {d['round']}: " + "; ".join(d["directions"]) if d["directions"] else
                  f"- Round {d['round']}: no directions ({d.get('error') or 'empty'})"]
            if d.get("journal"):
                L += [f"  - Journal: {d['journal'][:600]}"]
    if r.get("ledger"):
        led = r["ledger"]
        L += ["", "## Ledger", "", f"Study `{led['study']}` ({'durable' if led['durable'] else 'NOT durable: this run only'}). "
              f"Promoted to the verification queue: {', '.join(x['ledger_id'] or x['id'] for x in r.get('promoted') or []) or 'none'}. "
              f"Skipped as already in the ledger: {len(r.get('duplicates_skipped') or [])}. Export: `ledger/`."]
    L += models_section(r.get("subagents"))
    if r["notes"]:
        L += ["", "## Notes", ""] + [f"- {n}" for n in r["notes"]]
    L += ["", "Search programs and full records are in `conjectures.json`.", ""]
    return "\n".join(L)


def render_verify(r: dict, cfg: dict) -> str:
    L = ["# Verification report", "", f"**Study:** {r['study']} ({'durable ledger' if r['ledger']['durable'] else 'ledger NOT durable'})",
         "", f"Status {r['status']}, {r['seconds']:.0f} s, {r['subagents']['spawned']} subagents, "
         f"{len(r['slices'])} slices.", "", "| ID | State | Lean progress | Title |", "|---|---|---|---|"]
    for x in r["results"]:
        p = x.get("progress") or {}
        prog = f"{p.get('proved', 0)}/{p.get('total')}" if p.get("total") else "-"
        if p.get("escalated"):
            prog += f"; escalated: {', '.join(p['escalated'])}"
        L += [f"| {x['id']} | {x['state']} | {prog} | {x['title'][:80].replace('|', '/')} |"]
    if r["pending_approval"]:
        L += ["", "## Statements waiting for your approval", "",
              "Read each Lean statement. If it says exactly what the claim says, approve it in the next verify run with "
              "the input `approve: [{\"id\": ..., \"sha256\": ...}]` (or `tools/ledger_cli.py approve`).", ""]
        for x in r["pending_approval"]:
            L += [f"### {x['id']}: {x['title']}", "", f"Independent formalizations: equivalence **{x['equivalence']}**.", ""]
            for c in x["candidates"]:
                L += ["```lean", c["lean"], "```", f"sha256 `{c['sha256']}`" + (" — VACUOUS hypotheses" if c["vacuous"] else ""), ""]
    flags = [(x["id"], f) for x in r["results"] for f in x.get("flags") or []]
    if flags:
        L += ["", "## Flags", ""] + [f"- {rid} [{f['kind']}]: {f['text']}" for rid, f in flags]
    if r["slices"]:
        L += ["", "## Slices", "", "| Result | Sweep | Status | Proved | Seconds | Subagents |", "|---|---|---|---|---|---|"]
        L += [f"| {s['id']} | {s['sweep']} | {s['status']} | {(s.get('progress') or {}).get('proved', '-')}/"
              f"{(s.get('progress') or {}).get('total', '-')} | {s.get('seconds')} | {s.get('spawned')} |" for s in r["slices"]]
    L += models_section(r.get("subagents"))
    if r["notes"]:
        L += ["", "## Notes", ""] + [f"- {n}" for n in r["notes"]]
    L += ["", "The full ledger, the proved-lemma library (`Library.lean`) and the gotchas are in `ledger/`.", ""]
    return "\n".join(L)


def render(r: dict, cfg: dict) -> str:
    if r.get("mode") == "research":
        return render_research(r, cfg)
    if r.get("mode") == "verify":
        return render_verify(r, cfg)
    st = r.get("statement") or {}
    L = ["# Lean proof swarm report", ""]
    L += [f"**Outcome:** {r.get('status')} · **claim type:** `{r.get('claim_type')}` · "
          f"{r.get('seconds', 0):.0f} s · {r.get('lean_compiles', 0)} Lean compiles"]
    if r.get("error"):
        L += ["", f"**Error:** {r['error']}"]
    L += ["", "## Statement", "", f"Source: {r.get('statement_source') or '-'}"
          + ("" if r.get("statement_signed") else " — **not human-signed: check it before relying on the result**")]
    if st:
        L += ["", "```lean", f"theorem {st.get('name')} {st.get('binders', '')} : {st.get('conclusion')}".replace("  ", " "),
              "```", f"SHA-256 `{st.get('sha256', '')[:16]}…`"]
    if r.get("vacuous_hypotheses"):
        L += ["", "**Warning:** the hypotheses are contradictory (automation proved `False` from them), so the "
                  "theorem is vacuous."]
    f = r.get("formalization")
    if f:
        L += ["", f"Formalizer candidates: {len(f.get('candidates', []))}, elaborated: {len(f.get('elaborated', []))}, "
                  f"vacuous: {len(f.get('vacuous', []))}."]
        if f.get("judge"):
            j = f["judge"]
            L += [f"Judge: choice {j.get('choice')}, faithful={j.get('faithful')}; concerns: "
                  f"{'; '.join(map(str, j.get('concerns') or [])) or 'none'}"]
    g = r.get("gate")
    L += ["", "## Kernel gate", ""]
    if g:
        L += [f"Passed ({g.get('verdict')}). Axioms: `{', '.join(g.get('axioms') or []) or 'none'}` "
              f"(allowed: propext, Classical.choice, Quot.sound). Helper lemmas in the final file: "
              f"{len(g.get('lemmas') or [])}. The checked file is `final.lean`."]
    else:
        L += ["Not passed: nothing in this run is verified."]
    st_test = r.get("self_test") or {}
    if st_test and "skipped" not in st_test:
        L += ["", f"Gate self-test: true canary accepted={st_test.get('true_accepted')}, false canary rejected="
                  f"{st_test.get('false_rejected')}, sorry flagged={st_test.get('sorry_flagged')}, "
                  f"native_decide flagged={st_test.get('native_flagged')}."]
    if r.get("search"):
        L += ["", "## Computer search", "", f"Before proving: {experiments.evidence(r['search'])}"]
    c = r.get("critic")
    if c:
        L += ["", "## Critic", "", f"Faithful: {c.get('faithful')} · vacuous: {c.get('vacuous')} · tier {c.get('tier')}"]
        for o in c.get("objections") or []:
            if isinstance(o, dict):
                L += [f"- **{o.get('severity')}**: {o.get('text')} (`{str(o.get('quote', ''))[:120]}`)"]
        if c.get("summary"):
            L += ["", str(c["summary"])]
    L += ["", "## Blueprint", "", "| Node | Kind | Status | Closed by | Attempts | Uses |", "|---|---|---|---|---|---|"]
    for n in r.get("nodes") or []:
        L += [f"| `{n['name']}` | {n['kind']} | {n['status']} | {n.get('closed_by') or '-'} | {n['attempts']} | "
              f"{', '.join(n.get('uses') or []) or '-'} |"]
    s = r.get("subagents")
    if s:
        L += ["", "## Subagents", "", f"Spawned {s['spawned']} ({', '.join(f'{k}: {v}' for k, v in s['by_role'].items())}); "
                  f"failed {s['failed']}; astra routing {'on' if s['astra_routing'] else 'off'}; "
                  f"{s['tokens']} tokens, ${s['cost_usd']} reported."]
        cl = s.get("lean_in_subagents") or {}
        if cl.get("enabled"):
            L += ["", f"Lean in subagents: {cl.get('calls', 0)} calls compiled their own output "
                      f"({cl.get('rounds', 0)} rounds); {cl.get('accepted_or_elaborated', 0)} returned something Lean "
                      "accepted. The parent re-checked everything."]
        if cl.get("not_used"):
            L += [f"Lean not used in some subagents: {'; '.join(cl['not_used'])}"]
        L += models_section(s)
    lit = r.get("literature") or {}
    if lit:
        L += ["", "## Literature (TheoremSearch)", ""]
        for k, v in lit.items():
            L += [f"- {k}: {v['hits']} hits" + (f" (error: {v['error']})" if v.get("error") else "")]
        L += ["", "Hits are in `literature.json`. A result is not new until a person has checked them."]
    if r.get("notes"):
        L += ["", "## Notes", ""] + [f"- {x}" for x in r["notes"]]
    lean = r.get("lean")
    L += ["", "## Environment", "", f"Lean: {lean.get('version') if lean else 'none'} ({lean.get('mode') if lean else '-'}); "
          f"imports: {', '.join(lean.get('prelude', [])) if lean else '-'}."]
    if lean and lean.get("mathlib"):
        ml = lean["mathlib"]
        L += [f"Mathlib {ml.get('mathlib_tag') or ''} at commit `{ml.get('mathlib_rev')}` (installed {ml.get('installed_at')})."]
    if lean and lean.get("notes"):
        L += [f"- {x}" for x in lean["notes"]]
    L += ["", f"Preset `{cfg.get('preset')}`, llm `{cfg.get('llm')}`, lead tier `{cfg.get('lead_tier')}`.", ""]
    return "\n".join(L)
