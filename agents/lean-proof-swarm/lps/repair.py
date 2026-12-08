"""Compile-and-repair inside a formalizer or prover subagent (run by role_call.py).

When the parent installed Lean + Mathlib in the server's shared cache, it puts a ``lean`` spec in the child's
request.json. The child then loops, for up to ``rounds`` model calls: model reply -> extract Lean -> compile with
the same Lean and imports -> feed Lean's errors back. It returns the best reply plus a compile status. This only
saves round trips: the parent compiles everything again and its gate stays the only authority for "proved".

Model text is scanned with the parent's own rules (lps/gate.py) before it is compiled here too, because this
child also holds a provider credential and ``#eval`` must never run. The loop is provider-agnostic: every round
is one stateless ``complete(system, prompt)`` call whose prompt carries the earlier attempts and errors.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from . import gate
from .lean_env import FULL_MATHLIB_MIN_MB, CompileResult, LeanEnv, memory_limit_mb
from .llm import LLMError, extract_json
from .statement import StatementError, from_parts

NS = "LPSRun"                 # the parent's namespace (pipeline.NS), so names resolve the same way


class ChildLean:
    """Compiles candidates the way the parent's Pipeline.check does, for one subagent."""

    def __init__(self, env: LeanEnv, context: str, heartbeats: int, timeout: float):
        self.env, self.context, self.heartbeats, self.timeout = env, context or "", heartbeats, timeout
        self.compiles, self.seconds, self.broken = 0, 0.0, ""

    @classmethod
    def from_request(cls, spec: dict | None, workdir: Path, context: str = "") -> tuple["ChildLean | None", str]:
        """(checker, reason it is unavailable)."""
        if not isinstance(spec, dict) or not spec.get("lean_bin"):
            return None, "no Lean spec in the request"
        lean_bin = Path(spec["lean_bin"])
        paths = [str(p) for p in spec.get("lean_path") or []]
        if not lean_bin.is_file():
            return None, "the Lean install is not mounted in this subagent"
        if not any(Path(p).is_dir() for p in paths):
            return None, "the Mathlib oleans are not mounted in this subagent"
        imports = [str(m) for m in spec.get("imports") or []]
        mem = memory_limit_mb()
        if "Mathlib" in imports and mem is not None and mem < FULL_MATHLIB_MIN_MB:
            return None, f"{mem} MB of memory is too little for import Mathlib"
        env = LeanEnv("child", lean_bin, paths, imports, str(spec.get("version") or ""), Path(workdir))
        return cls(env, context, int(spec.get("heartbeats") or 200000), float(spec.get("timeout") or 900)), ""

    # ---------------------------------------------------------------------------------------------
    def _batch(self, prefix: str, decls: list[str]) -> tuple[CompileResult, list[tuple[int, int]], int]:
        head = self.env.header(self.context) + f"namespace {NS}\n\n" + prefix
        lines, parts, ranges = head.count("\n"), [head], []
        for d in decls:
            block = f"set_option maxHeartbeats {self.heartbeats} in\n{d}\nexample : True := trivial\n\n"
            ranges.append((lines + 1, lines + block.count("\n")))
            lines += block.count("\n")
            parts.append(block)
        parts.append(f"end {NS}\n")
        res = self.env.compile("".join(parts), timeout=self.timeout)
        self.compiles += 1
        self.seconds += res.seconds
        return res, ranges, self.env.header(self.context).count("\n")

    def _verdicts(self, decls: list[str], prefix: str, allow_sorry: bool) -> list[str]:
        """'' for a declaration that compiled cleanly, else Lean's first errors."""
        if not decls:
            return []
        res, ranges, hdr = self._batch(prefix, decls)
        if res.crashed:
            self.broken = ("Lean timed out" if res.timed_out else f"Lean exited {res.returncode}") + \
                (f": {res.raw_tail[-300:]}" if res.raw_tail else "")
            return [self.broken] * len(decls)
        head_errors = [m for m in res.messages if m.severity == "error" and m.line <= hdr]
        if head_errors:
            self.broken = "the imports or context do not compile here: " + head_errors[0].short(300)
            return [self.broken] * len(decls)
        out = []
        for a, b in ranges:
            msgs = res.in_range(a, b)
            errors = [m for m in msgs if m.severity == "error"]
            if errors:
                out.append(" | ".join(m.short(500) for m in errors[:3]))
            elif not allow_sorry and any("declaration uses `sorry`" in m.text or "declaration uses 'sorry'" in m.text
                                         for m in msgs):
                out.append("uses sorry")
            else:
                out.append("")
        return out

    def check_proofs(self, target: dict, proofs: list[str], disproof: str | None) -> list[dict]:
        """target: {binders, conclusion, context_decls: [header, ...], allowed: [names], forbidden: [names]}."""
        binders = str(target.get("binders") or "").strip()
        b = (" " + binders) if binders else ""
        concl = str(target.get("conclusion") or "")
        prop = f"∀ {binders}, {concl}" if binders else concl
        prefix = "".join(f"{h} := by sorry\n" for h in target.get("context_decls") or [])
        items = [("prove", p) for p in proofs] + ([("disprove", disproof)] if disproof else [])
        results, decls, idx = [], [], []
        for kind, text in items:
            reasons = gate.scan(text)
            reasons += [f"uses {n}, which this node may not use" for n in target.get("forbidden") or []
                        if gate.mentions(text, n)]
            results.append({"kind": kind, "proof": text, "ok": False, "error": ("pre-scan: " + "; ".join(reasons))
                            if reasons else ""})
            if not reasons:
                proof = gate.normalize_proof(text)
                decls.append(f"example : ¬ ({prop}) := {proof}" if kind == "disprove" else
                             f"example{b} : {concl} := {proof}")
                idx.append(len(results) - 1)
        for i, err in zip(idx, self._verdicts(decls, prefix, allow_sorry=False)):
            results[i].update(ok=not err, error=err)
        return results

    def check_statements(self, name: str, cands: list) -> list[dict]:
        results, decls, idx = [], [], []
        for i, c in enumerate(cands):
            res = {"candidate": c, "ok": False, "error": ""}
            results.append(res)
            try:
                s = from_parts(name, (c or {}).get("binders"), str((c or {}).get("conclusion") or ""))
            except (StatementError, AttributeError) as exc:
                res["error"] = f"not a statement: {exc}"
                continue
            bad = gate.scan_statement(s.binders + "\n" + s.conclusion)
            if bad:
                res["error"] = "pre-scan: " + "; ".join(bad)
                continue
            b = (" " + s.binders) if s.binders.strip() else ""
            decls.append(f"theorem lps_stmt_{i}{b} : {s.conclusion} := by sorry")
            idx.append(i)
        for i, err in zip(idx, self._verdicts(decls, "", allow_sorry=True)):
            results[i].update(ok=not err, error=err)
        return results


# ------------------------------------------------------------------------------------------- loop
def _feedback(role: str, history: list[dict], rounds_left: int) -> str:
    if not history:
        return ""
    out = ["", "", "---", "Lean has checked your earlier replies in this conversation. Errors:"]
    for h in history[-3:]:
        out.append(f"\nRound {h['round']}:")
        if h.get("unparseable"):
            out.append("- the reply was not one JSON object in the required format")
        for r in h.get("results") or []:
            if role == "prover":
                out.append(f"- {r['kind']} attempt:\n```lean\n{str(r['proof'])[:1500]}\n```\n  Lean: {r['error'][:700]}")
            else:
                c = r.get("candidate") or {}
                out.append(f"- candidate binders `{str(c.get('binders') or '')[:600]}` conclusion "
                           f"`{str(c.get('conclusion') or '')[:900]}`\n  Lean: {r['error'][:700]}")
    out.append(f"\nFix these errors and reply again with one JSON object in the same format "
               f"({rounds_left} Lean check{'s' if rounds_left != 1 else ''} left). Do not repeat a failed attempt.")
    return "\n".join(out)


def repair_loop(llm, req: dict, checker: ChildLean, rounds: int, deadline: float | None = None, log=print) -> dict:
    """Runs up to ``rounds`` model calls with Lean feedback. Returns {"text", "response" (last LLMResponse),
    "usage": {...}, "lean": {...}}; raises LLMError only when the first call fails."""
    role, brief = req.get("role"), req.get("brief") or {}
    timeout = float(req.get("timeout") or 900)
    history: list[dict] = []
    usage = {"cost_usd": 0.0, "input_tokens": 0, "output_tokens": 0, "tokens": 0}
    last_resp, last_data, best = None, None, None
    accepted_proofs: list[str] = []
    accepted_disproof = None
    status, stop_reason, done_rounds = "not_accepted", "", 0
    t0 = time.time()
    for r in range(max(1, rounds)):
        if r and deadline is not None and time.time() + timeout * 0.5 > deadline:
            stop_reason = "out of time for another round"
            break
        try:
            resp = llm.complete(req["system"], req["prompt"] + _feedback(role, history, rounds - r), timeout)
        except LLMError as exc:
            if r == 0:
                raise
            stop_reason = f"round {r + 1} model call failed: {str(exc)[:200]}"
            break
        done_rounds = r + 1
        last_resp = resp
        usage["cost_usd"] += float(resp.cost_usd or 0)
        usage["input_tokens"] += int(resp.input_tokens or 0)
        usage["output_tokens"] += int(resp.output_tokens or 0)
        usage["tokens"] += resp.tokens()
        data = extract_json(resp.text)
        if not isinstance(data, dict):
            history.append({"round": r + 1, "unparseable": True})
            continue
        last_data = data
        if role == "prover":
            proofs = [p for p in (data.get("proofs") or []) if isinstance(p, str) and p.strip()][:4]
            dp = data.get("disproof") if isinstance(data.get("disproof"), str) and data.get("disproof").strip() else None
            results = checker.check_proofs(brief.get("target") or {}, proofs, dp)
            for x in results:
                if x["ok"] and x["kind"] == "prove" and x["proof"] not in accepted_proofs:
                    accepted_proofs.append(x["proof"])
                if x["ok"] and x["kind"] == "disprove":
                    accepted_disproof = accepted_disproof or x["proof"]
            if accepted_proofs or accepted_disproof:
                status = "accepted"
        else:
            cands = [c for c in (data.get("candidates") or []) if isinstance(c, dict)]
            results = checker.check_statements(str(brief.get("theorem_name") or "main_theorem"), cands)
            good = [x["candidate"] for x in results if x["ok"]]
            if good:
                best = {**data, "candidates": good}
                status = "elaborates"
            elif not cands:
                stop_reason = "the formalizer returned no candidates"
                break
        log(f"  Lean round {r + 1}: {status} ({sum(1 for x in results if x['ok'])} of {len(results)} compiled)")
        if status != "not_accepted":
            break
        if checker.broken:
            status, stop_reason = "lean_failed", checker.broken[:300]
            break
        history.append({"round": r + 1, "results": results})
    if role == "prover":
        out = dict(last_data or {})
        latest = [p for p in (out.get("proofs") or []) if isinstance(p, str)]
        out["proofs"] = accepted_proofs + [p for p in latest if p not in accepted_proofs]
        if accepted_disproof:
            out["disproof"] = accepted_disproof
        text = json.dumps(out, ensure_ascii=False) if (last_data or accepted_proofs) else (last_resp.text if last_resp else "")
    else:
        chosen = best or last_data
        text = json.dumps(chosen, ensure_ascii=False) if chosen else (last_resp.text if last_resp else "")
    return {"text": text, "response": last_resp, "usage": usage,
            "lean": {"used": True, "status": status, "rounds": done_rounds, "compiles": checker.compiles,
                     "compile_seconds": round(checker.seconds, 1), "seconds": round(time.time() - t0, 1),
                     "stopped": stop_reason or None}}
