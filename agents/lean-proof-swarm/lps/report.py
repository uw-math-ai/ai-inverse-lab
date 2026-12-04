"""report.md from the result dictionary (everything in it is also in result.json)."""
from __future__ import annotations


def render(r: dict, cfg: dict) -> str:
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
          f"prelude: {', '.join(lean.get('prelude', [])) if lean else '-'}."]
    if lean and lean.get("notes"):
        L += [f"- {x}" for x in lean["notes"]]
    L += ["", f"Preset `{cfg.get('preset')}`, llm `{cfg.get('llm')}`, lead tier `{cfg.get('lead_tier')}`.", ""]
    return "\n".join(L)
