"""The pilot: labs propose methods, jobs test them, and effort moves to what works.

Every idea gets a short screening run. The best quarter earn a long run on fresh validation cases plus stress
tests. At the end the top few are retrained from scratch and scored once on the sealed test set.
"""
from __future__ import annotations

import ast
import json
import os
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

import numpy as np

from . import labs as L
from .bench import Benchmark, grade
from .llm import BudgetExceeded, LLMError, blocks, read_json
import gym  # noqa: E402


def check_code(code) -> str | None:
    """Why this file cannot be a method, or None."""
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return f"SyntaxError: {exc}"
    missing = {"fit", "predict"} - {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    return f"missing top-level function(s): {', '.join(sorted(missing))}" if missing else None


def win(c) -> str | None:
    """'accuracy' or 'speed' when a validated method beats the exact-model baseline, else None."""
    v = c.get("val")
    if not v:
        return None
    if v["gain_low"] > 0:
        return "accuracy"
    return "speed" if v["gain_low"] > -0.02 and 10 * c["val_ms"] < c["val_reference_ms"] else None


class Pilot:
    def __init__(self, cfg, llm, jobs, out, *, state=None, handoff=lambda: False, log=print):
        self.cfg, self.llm, self.jobs, self.out, self.handoff, self.log = cfg, llm, jobs, out, handoff, log
        s = state or {}
        self.seed = s.get("seed") or cfg["seed"] or int.from_bytes(os.urandom(6), "big")
        self.items, self.extra = s.get("candidates", []), s.get("extra_regimes", [])
        self.pi = s.get("orchestrator", {"weights": {}, "directives": {}, "reason": ""})
        self.before, self.t0 = s.get("hours", 0.0), time.time()
        self.rng, self.n = np.random.default_rng(self.seed + len(self.items)), len(self.items)
        self.stop_reason, self.paused_until, self.llm_errors, self.pi_at = None, 0.0, 0, len(self.items)
        self.bench = Benchmark(self.seed, cfg["sizes"], log)

    # ---------------------------------------------------------------- bookkeeping
    def hours(self) -> float:
        return (time.time() - self.t0) / 3600

    def save(self):
        data = {"seed": self.seed, "candidates": self.items, "extra_regimes": self.extra, "orchestrator": self.pi,
                "spent_usd": round(self.llm.ledger.spent, 4) if self.llm else 0.0, "hours": self.before + self.hours()}
        tmp = self.out / "state.json.tmp"
        tmp.write_text(json.dumps(data), encoding="utf-8")
        os.replace(tmp, self.out / "state.json")

    def ranked(self, key="screen") -> list:
        return sorted((c for c in self.items if c.get(key)), key=lambda c: -c[key]["gain"])

    def champion(self):
        return next(iter(self.ranked("val")), None)

    def leaderboard(self, top=10) -> str:
        rows = [f"{c['id']} lab {c['lab']} | {c['title'][:70]} | validated gain {c['val']['gain']:+.3f} [{c['val']['gain_low']:+.3f}, {c['val']['gain_high']:+.3f}], {c['val_ms']:.1f} ms"
                for c in self.ranked("val")[:top]]
        rows += [f"{c['id']} lab {c['lab']} | {c['title'][:70]} | screening gain {c['screen']['gain']:+.3f}, {c['screen_ms']:.1f} ms"
                 for c in self.ranked() if not c.get("val")][:top]
        return "\n".join(rows) or "nothing yet"

    def assumptions(self) -> str:
        c = self.champion()
        return "\n".join(f"{k}: {v['gain']:+.3f} ({'holds' if v['gain_high'] > 0 else 'BREAKS'})" for k, v in c["stress"].items()) if c else "not tested yet"

    # ---------------------------------------------------------------- running a candidate
    def regimes(self):
        r = gym.REGIMES + self.extra
        return {"regimes": r, "weights": [1.0] * len(r)}

    def job(self, code, sets, rung, seed, **kw):
        return self.jobs.run(code, sets, seconds=self.cfg["rungs"][rung], seed=seed, **self.regimes(), **kw)

    def screen(self, c):
        c["error"] = check_code(c["code"])
        if c["error"]:
            return
        r = self.job(c["code"], self.bench.questions("screen"), 0, c["n"])
        c["error"], c["infra"] = r["error"], r.get("infra", False)
        if r["ok"]:
            try:
                c["screen"] = self.bench.grade("screen", r["predictions"]["screen"])
                c["screen_ms"] = r["ms_per_instance"]
            except (KeyError, ValueError, TypeError) as exc:
                c["error"] = f"bad predictions: {exc}"

    def validate(self, c):
        """The long run: fresh validation cases, stress tests and the adversary's probe. Returns updates for c."""
        probe = self.bench.probe() if self.cfg["adversary"] else []
        names = self.bench.stress_names()
        sets = self.bench.questions("val", *names)
        sets.update({f"probe:{i}": [gym.unlabelled(x["inst"]) for x in cases] for i, (_, cases) in enumerate(probe)})
        r = self.job(c["code"], sets, 1, 10_000 + c["n"])
        if not r["ok"]:
            return {"val_error": r["error"]}
        p = r["predictions"]
        try:
            val, stress = self.bench.grade("val", p["val"]), {k[7:]: self.bench.grade(k, p[k]) for k in names}
            weak = [reg for i, (reg, cases) in enumerate(probe) if grade(cases, p[f"probe:{i}"])["gain"] < -0.1]
        except (KeyError, ValueError, TypeError) as exc:
            return {"val_error": f"bad predictions: {exc}"}
        best = self.champion()
        if weak and (best is None or val["gain"] >= best["val"]["gain"]):
            self.extra = (self.extra + weak)[-12:]    # train on what the champion gets wrong but exact physics recovers
            self.log(f"adversary: added {[w['name'] for w in weak]} to the training mix")
        return {"val": val, "stress": stress, "val_ms": r["ms_per_instance"], "val_reference_ms": r["reference_ms"]}

    def new(self, lab, title, code, **kw):
        self.n += 1
        return {"id": f"{lab}{self.n:03d}", "n": self.n, "lab": lab, "title": title, "code": code, **kw}

    def idea(self, lab, n):
        mine = [c for c in self.items if c["lab"] == lab]
        best = next((c for c in sorted(mine, key=lambda c: -(c.get("val") or c.get("screen") or {"gain": -9})["gain"]) if c.get("screen")), None)
        history = "\n".join(f"- {c['title'][:80]}: " + (f"gain {c['screen']['gain']:+.3f}" if c.get("screen") else f"FAILED ({str(c['error']).strip().splitlines()[-1][:160]})")
                            for c in mine[-8:] if c.get("screen") or c.get("error")) or "none yet"
        view = {"directive": self.pi["directives"].get(lab), "leaderboard": self.leaderboard(6), "history": history,
                "assumptions": self.assumptions(), "seconds": self.cfg["rungs"][0], "code": best["code"] if best else L.starter(lab)}
        text = self.llm.call("researcher", L.propose_prompt(lab, view))
        meta, code = read_json(text) or {}, (blocks(text, "python") or [""])[0]
        c = {"id": f"{lab}{n:03d}", "n": n, "lab": lab, "title": str(meta.get("title") or "untitled")[:120], "code": code,
             "hypothesis": str(meta.get("hypothesis") or "")[:600], "assumption": str(meta.get("assumption") or "")[:300]}
        self.screen(c)
        if c["error"] and not c.get("infra") and "timeout" not in str(c["error"]):
            fixed = blocks(self.llm.call("researcher", L.repair_prompt(code, c["error"])), "python")
            if fixed:
                c.update(code=fixed[0], repaired=True)
                self.screen(c)
        return c

    def steer(self):
        state = {"hours": round(self.hours(), 1), "of_hours": self.cfg["hours"], "spent_usd": round(self.llm.ledger.spent, 2),
                 "cap_usd": self.llm.ledger.max_usd, "jobs_left": self.jobs.left(), "labs": self.lab_table()}
        obj = read_json(self.llm.call("orchestrator", L.orchestrator_prompt(
            {"labs": self.cfg["labs"], "state": state, "leaderboard": self.leaderboard(), "assumptions": self.assumptions()}))) or {}
        w, d = obj.get("weights"), obj.get("directives")
        if isinstance(w, dict):
            self.pi["weights"] = {k: float(np.clip(v, 0, 5)) for k, v in w.items() if k in self.cfg["labs"] and isinstance(v, (int, float))}
        if isinstance(d, dict):
            self.pi["directives"] = {k: str(v)[:600] for k, v in d.items() if k in self.cfg["labs"]}
        self.pi["reason"] = str(obj.get("reason") or "")[:600]
        self.log(f"orchestrator: weights {self.pi['weights']} | {self.pi['reason'][:200]}")
        if obj.get("stop") is True and self.hours() >= self.cfg["gate_hours"]:
            self.stop_reason = f"the orchestrator judged the question settled: {self.pi['reason']}"

    def lab_table(self) -> dict:
        out = {}
        for lab in self.cfg["labs"]:
            mine = [c for c in self.items if c["lab"] == lab]
            done = [c["screen"]["gain"] for c in mine if c.get("screen")]
            val = [c["val"]["gain"] for c in mine if c.get("val")]
            out[lab] = {"tried": len(mine), "failed": sum(not c.get("screen") for c in mine),
                        "best_screening_gain": round(max(done), 4) if done else None, "best_validated_gain": round(max(val), 4) if val else None}
        return out

    # ---------------------------------------------------------------- scheduling
    def choose_lab(self):
        """Thompson sampling on how often a lab improves on itself, tilted by the orchestrator. No lab goes silent."""
        draw = {}
        for lab in self.cfg["labs"]:
            best, hits, misses = -9.0, 0, 0
            for c in (c for c in self.items if c["lab"] == lab):
                g = c["screen"]["gain"] if c.get("screen") else -9.0
                hits, misses, best = (hits + 1, misses, g) if g > best else (hits, misses + 1, best)
            draw[lab] = self.rng.beta(1 + hits, 1 + misses) * (0.2 + self.pi["weights"].get(lab, 1.0))
        return max(draw, key=draw.get)

    def to_validate(self, running):
        if any(t[0] == "screen" for t in running.values()):
            return None                               # compare all the starters before promoting one
        ranked = [c for c in self.ranked() if not c.get("long")]
        done = sum(1 for c in self.items if c.get("long"))
        screened = len(self.ranked())
        return ranked[0] if ranked and done < max(1, screened // 4) else None

    def check_stop(self):
        if self.stop_reason:
            return True
        c = self.cfg
        if self.handoff():
            self.stop_reason = "handoff"
        elif self.hours() >= c["hours"] - self.final_hours():
            self.stop_reason = "time budget used"
        elif self.jobs.left() <= c["finalists"] + self.jobs.parallel:
            self.stop_reason = "job limit reached"
        elif self.llm and self.llm_errors >= 12:
            self.stop_reason = "too many failed model calls in a row"
        elif c["gate"] and self.hours() >= c["gate_hours"] and not any(map(win, self.items)):
            self.stop_reason = f"gate: after {c['gate_hours']:g} h no method beat the exact-model baseline in accuracy or speed"
        return bool(self.stop_reason)

    def final_hours(self) -> float:
        r = self.cfg["rungs"]
        rounds = np.ceil(self.cfg["finalists"] / max(1, self.jobs.parallel - 3))
        return ((1.5 * r[1] + 600) + rounds * (1.5 * r[2] + 600)) / 3600       # jobs in flight, then the finals

    def run(self):
        have = {c["lab"] for c in self.items}
        start = [self.new(lab, "starter: " + L.starter(lab).split('"""')[1].split(":")[0].split(".")[0], L.starter(lab), starter=True)
                 for lab in self.cfg["labs"] if lab not in have]
        width, running = self.jobs.parallel + (2 if self.jobs.swarm and self.llm else 0), {}
        with ThreadPoolExecutor(width) as pool:
            while True:
                stop = self.check_stop()
                while not stop and len(running) < width:
                    task = self.next_task(start, running)
                    if not task:
                        break
                    running[pool.submit(*task[1:])] = task
                if not running:
                    if stop or not self.llm:
                        break
                    time.sleep(min(60, max(1, self.paused_until - time.time())))      # waiting for a usage limit to reset
                    continue
                for f in wait(running, timeout=60, return_when=FIRST_COMPLETED).done:
                    self.finish(running.pop(f), f)
        self.stop_reason = self.stop_reason or "all starter methods tested (no model calls were allowed)"
        self.log(f"exploration ended: {self.stop_reason}")

    def next_task(self, start, running):
        if start:
            c = start.pop(0)
            return ("screen", self.screen, c)
        c = self.to_validate(running)
        if c:
            c["long"] = True
            return ("validate", self.validate, c)
        if not self.llm or time.time() < self.paused_until:
            return None
        if len(self.items) - self.pi_at >= self.cfg["steer_every"] and not any(t[0] == "steer" for t in running.values()):
            self.pi_at = len(self.items)
            return ("steer", self.steer)
        self.n += 1
        return ("idea", self.idea, self.choose_lab(), self.n)

    def finish(self, task, future):
        kind = task[0]
        try:
            result = future.result()
        except BudgetExceeded as exc:
            self.stop_reason = f"spending cap: {exc}"
            return
        except LLMError as exc:
            limited = "usage limit" in str(exc)
            self.llm_errors += not limited            # a usage limit resets by itself, so it is waited out
            self.paused_until = time.time() + (900 if limited else 30 * self.llm_errors)
            self.log(f"model call failed ({exc}); retrying after a pause")
            return
        except Exception as exc:                      # one broken candidate must not end a 24-hour run
            self.log(f"{kind} crashed: {type(exc).__name__}: {str(exc)[:300]}")
            if kind in ("screen", "validate"):
                task[2]["error"] = f"{type(exc).__name__}: {exc}"[:500]
            result = None
        if kind in ("idea", "steer"):
            self.llm_errors = 0
        c = task[2] if kind in ("screen", "validate") else result
        if kind in ("screen", "idea") and c:
            self.items.append(c)
            s = c.get("screen")
            self.log(f"[{c['id']}] {c['title'][:70]}: " + (f"screening gain {s['gain']:+.3f}, error {s['error']:.3f} vs baseline {s['baseline_error']:.3f}"
                                                         if s else f"failed: {str(c['error']).strip().splitlines()[-1][:200]}"))
        elif kind == "validate" and c:
            c.update(result or {})
            v = c.get("val")
            self.log(f"[{c['id']}] validated: " + (f"gain {v['gain']:+.3f} [{v['gain_low']:+.3f}, {v['gain_high']:+.3f}], win: {win(c)}" if v else f"failed: {str(c.get('val_error'))[:200]}"))
        self.save()
        print(json.dumps({"progress": round(min(0.9, self.hours() / max(self.cfg["hours"], 1e-6)), 3)}), flush=True)

    # ---------------------------------------------------------------- the sealed test
    def finals(self) -> list:
        """Retrain the best validated methods from scratch and score them once on the sealed test set."""
        pool = self.ranked("val")
        fast = [c for c in pool if win(c) == "speed"][:1]
        chosen = (pool[:self.cfg["finalists"] - len(fast)] + fast) if fast and fast[0] not in pool[:self.cfg["finalists"]] else pool[:self.cfg["finalists"]]

        def final(c):
            r = self.job(c["code"], self.bench.questions("test"), 2, 20_000 + c["n"], save_model=True)
            row = {"id": c["id"], "lab": c["lab"], "title": c["title"], "validated_gain": c["val"]["gain"], "error": r["error"]}
            if r["ok"]:
                row.update(test=self.bench.grade("test", r["predictions"]["test"]), ms=r["ms_per_instance"], reference_ms=r["reference_ms"])
                if c is chosen[0] and r.get("model_bytes"):
                    (self.out / "best_model.pkl").write_bytes(r["model_bytes"])
            return row

        with ThreadPoolExecutor(max(1, min(len(chosen), self.jobs.parallel))) as ex:
            rows = list(ex.map(final, chosen))
        if chosen:
            (self.out / "best_method.py").write_text(chosen[0]["code"], encoding="utf-8")
        return rows
