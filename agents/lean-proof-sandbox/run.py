"""Run one model-written search program for lean-proof-swarm, in a container with no network or credential.

Parent files: job.json {"kind": "universal" | "existence" | "numerics", "seconds", "seed"} and program.py.
For kind "numerics" (implementers) it defines experiment(rng, seconds) -> JSON-ready dict, and optionally
checks(result) -> [{"claim", "holds"}] and observations(result) -> [str]. Otherwise it defines
    instances(rng)   generator of candidate objects, small and structured ones first
    hypotheses(x)    the claim's assumptions
    conclusion(x)    the claim itself
    control(x)       a different conclusion that this same search must be able to decide (see below)
    certify(x)       exact recheck (integers or Fractions) that x really is a hit
and optionally describe(x), and score(x) with mutate(x, rng) for a local search (lower score = closer to a hit).

A hit is a counterexample to a universal claim, or a witness for an existence claim. The control is a
deliberately false universal claim, or an existence claim with easy witnesses. A search that finds nothing
for the real claim only counts as evidence if it did find the control's hit.

Writes /output/response.json. The program runs in a child process, which is killed if it hangs.
"""
from __future__ import annotations

import json
import os
import random
import runpy
import subprocess
import sys
import time
import traceback
from pathlib import Path

sys.dont_write_bytecode = True
REQUIRED = ("instances", "hypotheses", "conclusion", "control", "certify")
MIN_CASES = 10
MAX_TEXT = 4000


def write(path: Path, data: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    for _ in range(20):                 # Windows refuses to replace a file that is being read (local tests only)
        try:
            return os.replace(tmp, path)
        except PermissionError:
            time.sleep(0.05)


def has_float(v) -> bool:
    if hasattr(v, "tolist"):            # NumPy arrays and scalars
        v = v.tolist()
    if isinstance(v, dict):
        return any(has_float(i) for i in v.values())
    if isinstance(v, (list, tuple, set)):
        return any(has_float(i) for i in v)
    return type(v).__name__.startswith(("float", "complex"))


class Search:
    def __init__(self, program: dict, job: dict, save):
        missing = [f for f in REQUIRED if not callable(program.get(f))]
        if missing:
            raise ValueError("program.py does not define: " + ", ".join(missing))
        self.p, self.save = program, save
        self.want = job.get("kind") == "existence"      # the truth value of the conclusion that makes x a hit
        self.rng = random.Random(int(job.get("seed", 0)))
        self.t0, self.seconds = time.time(), float(job.get("seconds", 300))
        self.seen = self.tested = 0
        self.control = self.hit = None
        self.suspects: list[dict] = []
        self.best: list[tuple] = []                      # (score, x), lowest first
        self.last_save = 0.0

    def left(self, share: float = 1.0) -> bool:
        return self.hit is None and time.time() - self.t0 < self.seconds * share

    def show(self, x) -> dict:
        v = self.p["describe"](x) if callable(self.p.get("describe")) else x
        return {"text": json.dumps(v, default=str, ensure_ascii=False)[:MAX_TEXT], "exact": not has_float(v)}

    def visit(self, x) -> float | None:
        self.seen += 1
        if time.time() - self.last_save > 2:
            self.last_save = time.time()
            self.save(self.summary())
        if not self.p["hypotheses"](x):
            return None
        self.tested += 1
        if self.control is None and bool(self.p["control"](x)) == self.want:
            self.control = self.show(x)["text"]
        if bool(self.p["conclusion"](x)) == self.want:
            shown = self.show(x)
            if shown["exact"] and self.p["certify"](x):
                self.hit = shown["text"]
            elif len(self.suspects) < 3:
                self.suspects.append(shown)
        if callable(self.p.get("score")):
            s = float(self.p["score"](x))
            if s == s and (len(self.best) < 8 or s < self.best[-1][0]):
                self.best = sorted(self.best + [(s, x)], key=lambda t: t[0])[:8]
            return s
        return None

    def run(self) -> dict:
        climb = callable(self.p.get("mutate")) and callable(self.p.get("score"))
        for x in self.p["instances"](self.rng):
            self.visit(x)
            if not self.left(0.5 if climb else 1.0):
                break
        while climb and self.best and self.left():
            self.visit(self.p["mutate"](self.rng.choice(self.best)[1], self.rng))
        return self.summary()

    def summary(self) -> dict:
        if self.hit:
            verdict = "hit"
        elif self.suspects:
            verdict = "suspect"
        elif self.tested < MIN_CASES:
            verdict = "no_cases"
        else:
            verdict = "none" if self.control else "no_power"
        return {"verdict": verdict, "hit": self.hit, "suspects": [s["text"] for s in self.suspects],
                "cases_seen": self.seen, "cases_tested": self.tested, "control_found": self.control,
                "closest": {"score": self.best[0][0], "instance": self.show(self.best[0][1])["text"]} if self.best else None,
                "seconds": round(time.time() - self.t0, 1)}


def numerics(program: dict, job: dict) -> dict:
    """kind "numerics" (implementers): run experiment(rng, seconds), then the program's own checks of what the claim
    predicts. Verdict: ok (every check holds, or none given), contradicts (a check failed), error."""
    if not callable(program.get("experiment")):
        raise ValueError("program.py does not define: experiment")
    t0 = time.time()
    seconds = float(job.get("seconds", 300))
    result = program["experiment"](random.Random(int(job.get("seed", 0))), seconds * 0.8)
    text = json.dumps(result, default=str, ensure_ascii=False)
    checks = program["checks"](result) if callable(program.get("checks")) else []
    checks = [{"claim": str(c.get("claim"))[:300], "holds": bool(c.get("holds"))} for c in checks or []
              if isinstance(c, dict)][:20]
    obs = program["observations"](result) if callable(program.get("observations")) else []
    return {"verdict": "contradicts" if any(not c["holds"] for c in checks) else "ok",
            "metrics": json.loads(text) if len(text) <= MAX_TEXT * 4 else text[:MAX_TEXT * 4],
            "checks": checks, "observations": [str(o)[:500] for o in (obs or [])][:5],
            "cases_tested": len(checks), "seconds": round(time.time() - t0, 1)}


def inner(files: Path, out: Path) -> int:
    try:
        job = json.loads((files / "job.json").read_text(encoding="utf-8"))
        program = runpy.run_path(str(files / "program.py"), run_name="program")
        if job.get("kind") == "numerics":
            write(out, numerics(program, job))
            return 0
        write(out, Search(program, job, lambda s: write(out, {**s, "partial": True})).run())
        return 0
    except BaseException:                                # noqa: BLE001  (model-written code can raise anything)
        write(out, {"verdict": "error", "error": traceback.format_exc()[-1500:]})
        return 1


def main() -> int:
    files = os.environ.get("AGENT_PARENT_FILES_DIR")
    if not files or not (Path(files) / "job.json").is_file():
        print("This agent is a subagent of lean-proof-swarm; launch that one instead.", flush=True)
        return 2
    out = Path(os.environ.get("AGENT_OUTPUT_DIR") or "/output")
    out.mkdir(parents=True, exist_ok=True)
    seconds = float(json.loads((Path(files) / "job.json").read_text(encoding="utf-8")).get("seconds", 300))
    inner_out = out / "search.json"
    env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "TEMP", "TMP", "HOME") if k in os.environ}
    note = None
    try:
        subprocess.run([sys.executable, "-I", "-B", __file__, "--inner", files, str(inner_out)], env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=seconds + float(os.environ.get("LPS_SANDBOX_GRACE") or 30))
    except subprocess.TimeoutExpired:
        note = "one case ran past the time limit; the search was stopped"
    try:
        result = json.loads(inner_out.read_text(encoding="utf-8"))
        inner_out.unlink()
    except (OSError, ValueError):
        result = {"verdict": "error", "error": note or "the program died without a result (out of memory?)"}
    if note:
        result["note"] = note
    write(out / "response.json", {"role": "sandbox", "text": result["verdict"], "result": result, "error": None})
    print(f"search finished: {result['verdict']}, {result.get('cases_tested', 0)} cases tested", flush=True)
    return 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--inner"]:
        sys.exit(inner(Path(sys.argv[2]), Path(sys.argv[3])))
    sys.exit(main())
