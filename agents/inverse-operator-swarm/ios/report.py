"""result.json and report.md."""
from __future__ import annotations

import json


def summarise(pilot, finals) -> dict:
    ceiling = pilot.bench.ceiling()
    ledger = pilot.llm.ledger if pilot.llm else None
    champ = pilot.champion()
    return {"stopped_because": pilot.stop_reason, "hours": round(pilot.before + pilot.hours(), 2), "verdict": verdict(finals),
            "finalists_on_sealed_test": finals, "accuracy_ceiling": ceiling, "labs": pilot.lab_table(),
            "stress_tests_of_best": {k: {"gain": v["gain"], "holds": v["gain_high"] > 0} for k, v in champ["stress"].items()} if champ else {},
            "methods_tried": len(pilot.items), "jobs_used": pilot.jobs.count,
            "spend": {"usd": round(ledger.spent, 2), "cap_usd": ledger.max_usd, "calls": ledger.calls, "by_role": ledger.by_role} if ledger else {"usd": 0.0}}


def verdict(finals) -> str:
    """Only the finalist ranked first on validation data can win on accuracy: the others would be a second try."""
    ok = [f for f in finals if f.get("test")]
    if not ok:
        return "No method reached the sealed test."
    if finals[0].get("test") and finals[0]["test"]["gain_low"] > 0:
        return f"{finals[0]['id']} beat the exact-model baseline on the sealed test (gain {finals[0]['test']['gain']:+.3f})."
    fast = [f for f in ok if f["test"]["gain_low"] > -0.02 and 10 * f["ms"] < f["reference_ms"]]
    if fast:
        f = max(fast, key=lambda f: f["test"]["gain"])
        return f"No accuracy gain, but {f['id']} matched the baseline {f['reference_ms'] / max(f['ms'], 1e-3):.0f} times faster."
    return "No method beat the exact-model baseline on the sealed test, in accuracy or speed."


def markdown(r, critic=None) -> str:
    f3 = lambda x: "-" if x is None else f"{x:+.3f}"
    out = ["# Inverse Operator Swarm: pilot report", "", f"**{r['verdict']}**", "",
           f"Stopped because: {r['stopped_because']}. {r['hours']} hours, {r['methods_tried']} methods, {r['jobs_used']} jobs, ${r['spend']['usd']:.2f} in model calls (list price).", "",
           "Gain is the average score minus the exact-model baseline's score on the same cases. A gain counts only if its whole interval is above zero.", "",
           "## Finalists on the sealed test", "", "| Method | Lab | Error | Baseline error | Gain (95% interval) | ms per case | Baseline ms |", "|---|---|---|---|---|---|---|"]
    for x in r["finalists_on_sealed_test"]:
        t = x.get("test")
        out.append(f"| {x['id']} {x['title'][:60].replace('|', '/')} | {x['lab']} | " + (f"{t['error']:.4f} | {t['baseline_error']:.4f} | {t['gain']:+.3f} ({t['gain_low']:+.3f} to {t['gain_high']:+.3f}) | {x['ms']:.2f} | {x['reference_ms']:.2f} |"
                                                                    if t else f"failed: {str(x['error'])[:80]} | | | | |"))
    c = r["accuracy_ceiling"]
    if c:
        out += ["", f"**Accuracy ceiling.** On {c['cases']} of these cases, a near-exact Bayesian answer has error {c['ceiling_error']:.4f} against the baseline's {c['baseline_error']:.4f}. "
                    f"That leaves about {c['headroom_score']:+.3f} of score to gain from any method."]
    out += ["", "## Labs", "", "| Lab | Tried | Failed | Best screening gain | Best validated gain |", "|---|---|---|---|---|"]
    out += [f"| {k} | {v['tried']} | {v['failed']} | {f3(v['best_screening_gain'])} | {f3(v['best_validated_gain'])} |" for k, v in r["labs"].items()]
    if r["stress_tests_of_best"]:
        out += ["", "## Where the best method holds up", "", "| Change | Gain | |", "|---|---|---|"]
        out += [f"| {k.replace('_', ' ')} | {v['gain']:+.3f} | {'holds' if v['holds'] else 'breaks'} |" for k, v in r["stress_tests_of_best"].items()]
    if critic:
        out += ["", "## Independent critic", "", critic]
    return "\n".join(out + ["", "No literature check was made, so nothing here is a novelty claim.", ""])


def write(out, result, critic=None):
    (out / "result.json").write_text(json.dumps({**result, "critic": critic}, indent=2), encoding="utf-8")
    (out / "report.md").write_text(markdown(result, critic), encoding="utf-8")
