"""lean-proof-swarm: research a topic, verify a study's queued results in Lean, or prove one theorem, with a swarm.

Modes: research (a topic: discovery runs that write the study ledger and queue results, no Lean by default),
verify (the Lean backend: works through the ledger's queue across jobs, lps/verify.py), theorem (one problem or
Lean statement, as before).

The parent is a model-free scheduler that runs Lean itself (Lean + Mathlib downloaded once per server into the
shared cache); subagents (role_call.py) make the model calls, routed per role through ordered fallback chains of
connections and models (lps/routing.py), and formalizers and provers repair their own Lean when the cache is
mounted. See README.md.
Exit codes: 0 finished (research done; theorem proved, disproved or honestly unproved), 1 failed run or a smoke preset that did not
reach its expected outcome, 2 invalid input.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True
for _stream in (sys.stdout, sys.stderr):          # Lean text (ℕ, ∀, ...) must never crash logging
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "shared"))
sys.path.insert(0, str(HERE))

import platform_swarm as swarm  # noqa: E402
import platform_usage  # noqa: E402
from lps import lean_env, report, routing  # noqa: E402
from lps.ledger import Ledger, LedgerError  # noqa: E402
from lps.lean_env import LeanUnavailable  # noqa: E402
from lps.pipeline import Pipeline  # noqa: E402
from lps.research import Research  # noqa: E402
from lps.verify import Verifier  # noqa: E402

SMOKE_PLAN = {
    "informal_proof": "Multiplication of natural numbers is monotone in both factors; apply it with c = a, d = b.",
    "lemmas": [{"name": "L_mul_mono", "binders": "(a b c d : ℕ) (h1 : a ≤ b) (h2 : c ≤ d)",
                "conclusion": "a * c ≤ b * d", "deps": [], "hint": "monotonicity of multiplication"}],
    "main_proof": "by\n  exact L_mul_mono a b a b h h",
}


def smoke_program(conclusion: str, control: str, certify: str) -> str:
    return f"""
def prime(n):
    return n > 1 and all(n % d for d in range(2, int(n ** 0.5) + 1))
def instances(rng):
    yield from range(2000)
def hypotheses(x):
    return True
def conclusion(x):
    return {conclusion}
def control(x):
    return {control}
def certify(x):
    return {certify}
"""


PRESETS = {
    "smoke_gate": {"llm": "none", "lean_statement": "theorem smoke_gate (a b : ℕ) (h : a ≤ b) : a + 1 ≤ b + 1",
                   "problem": "If a ≤ b are natural numbers then a + 1 ≤ b + 1.", "expect": "proved"},
    "smoke_swarm": {"llm": "mock", "automation": False, "max_concurrent": 2, "max_children": 8,
                    "lean_statement": "theorem smoke_swarm (a b : ℕ) (h : a ≤ b) : a * a ≤ b * b",
                    "problem": "If a ≤ b are natural numbers then a² ≤ b².",
                    "mock": {"plan": SMOKE_PLAN, "proofs": {"L_mul_mono": ["by omega", "by\n  exact Nat.mul_le_mul h1 h2"]}},
                    "expect": "proved"},
    "smoke_formalize": {"llm": "mock", "max_concurrent": 3, "max_children": 6, "formalizer_candidates": 2,
                        "problem": "Adding zero to a natural number does not change it.",
                        "mock": {"statements": [{"binders": "(n : ℕ)", "conclusion": "n + 0 = n"}],
                                 "plan": {"lemmas": [], "main_proof": None}},
                        "expect": "proved"},
    "smoke_platform": {"llm": "mock", "lean": "none", "max_concurrent": 3, "max_children": 6,
                       "lean_statement": "theorem smoke_swarm (a b : ℕ) (h : a ≤ b) : a * a ≤ b * b",
                       "problem": "If a ≤ b are natural numbers then a² ≤ b².",
                       "mock": {"plan": SMOKE_PLAN, "proofs": {"L_mul_mono": ["by\n  exact Nat.mul_le_mul h1 h2"]}},
                       "expect": "unchecked"},
    "smoke_research": {"llm": "mock", "lean": "none", "max_concurrent": 4, "max_children": 30, "explorers": 1,
                       "topic": "Values of simple quadratic polynomials at natural numbers.", "search_seconds": 10,
                       "research_targets": 1, "implementers": 0, "refuters": 1, "mock": {
                           "conjectures": [
                               [{"title": "euler", "statement": "n^2 + n + 41 is prime for every natural number n."},
                                {"title": "even", "statement": "n(n+1) is even for every natural number n."}],
                               [{"title": "divisor", "statement": "43 divides n^2 + n + 41 for some natural number n.",
                                 "kind": "existence"}]],
                           "programs": {"euler": smoke_program("prime(x*x + x + 41)", "x < 5", "not conclusion(x)"),
                                        "even": smoke_program("x*(x + 1) % 2 == 0", "x < 5", "not conclusion(x)"),
                                        "divisor": smoke_program("(x*x + x + 41) % 43 == 0", "x > 2", "conclusion(x)")},
                           "directions": [["exact formulas and parity of small values"], ["divisors of the values"]],
                           "refuter_programs": {"even": smoke_program("x*(x + 1) % 2 == 0", "x < 5", "not conclusion(x)")}},
                       "expect": "completed"},
    "smoke_verify": {"mode": "verify", "llm": "mock", "automation": False, "max_concurrent": 2, "max_children": 12,
                     "study": "smoke-verify", "verify_slice_seconds": 600,
                     "targets": [{"title": "squares are monotone",
                                  "statement": "If a ≤ b are natural numbers then a² ≤ b².",
                                  "lean_statement": "theorem smoke_verify (a b : ℕ) (h : a ≤ b) : a * a ≤ b * b"}],
                     "mock": {"plan": SMOKE_PLAN, "proofs": {"L_mul_mono": ["by omega", "by\n  exact Nat.mul_le_mul h1 h2"]}},
                     "expect": "completed"},
    "custom": {},
}
DEFAULTS = {"preset": "custom", "llm": "platform", "lead_tier": "astra", "astra_connection": "auto",
            "worker_connection": "auto", "lean": "auto", "lean_dataset": lean_env.DEFAULT_DATASET,
            "download_toolchain": True, "literature": True, "literature_hits": 5, "automation": True, "critic": True,
            "max_concurrent": 20, "max_children": 120, "max_attempts_per_node": 6, "parallel_per_node": 3,
            "max_replans": 2, "formalizer_candidates": 3, "time_budget_seconds": 10800, "call_timeout": 900,
            "lean_timeout": None, "max_heartbeats": 200000, "models": None, "lean_child_memory_mb": 16384,
            "lean_child_concurrency": 6, "child_lean_rounds": 4, "formalizer_repairs": 2, "batch_size": 40, "context_lean": "", "problem": "",
            "lean_statement": "", "prelude": None, "mock": None, "expect": None, "counterexample_search": True,
            "search_seconds": 300, "topic": "", "background": "", "research_rounds": 2, "explorers": 3,
            "conjectures_per_round": 6, "research_targets": 2, "proof_revisions": 3,
            # research-focused harness: ledger, discovery without Lean, verification backend
            "mode": "auto", "study": "", "ledger_dir": "", "ledger_seed": None, "verification": "queue", "targets": None,
            "director": True, "librarian": True, "analyst": True, "refuters": 2, "implementers": 1,
            "implement_seconds": None, "promote_min_relevance": 3, "approve": None, "confirm": None, "reopen": None,
            "auto_freeze": False, "split_after": 3, "max_decompose_depth": 2, "audit_formalizers": 2,
            "audit_equiv_provers": 2, "verify_slice_seconds": 3600, "mathlib_search": True, "diverse": False,
            "lean_repl": "auto", "run_label": ""}
MODULE = re.compile(r"^[A-Z][A-Za-z0-9_']*(\.[A-Za-z0-9_']+)*$")


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def progress(x: float) -> None:
    print(json.dumps({"progress": round(max(0.0, min(1.0, x)), 3)}), flush=True)


def config(inputs: dict) -> dict:
    preset = inputs.get("preset") or "custom"
    if preset not in PRESETS:
        raise ValueError(f"unknown preset {preset!r}")
    cfg = {**DEFAULTS, **PRESETS[preset], **{k: v for k, v in inputs.items() if v is not None}}
    cfg["preset"] = preset
    if preset.startswith("smoke_"):
        cfg["counterexample_search"] = False        # smoke_research tests the search itself
    cfg["topic"], cfg["background"] = str(cfg["topic"]).strip(), str(cfg["background"])
    if cfg["llm"] not in ("platform", "mock", "none"):
        raise ValueError("llm must be platform, mock or none")
    if cfg["lead_tier"] not in ("astra", "sol"):
        raise ValueError("lead_tier must be astra or sol")
    if cfg["lean"] not in ("auto", "download", "dataset", "system", "none"):
        raise ValueError("lean must be auto, download, dataset, system or none")
    routing.parse_models(cfg["models"])          # raises ValueError with a readable message
    cfg["lean_child_memory_mb"] = max(1024, min(65536, int(cfg["lean_child_memory_mb"])))
    cfg["lean_child_concurrency"] = max(1, min(20, int(cfg["lean_child_concurrency"])))
    cfg["child_lean_rounds"] = max(0, min(10, int(cfg["child_lean_rounds"])))
    cfg["formalizer_repairs"] = max(0, min(5, int(cfg["formalizer_repairs"])))
    if cfg["prelude"] is not None:
        if not isinstance(cfg["prelude"], list) or not all(isinstance(m, str) and MODULE.match(m) for m in cfg["prelude"]):
            raise ValueError("prelude must be a list of module names such as Mathlib.Tactic.Ring")
    if cfg["mode"] not in ("auto", "research", "verify", "theorem"):
        raise ValueError("mode must be auto, research, verify or theorem")
    if cfg["verification"] not in ("queue", "inline", "off"):
        raise ValueError("verification must be queue, inline or off")
    one = (cfg.get("lean_statement") or "").strip() or (cfg.get("problem") or "").strip()
    if cfg["mode"] == "auto":
        cfg["mode"] = "research" if cfg["topic"] else "theorem" if one else "verify" if cfg["study"] else "theorem"
    targets = cfg.get("targets") or []
    if not isinstance(targets, list) or not all(isinstance(t, (str, dict)) for t in targets):
        raise ValueError("targets must be a list of statements or {title, statement, lean_statement} objects")
    if cfg["mode"] == "research":
        if not cfg["topic"]:
            raise ValueError("research mode needs a topic")
        if one:
            raise ValueError("give a topic (research mode) or one theorem (problem, lean_statement), not both")
        if cfg["llm"] == "none":
            raise ValueError("research on a topic needs subagents: llm must be platform or mock")
        if not cfg["study"] and cfg["verification"] == "queue":
            cfg["study"] = study_name(cfg["topic"])
    elif cfg["mode"] == "verify":
        if not cfg["study"]:
            raise ValueError("verify mode needs a study (the ledger to work on)")
        if one or cfg["topic"]:
            raise ValueError("verify mode takes its work from the ledger: put theorems in targets, not problem or topic")
        if cfg["llm"] == "none":
            raise ValueError("verify mode needs subagents: llm must be platform or mock")
    else:
        if not one:
            raise ValueError("give a topic, a problem or a lean_statement")
        if not (cfg.get("lean_statement") or "").strip() and cfg["llm"] == "none":
            raise ValueError("llm none needs a lean_statement")
    for key in ("approve", "confirm", "reopen"):
        if cfg.get(key) is not None and not isinstance(cfg[key], list):
            raise ValueError(f"{key} must be a list")
    cfg["max_concurrent"] = max(1, min(20, int(cfg["max_concurrent"])))
    cfg["max_children"] = max(1, min(500, int(cfg["max_children"])))
    return cfg


def study_name(topic: str) -> str:
    """A ledger name derived from the topic, for research runs that do not name their study."""
    slug = re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")[:40].strip("-") or "study"
    return f"{slug}-{hashlib.sha1(topic.strip().encode('utf-8')).hexdigest()[:6]}"


def open_ledger(cfg: dict, out: Path, scratch: Path):
    if not cfg.get("study") or cfg["mode"] == "theorem":
        return None
    throwaway = cfg["preset"].startswith("smoke_") and not cfg.get("ledger_dir")
    root = cfg.get("ledger_dir") or (str(scratch / "ledger") if throwaway else None)
    led = Ledger.open(cfg["study"], root, out=out, seed=cfg.get("ledger_seed"), log=log, durable=not throwaway)
    log(f"ledger: study {led.study}, {len(led.results())} results, {len(led.library())} library lemmas "
        f"({led.path}{'' if led.durable else '; NOT durable: it ends with this run, export is in output/ledger'})")
    if cfg["mode"] == "verify":
        for i, t in enumerate(cfg.get("targets") or []):
            t = {"statement": t} if isinstance(t, str) else t
            if str(t.get("statement") or t.get("lean_statement") or "").strip():
                rid, new = led.add(str(t.get("statement") or t.get("lean_statement")), title=str(t.get("title") or ""),
                                   fixed=True, source="verify input targets",
                                   lean_statement=str(t.get("lean_statement") or ""))
                log(f"  target {i + 1}: {rid}" + ("" if new else " (already in the ledger)"))
    return led


def scratch_dir() -> Path:
    for cand in (os.environ.get("LPS_SCRATCH"), "/work"):
        if cand and os.path.isdir(cand) and os.access(cand, os.W_OK):
            return Path(cand)
    return Path(tempfile.mkdtemp(prefix="lps_"))


def main() -> int:
    out = Path(os.environ.get("AGENT_OUTPUT_DIR") or "output")
    out.mkdir(parents=True, exist_ok=True)
    try:
        inputs = json.loads(Path(os.environ.get("AGENT_INPUT_PATH") or "/run/inputs.json").read_text(encoding="utf-8"))
        cfg = config(inputs if isinstance(inputs, dict) else {})
    except (OSError, ValueError, TypeError) as exc:
        log(f"invalid input: {exc}")
        (out / "result.json").write_text(json.dumps({"status": "invalid_input", "error": str(exc)}), encoding="utf-8")
        return 2
    log(f"lean-proof-swarm | preset {cfg['preset']} | llm {cfg['llm']} | lead tier {cfg['lead_tier']}"
        + (f" | model chains for {', '.join(sorted(cfg['models']))}" if cfg.get("models") else ""))
    progress(0.01)
    scratch = scratch_dir()

    try:
        ledger = open_ledger(cfg, out, scratch)
    except (LedgerError, OSError) as exc:
        log(f"ledger unavailable: {exc}")
        (out / "result.json").write_text(json.dumps({"status": "error", "error": f"ledger: {exc}"}), encoding="utf-8")
        return 1

    lean = None
    if cfg["mode"] == "research" and cfg["verification"] != "inline":
        cfg["lean"] = "none"                     # discovery runs do not spend time on Lean: verify mode does
        log("discovery run: Lean is not used (verification: " + cfg["verification"] + ")")
    try:
        lean = lean_env.provision(cfg["lean"], dataset=cfg["lean_dataset"], prelude=cfg["prelude"],
                                  workdir=scratch / "lean-work", scratch=scratch,
                                  allow_download=bool(cfg["download_toolchain"]), log=log)
    except (LeanUnavailable, OSError) as exc:
        log(f"Lean unavailable: {exc}")
        if cfg["lean"] != "auto":
            (out / "result.json").write_text(json.dumps({"status": "error", "error": f"Lean unavailable: {exc}"}),
                                             encoding="utf-8")
            return 1
    log("Lean: " + (f"{lean.version} ({lean.mode}), imports {', '.join(lean.prelude[:3])}"
                    + (f" and {len(lean.prelude) - 3} more" if len(lean.prelude) > 3 else "") if lean else
                    "none (nothing can be verified in this run)"))
    for note in (lean.notes if lean else []):
        log(f"  {note}")
    if lean is not None and cfg.get("lean_repl") != "off":
        note = lean.start_repl(required=cfg.get("lean_repl") == "on", context=cfg.get("context_lean") or "")
        if note:
            log(f"  {note}")
    if lean is None:
        cfg["max_attempts_per_node"], cfg["max_replans"] = 1, 0
    if cfg["lean_timeout"] is None:              # loading all of Mathlib makes every batch slower
        cfg["lean_timeout"] = 1800 if lean is not None and lean.using_full_mathlib() else 900
    child_lean = bool(lean is not None and lean.child_spec() and cfg["child_lean_rounds"] > 0)
    compile_timeout = min(int(cfg["lean_timeout"]), 900)
    cfg["lean_child_timeout"] = min(86400, cfg["child_lean_rounds"] * (int(cfg["call_timeout"]) + compile_timeout) + 900)
    if lean is not None:
        log("subagent Lean: " + (f"formalizers and provers compile and repair (up to {cfg['child_lean_rounds']} rounds, "
                                 f"{cfg['lean_child_memory_mb']} MB, at most {cfg['lean_child_concurrency']} at once)"
                                 if child_lean else "off (the install is not in the shared cache, or child_lean_rounds is 0)"))

    dispatcher = None
    if cfg["llm"] in ("platform", "mock"):
        from lps.swarm import Dispatcher
        try:
            dispatcher = Dispatcher(scratch / "stage", llm_mode=cfg["llm"], lead_tier=cfg["lead_tier"],
                                    astra_connection=cfg["astra_connection"], worker_connection=cfg["worker_connection"],
                                    models=cfg["models"], max_concurrent=cfg["max_concurrent"],
                                    max_total=cfg["max_children"], child_timeout=int(cfg["call_timeout"]) + 600,
                                    lean_child_memory_mb=cfg["lean_child_memory_mb"] if child_lean else None,
                                    lean_child_concurrency=cfg["lean_child_concurrency"],
                                    lean_child_timeout=cfg["lean_child_timeout"] if child_lean else None,
                                    diverse=bool(cfg["diverse"]), log=log)
        except RuntimeError as exc:
            log(str(exc))
            (out / "result.json").write_text(json.dumps({"status": "error", "error": str(exc)}), encoding="utf-8")
            return 1

    if cfg["mode"] == "research":
        result = Research(cfg, out, lean, dispatcher, log=log, progress=progress,
                          handoff=platform_usage.handoff_requested, ledger=ledger).run()
    elif cfg["mode"] == "verify":
        result = Verifier(cfg, out, lean, dispatcher, ledger, log=log, progress=progress,
                          handoff=platform_usage.handoff_requested).run()
    else:
        result = Pipeline(cfg, out, lean, dispatcher, log=log, progress=progress,
                          handoff=platform_usage.handoff_requested).run()
    if lean is not None:
        lean.stop_repl()
    if ledger is not None:
        try:
            ledger.export(out / "ledger", lean.header(cfg.get("context_lean") or "") if lean else "")
        except OSError as exc:
            log(f"ledger export failed: {exc}")
    result["config"] = {k: v for k, v in cfg.items() if k not in ("mock",)}
    (out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    (out / "report.md").write_text(report.render(result, cfg), encoding="utf-8")
    if "handoff" in " ".join(result.get("notes") or []):
        platform_usage.write_handoff("Stopped at the plan usage threshold.", completed=[
            n["name"] for n in result.get("nodes") or [] if n["status"] == "proved"] + [
            f"{c['id']}: {c['outcome']}" for c in result.get("conjectures") or []],
            next_steps=["rerun verify mode with the same study: it resumes from the ledger" if cfg["mode"] == "verify" else
                        "rerun with the same topic and study: the ledger keeps what this run found"
                        if cfg["topic"] else "rerun with the same lean_statement"], state={"statement": result.get("statement")})
    progress(1.0)
    log(f"done: {result.get('status')} ({result.get('claim_type')})")
    if result.get("status") == "error":
        return 1
    if cfg.get("expect") and result.get("status") != cfg["expect"]:
        log(f"smoke preset expected {cfg['expect']!r} but got {result.get('status')!r}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
