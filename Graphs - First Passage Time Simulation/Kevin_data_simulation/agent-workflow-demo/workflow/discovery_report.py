"""Readable, evidence-linked reports of conjecture and proof trajectories."""


def cell(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def render_discovery_report(state):
    candidates = state["candidates"]
    records = state["records"]
    verified = [c for c in candidates if c.get("verified")]
    reused = [c for c in candidates if c.get("reuse_verified")]
    authored = sum(not c.get("encoding_of") for c in candidates)
    lines = ["# Conjecture generation and proof experiment", "",
             "## Outcome", "",
             f"Research brief: {state['brief']}", "",
             f"Status: **{state['status']}**. Stop reason: `{state['stop_reason'] or 'not stopped'}`.", "",
             f"**{authored} CA-authored drafts, {len(candidates) - authored} separate encoding versions; {len(verified)} verified statements; {len(reused)} checked reuse results.**",
             f"Imported checked results: {len(state.get('imported_candidate_ids', []))}. Newly verified results in this run: {sum(c['id'] not in state.get('imported_candidate_ids', []) for c in verified)}." if state.get('imported_candidate_ids') else "",
             f"Proof loops started: **{state['loops_started']} / {state['max_loops']}**. Model requests: **{state['model_calls']} / {state['max_calls']}**.", "",
             "The loop cap is a maximum, not a requirement to spend all 30 attempts. Draft generation and statement review are setup calls under the same global model-call cap. Every proof retry and transfer attempt consumes a proof loop. A completed orchestration step does not imply a proof succeeded.", "",
             f"Author and statement reviewer model: `{state['model']}`. Formalizer: `{state['formalizer_model']}`.", "",
             "This is a narrow algebra research-workflow experiment. CA chooses the mathematical claims. A statement formalizer can translate an unchanged CA claim into a new encoding version; the server renders validated polynomial relations into universally quantified field statements. No claim of mathematical novelty or hidden-potential recovery is made.", "",
             "## Main findings", "",
             f"- Claim generation produced {authored} drafts; {sum(c.get('status') == 'invalid_draft' for c in candidates)} could not be expressed in the supported statement language.",
             f"- Exact rational screening rejected {sum(c.get('screen', {}).get('status') == 'counterexample' for c in candidates)} encodings. Screening and prose-to-formula alignment must be checked before proof search.",
             f"- Lean verified {len(verified)} frozen statements. A successful formalizer or bounded tactic completion is recorded separately from the author's initial certificate.",
             ("- A follow-up proof contains a checked reference to an earlier generated theorem. This demonstrates formal reuse within this narrow experiment." if reused else "- Checked reuse has not been demonstrated in this run. A verified starting lemma alone does not complete the proposed research cycle."), "",
             "## Workflow", "",
             "```mermaid", "flowchart LR", "A[CA proposes conjectures] --> B[Exact rational screening]",
             "B --> C[Skeptic statement review]", "C --> D[Recorded operator review and freeze]",
             "D --> E[CA proof attempt]", "E --> F[Lean and optional formalizer]",
             "F -->|Unresolved| E", "F -->|Verified| G[Checked lemma]", "G --> H[CA proposes a follow-up]",
             "H --> B", "```", "",
             "Every frozen target has a content fingerprint. Proof repair cannot edit its assumptions or conclusion. Operator reviews are labelled assistant or human; an assistant review is not presented as independent human approval. Critic opinions and finite screening are separate from kernel verification.", "",
             "## Generated conjectures", "",
             "| ID | CA title | State | Rational screen | Frozen fingerprint |",
             "| --- | --- | --- | --- | --- |"]
    for c in candidates:
        lines.append(f"| {c['id']} | {cell(c['draft']['title'])} | {c['status']} | {c.get('screen', {}).get('status', 'not run')} | {c.get('fingerprint', 'not frozen')[:16]} |")
    for c in candidates:
        lines += ["", f"### {c['id']} {c['draft']['title']}", "", "**CA claim:** " + c["draft"]["claim"], "",
                  "**Motivation:** " + c["draft"]["motivation"], "", "**Canonical statement:**", "", "```lean",
                  c.get("readback", "Invalid statement language"), "```", ""]
        screen = c.get("screen", {})
        if screen.get("witness") is not None:
            lines += [f"**Counterexample:** {cell(screen['witness'])}. All assumptions hold and a conclusion fails under exact rational arithmetic. This is a rational falsification witness, not a Lean-certified refutation.", ""]
        else:
            lines += [f"Screened {screen.get('samples', 0)} assignments; {screen.get('satisfying_samples', 0)} satisfied the hypotheses. Finding no counterexample does not establish a universal theorem or cover all field characteristics.", ""]
        review = c.get("statement_review", {})
        lines += [f"**Skeptic:** alignment `{review.get('alignment', 'not assessed')}`; worth pursuing `{review.get('worth_pursuing', 'not assessed')}`.", "",
                  review.get("explanation", c.get("validation_error", "No statement review.")), ""]
        if review.get("objection"):
            lines += ["**Objection:** " + review["objection"], ""]
        if c.get("operator_review"):
            lines += [f"**Freeze review ({c['operator_review']['kind']}):** {c['operator_review']['note']}", ""]
        if c.get("operator_feedback"):
            lines += [f"**Revision feedback ({c['operator_feedback']['kind']}):** {c['operator_feedback']['note']}", ""]
        if c.get("dependency_id"):
            lines += [f"**Intended dependency:** `{c['dependency_id']}`. Reuse succeeds only when a freshly checked final proof's printed term references the supplied lemma.", ""]
        if c.get("encoding_of"):
            lines += [f"**Statement formalization:** a new encoding of CA draft `{c['encoding_of']}`; its original prose was retained. {c['encoding']['explanation']}", ""]
    lines += ["## Iteration ledger", "", "| Loop | Candidate | Author check | Final check | Formalizer | Compiled reuse | Model calls in loop |",
              "| ---: | --- | --- | --- | --- | --- | ---: |"]
    by_iteration = {r['iteration']: r for r in records}
    for iteration in range(1, state['loops_started'] + 1):
        record = by_iteration.get(iteration)
        if record is None:
            lines.append(f"| {iteration} | — | No completed record | Interrupted or in progress; see event log | — | Not established | See event log |")
            continue
        lines.append(f"| {record['iteration']} | {record['candidate_id']} | {record['author_verification']['status']} | {record['verification']['status']} | {'yes' if record.get('formalization') else 'no'} | {record['reuse_confirmed']} | {len(record.get('agent_evaluations', []))} |")
    selected = set()
    for c in candidates:
        relevant = [r for r in records if r["candidate_id"] == c["id"]]
        if relevant:
            selected.add(relevant[0]["iteration"])
            selected.add(relevant[-1]["iteration"])
    first_failure = next((r for r in records if r["verification"]["status"] != "verified"), None)
    if first_failure:
        selected.add(first_failure["iteration"])
    first_structured = next((r for r in records if (r.get('formalization') or {}).get('applications')), None)
    if first_structured:
        selected.add(first_structured['iteration'])
    representatives = [r for r in records if r["iteration"] in selected][:8]
    lines += ["", "## Representative iterations", "",
              "Selected deterministically: the first and last attempt for each conjecture, the first failure, and the first formalizer attempt using structured lemma applications, with up to eight detailed examples. The complete ledger above and JSON records preserve every completed attempt; interrupted loops are marked separately."]
    for r in representatives:
        c = next(c for c in candidates if c["id"] == r["candidate_id"])
        lines += ["", f"### Loop {r['iteration']} {c['draft']['title']}", "",
                  f"1. **Claim and assumptions:** frozen `{r['frozen_packet']['fingerprint'][:16]}`; no statement revision during this attempt.",
                  f"2. **Earlier review:** {r['conjecture_review']['explanation']}",
                  "3. **CA proof attempt:**", "", r["author_proposal"]["proof"] or "No prose proof supplied.", "",
                  f"4. **Author certificate check:** `{r['author_verification']['status']}`. " + " ".join(r["author_verification"].get("gaps", [])), ""]
        formal = r.get("formalization")
        if r.get("repair_brief"):
            lines += ["**Repair decision:** " + r["repair_brief"]["route"], "",
                      "**CA's proposed correction (unverified):** " + str(r.get("author_output", {}).get("repair_intent", {})), "",
                      "**Observed repair assessment:** " + str(r.get("repair_assessment", {})), ""]
            for failure in r["repair_brief"].get("failures", []):
                for application in failure.get("application_obligations", []):
                    lines += ["**Previous application obligations:** " + str(application), ""]
        lines += ["5. **Formalizer:** " + (formal["explanation"] if formal else "Not called; the author attempt was retained."), "",
                  "6. **Final certificate:**", "", "```lean", (r["proposal"].get("certificate") or {}).get("proof", "No rendered certificate"), "```", "",
                  f"7. **Independent check:** `{r['verification']['status']}`; axiom audit {r['verification'].get('axioms', 'not passed')}; compiled lemma reference `{r['reuse_confirmed']}`.", "",
                  f"8. **Outcome:** {'Verified result retained.' if r['verification']['status'] == 'verified' else 'Unresolved; diagnostics retained for the next bounded repair.'}", ""]
        if r["checks"]:
            lines += ["Check trace: " + "; ".join(f"{check['kind']}: {check['status']}" for check in r["checks"]) + ".", ""]
            for check in r['checks']:
                if check['kind'] == 'incremental_obligations':
                    lines += ['**Incremental assembly (software assistance):**', '']
                    for obligation in check['evidence'].get('obligations', []):
                        lines += [f"- Hypothesis {obligation['index']}: `{obligation['expected_type']}` — {obligation['status']}."]
                    lines += ['', check['evidence'].get('next_action', 'The assembled certificate was checked against the original frozen target.'), '']
        if r['verification']['status'] != 'verified':
            diagnostic = (r['verification'].get('compiler') or {}).get('output') or '\n'.join(r['verification'].get('gaps', []))
            if diagnostic:
                lines += ['Checker diagnostic excerpt:', '', '```text', diagnostic[:1800], '```', '']
    if state.get("experiment_notes"):
        lines += ["## Run interventions and next steps", ""]
        lines.extend("- " + note for note in state["experiment_notes"])
        lines.append("")
    usage = state["usage"]
    lines += ["## Usage and interpretation", "",
              f"Recorded input tokens: {usage['input_tokens']:,}. Output tokens: {usage['output_tokens']:,}. Missing usage records: {usage['metadata_missing_calls']}.", "",
              "A verified result means Lean checked the frozen formal statement and allowed axioms. It does not certify novelty, usefulness, or all accompanying prose. A compiled lemma reference demonstrates formal reuse, not that the lemma was mathematically indispensable or caused better performance.", "",
              "The elementary topic and restricted statement language make this an initial workflow demonstration with live models. Open-ended theorem generation, arbitrary Lean declarations, mathematical-library retrieval, and hidden-q research remain outside this experiment.", "",
              "## Audit files", "", "- [Session state and candidate provenance](discovery-state.json)",
              "- [Run summary](summary.json)", "- [Original requests and responses](events.jsonl)"]
    if records:
        lines.append("- [All proof iterations](iterations.jsonl)")
    return "\n".join(lines) + "\n"
