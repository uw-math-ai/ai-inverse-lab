"""Send Lean written by this agent's models to the Lean verifier (agents/lean-verifier).

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "shared"))
    import lean_verify

    lean_verify.capture(reply, source="critic")     # after each model reply; keeps it only if it holds Lean
    result = lean_verify.verify_captured()          # once before the agent exits, or between rounds
    print(lean_verify.feedback(result))             # text for a log or for the model's next prompt

    result = lean_verify.verify_proof("∀ a b : Nat, a + b = b + a", "intro a b\nomega")   # you fix the statement
    result = lean_verify.verify_text(reply)         # check one reply now

Verification runs in its own subagent with no network and no credential, because compiling Lean runs
code. It needs a "swarm" section in this agent's agent.json. Without one, captured text still reaches
AGENT_OUTPUT_DIR/lean_proofs, and a Lean verifier run in scan mode can check it later. Nothing here
raises on failure: the verdict is then "unavailable", which proves nothing. Use `proved(result)`.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import uuid
from pathlib import Path

import platform_swarm as swarm

MAX_CAPTURE = 10 * 1024 * 1024      # /output holds 50 MiB in all
_LEAN = re.compile(r"```[ \t]*\{?\.?lean|~~~[ \t]*lean|\{minted\}.*lean|language=lean|"
                   r"^[ \t>]*(?:@\[[^\]\n]*\][ \t]*)?(?:(?:private|protected|noncomputable)[ \t]+)*(?:theorem|lemma|example)\b[\s\S]{0,4000}?:=",
                   re.I | re.M)


def _folder() -> Path:
    folder = Path(os.environ["AGENT_OUTPUT_DIR"]) / "lean_proofs"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def has_lean(text: str) -> bool:
    return bool(_LEAN.search(text or ""))


def capture(text: str, source: str = "model") -> bool:
    """Save `text` for verification if it seems to hold Lean. True if it was saved."""
    try:
        if not has_lean(text):
            return False
        path = _folder() / "captured.jsonl"
        line = (json.dumps({"source": source, "text": text}, ensure_ascii=False) + "\n").encode()
        if (path.stat().st_size if path.exists() else 0) + len(line) > MAX_CAPTURE:
            with (path.parent / "NOT_CAPTURED.txt").open("a", encoding="utf-8") as handle:
                handle.write(f"{source}: {len(line)} bytes of text with Lean exceeded the limit and were not saved\n")
            return False
        with path.open("ab") as handle:
            handle.write(line)
        return True
    except (OSError, KeyError, TypeError, ValueError) as exc:
        print(f"lean_verify: could not capture a reply: {exc}", flush=True)
        return False


def verify_captured(**options) -> dict:
    """Check everything captured so far."""
    try:
        path = _folder() / "captured.jsonl"
        if not path.exists():
            return _result("no_proofs_found", "No Lean was captured.")
        if (path.parent / "NOT_CAPTURED.txt").exists():
            print("lean_verify: some text was over the limit; see lean_proofs/NOT_CAPTURED.txt", flush=True)
        return _run({"mode": "scan"}, {"captured.jsonl": path.read_bytes()}, **options)
    except (OSError, KeyError) as exc:
        return _result("unavailable", f"{type(exc).__name__}: {exc}")


def verify_text(text: str, **options) -> dict:
    """Find and check the Lean in one text."""
    return _run({"mode": "scan"}, {"reply.md": text.encode()}, **options)


def verify_proof(statement: str, proof: str, preamble: str = "", lemmas: str = "", **options) -> dict:
    """Check a proof of a statement *you* fix. Prefer this: the model cannot change the claim.
    `statement` and `preamble` must come from your code or a person, not from the model."""
    return _run({"mode": "proof", "statement": statement, "proof": proof, "preamble": preamble, "lemmas": lemmas}, {}, **options)


def proved(result: dict) -> bool:
    """Every piece of Lean was accepted by the kernel. Warnings and statements may still need a person."""
    return result.get("verdict") in ("verified", "verified_needs_review")


def feedback(result: dict) -> str:
    """A short summary to log or to add to the model's next prompt."""
    lines = [f"Lean verifier: {result.get('verdict')}. {result.get('summary', '')}"]
    for p in result.get("pieces", []):
        if p.get("status") != "verified":
            lines.append(f"- {', '.join(p.get('names', [])) or p.get('where')}: {p.get('status')}. {p.get('detail', '')}"[:1500])
    for c in result.get("checks", []):
        if c.get("status") != "passed":
            lines.append(f"- {c.get('name')}: {c.get('status')}. {c.get('detail', '')}"[:1500])
    return "\n".join(lines + [f"- warning: {w}" for w in result.get("warnings", [])[:10]])[:12000]


def _result(verdict: str, summary: str) -> dict:
    return {"verdict": verdict, "summary": summary}


def _run(task: dict, files: dict, *, server: str | None = None, timeout_seconds: int = 7200,
         wait_timeout: float | None = None, datasets: list[str] | None = None) -> dict:
    """wait_timeout defaults to 2 hours past the subagent's limit, since it may queue first."""
    work = None
    try:
        if not swarm.available():
            return _result("unavailable", "This run cannot start subagents. Captured Lean is in its outputs, in lean_proofs; "
                                          "run the Lean verifier in scan mode on it.")
        work = Path(tempfile.mkdtemp(prefix="lean-verify-", dir="/work" if os.access("/work", os.W_OK) else None))
        (work / "task.json").write_text(json.dumps(task), encoding="utf-8")
        (work / "scan").mkdir()
        for name, data in files.items():
            (work / "scan" / name).write_bytes(data)
        child = f"lean-{uuid.uuid4().hex[:12]}"
        swarm.spawn(child, agent="lean-verifier", connection="none", files=work, server=server,
                    timeout_seconds=min(timeout_seconds, 7200), datasets=datasets)
        try:
            final = next(iter(swarm.wait([child], timeout=wait_timeout or timeout_seconds + 7200)), None) or {}
        except TimeoutError:
            swarm.cancel(child)
            return _result("unavailable", "The Lean verifier did not finish in time.")
        path = swarm.output_dir(child) / "result.json"
        if final.get("status") not in ("succeeded", "failed") or not path.is_file():
            return _result("unavailable", f"The Lean verifier gave no result ({final.get('status')}): {final.get('error')}")
        result = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(result, dict) or (final["status"] == "failed" and proved(result)):
            return _result("unavailable", "The Lean verifier failed, so its result is not used.")
        result["child_id"] = child
        try:                        # keep the full report with this run's outputs
            kept = _folder() / child
            kept.mkdir(exist_ok=True)
            for name in ("result.json", "report.md"):
                shutil.copyfile(swarm.output_dir(child) / name, kept / name)
        except (OSError, KeyError) as exc:
            print(f"lean_verify: could not keep the report: {exc}", flush=True)
        return result
    except (OSError, ValueError, RuntimeError, AttributeError) as exc:
        return _result("unavailable", f"{type(exc).__name__}: {exc}")
    finally:
        if work:
            shutil.rmtree(work, ignore_errors=True)
