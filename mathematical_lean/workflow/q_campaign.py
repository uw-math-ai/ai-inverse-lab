"""Durable, bounded scheduler for the existing CA / Lean / SA / VA workflow.

The adapter runs the original research engine. This module owns only scheduling,
reservation, restart accounting and reporting. Serialized verification flags are
never proof evidence: the state provider must return fresh in-process receipts.
"""

from __future__ import annotations

import argparse
from contextlib import ExitStack, contextmanager
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
from typing import Callable

from .verification import is_verified_receipt
from .auto_close import open_goals_only

MAX_ITERATIONS = 30
MAX_CALLS_PER_ATTEMPT = 3
DEFAULT_ADAPTER = "workflow.q_campaign_adapter:create_callbacks"


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def atomic_json(path: Path, value: dict | list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


@contextmanager
def campaign_lock(directory: Path):
    """An OS lock survives stale lock files and is released on process death."""
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / ".campaign.lock").open("a+b") as handle:
        if handle.tell() == 0:
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (OSError, BlockingIOError) as exc:
            raise RuntimeError("This campaign already has an active runner.") from None
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_UN)


def initialize_campaign(directory: Path, *, config: dict | None = None,
                        max_iterations: int = 30, seed_records: list[dict] | None = None,
                        adapter: str = DEFAULT_ADAPTER, max_hours: float = 5.0) -> dict:
    if type(max_iterations) is not int or not 1 <= max_iterations <= MAX_ITERATIONS:
        raise ValueError("max_iterations must be an integer from 1 through 30.")
    if type(max_hours) not in (int, float) or not 0 < max_hours <= 24:
        raise ValueError("max_hours must be positive and at most 24.")
    directory = Path(directory)
    with campaign_lock(directory):
        if (directory / "campaign.json").exists():
            raise ValueError("Campaign already exists. Resume it to preserve the iteration cap.")
        seeds = deepcopy(seed_records or [])
        state = {
            "schema_version": 1, "created_at": now(), "updated_at": now(),
            "deadline": (datetime.now(timezone.utc) + timedelta(hours=max_hours)).isoformat(),
            "status": "ready", "stop_reason": None, "max_iterations": max_iterations,
            "max_model_calls": max_iterations * MAX_CALLS_PER_ATTEMPT,
            "iterations_reserved": 0, "model_calls_reported": 0,
            "model_calls_charged": 0, "config": deepcopy(config or {}),
            "adapter": adapter, "attempts": [], "certificate_records": seeds,
            "imported_record_digests": [_record_digest(item) for item in seeds],
            "initial_verified_targets": None, "verified_targets": [], "targets": [],
            "verification_checked_at": None, "blocked_targets": {},
        }
        atomic_json(directory / "campaign.json", state)
        write_report(directory, state)
        return state


def _record_digest(record: dict) -> str:
    return hashlib.sha256(json.dumps(record, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _validate_graph(targets: list[dict]) -> None:
    ids = [target.get("id") for target in targets]
    if not targets or any(not isinstance(key, str) or not key for key in ids) or len(set(ids)) != len(ids):
        raise ValueError("The dependency graph must have distinct, nonempty target IDs.")
    if sum(bool(target.get("is_main")) for target in targets) != 1:
        raise ValueError("The dependency graph must have exactly one main target.")
    graph = {}
    for target in targets:
        deps = target.get("dependencies", [])
        if not isinstance(deps, list) or any(dep not in ids for dep in deps):
            raise ValueError("Every dependency must name a registered target.")
        graph[target["id"]] = deps
    visited, visiting = set(), set()

    def visit(key):
        if key in visiting:
            raise ValueError("The target dependency graph contains a cycle.")
        if key in visited:
            return
        visiting.add(key)
        for dependency in graph[key]:
            visit(dependency)
        visiting.remove(key)
        visited.add(key)

    for key in ids:
        visit(key)


def _refresh(state: dict, state_provider: Callable[[list[dict]], dict]) -> None:
    supplied = state_provider(deepcopy(state["certificate_records"]))
    targets = supplied["targets"]
    _validate_graph(targets)
    checks = supplied.get("checks", {})
    verified = []
    receipts = {}
    proposal_digests = {}
    for target in targets:
        key = target["id"]
        check = checks.get(key, {})
        proposal, receipt = check.get("proposal", {}), check.get("receipt", {})
        certificate = proposal.get("certificate") or {}
        if certificate.get("target_id") == key and is_verified_receipt(proposal, receipt):
            verified.append(key)
            receipts[key] = deepcopy(dict(receipt))
            proposal_digests[key] = _record_digest(proposal)
    # The adapter is also required to recheck dependencies. Keep scheduling
    # conservative if it accidentally returns a child receipt without them.
    changed = True
    while changed:
        changed = False
        for target in targets:
            key = target["id"]
            if key in verified and any(dep not in verified for dep in target.get("dependencies", [])):
                verified.remove(key)
                receipts.pop(key, None)
                proposal_digests.pop(key, None)
                changed = True
    if state["initial_verified_targets"] is None:
        state["initial_verified_targets"] = list(verified)
    state["verified_targets"] = verified
    state["verification_receipts"] = receipts
    state["verified_proposal_digests"] = proposal_digests
    state["verification_checked_at"] = now()
    state["targets"] = [
        {"id": item["id"], "title": item.get("title", item["id"]),
         "dependencies": list(item.get("dependencies", [])), "is_main": bool(item.get("is_main")),
         "status": "verified" if item["id"] in verified else
                   "blocked" if item["id"] in state["blocked_targets"] else
                   "ready" if all(dep in verified for dep in item.get("dependencies", [])) else "waiting"}
        for item in targets
    ]


def _apply_result(state: dict, attempt: dict, result: dict) -> None:
    calls = result.get("model_calls")
    # Missing/uncertain call counts are charged at the full reservation. An
    # adapter exceeding its three-call allowance stops the campaign immediately.
    valid_calls = type(calls) is int and 0 <= calls <= MAX_CALLS_PER_ATTEMPT
    attempt.update({
        "status": result.get("status", "completed"), "finished_at": now(),
        "model_calls": calls if valid_calls else None,
        "model_calls_charged": calls if valid_calls else MAX_CALLS_PER_ATTEMPT,
        "run_dir": result.get("run_dir"), "roles": result.get("roles", []),
        "summary": str(result.get("summary", "No summary supplied.")),
        "verification_status": (result.get("verification") or {}).get("status"),
        "lean_open_goals_only": open_goals_only(result.get("verification") or {}),
    })
    if type(calls) is int and calls > MAX_CALLS_PER_ATTEMPT:
        attempt["status"] = "adapter_budget_violation"
        attempt["model_calls_charged"] = calls
    records = result.get("certificates", [])
    if result.get("certificate"):
        records = [*records, result["certificate"]]
    present = {_record_digest(record) for record in state["certificate_records"]}
    for record in records:
        key = _record_digest(record)
        if key not in present:
            state["certificate_records"].append(deepcopy(record))
            present.add(key)


def _account(state: dict) -> None:
    state["model_calls_reported"] = sum(item.get("model_calls") or 0 for item in state["attempts"])
    state["model_calls_charged"] = sum(item.get("model_calls_charged", MAX_CALLS_PER_ATTEMPT)
                                       for item in state["attempts"])
    state["updated_at"] = now()


def _save(directory: Path, state: dict) -> None:
    _account(state)
    atomic_json(directory / "campaign.json", state)
    atomic_json(directory / "campaign-ledger.json", {
        "schema_version": 1, "checked_at": state.get("verification_checked_at"),
        "targets": state["targets"], "verified_targets": state["verified_targets"],
        "initial_verified_targets": state["initial_verified_targets"],
        "blocked_targets": state["blocked_targets"],
        "receipts": state.get("verification_receipts", {}),
        "note": "Saved evidence from the campaign's most recent Lean recheck; JSON cannot authenticate a proof on resume.",
    })
    write_report(directory, state)


def _remaining_seconds(state: dict) -> float:
    return max(0.0, (datetime.fromisoformat(state["deadline"]) - datetime.now(timezone.utc)).total_seconds())


@contextmanager
def _system_awake_during_run(enabled: bool):
    """Optional Windows thread request; never changes display or power settings."""
    metadata = {"requested": enabled, "request_succeeded": False,
                "scope": "runner thread only; released when runner exits", "display_required": False}
    restore = None
    if enabled and os.name == "nt":
        try:
            import ctypes
            execution_state = ctypes.windll.kernel32.SetThreadExecutionState
            execution_state.argtypes = [ctypes.c_uint]
            execution_state.restype = ctypes.c_uint
            if execution_state(0x80000000 | 0x00000001):  # CONTINUOUS | SYSTEM_REQUIRED
                metadata["request_succeeded"] = True
                restore = execution_state
            else:
                metadata["reason"] = "Windows declined the temporary system-awake request."
        except Exception as exc:
            metadata["reason"] = f"Temporary system-awake request unavailable ({type(exc).__name__})."
    elif enabled:
        metadata["reason"] = "Temporary system-awake requests are supported only on Windows."
    try:
        yield metadata
    finally:
        if restore is not None:
            try:
                restore(0x80000000)  # CONTINUOUS: release this thread's requirement.
            except Exception:
                pass  # Windows also releases this request when the thread exits.


def run_campaign(directory: Path, attempt_callback: Callable[[dict], dict],
                 state_provider: Callable[[list[dict]], dict]) -> dict:
    """Run/resume under the immutable cap. All network calls occur in callback.

    state_provider(records) returns targets and checks keyed by target ID, each
    check containing a proposal and fresh verification._LeanReceipt. Callback
    results contain untrusted candidate records; they cannot certify anything.
    """
    directory = Path(directory).resolve()
    with campaign_lock(directory), ExitStack() as cleanup:
        state = json.loads((directory / "campaign.json").read_text(encoding="utf-8"))
        state["power_request"] = cleanup.enter_context(
            _system_awake_during_run(state.get("config", {}).get("keep_awake") is True))
        if not 1 <= state["max_iterations"] <= MAX_ITERATIONS:
            raise ValueError("Invalid persisted iteration limit.")
        state["iterations_reserved"] = max(state["iterations_reserved"],
                                           max((item["iteration"] for item in state["attempts"]), default=0))
        # Recover completed result journals, or conservatively consume an
        # interrupted reservation. Never silently repeat the reserved slot.
        for attempt in state["attempts"]:
            if attempt["status"] != "running":
                continue
            result_path = directory / "attempts" / f"{attempt['iteration']:03d}.result.json"
            if result_path.exists():
                _apply_result(state, attempt, json.loads(result_path.read_text(encoding="utf-8")))
            else:
                attempt.update(status="interrupted", finished_at=now(),
                               summary="Process ended after reservation; calls may have occurred.",
                               model_calls=None, model_calls_charged=MAX_CALLS_PER_ATTEMPT)
        state.update(status="running", stop_reason=None)
        _save(directory, state)
        try:
            while True:
                _refresh(state, state_provider)
                verified = set(state["verified_targets"])
                for target in state["targets"]:
                    key = target["id"]
                    floor = state['config'].get('repair_windows', {}).get(key, 0)
                    attempts = [item for item in state["attempts"] if item["target_id"] == key and item['iteration'] > floor]
                    limit = 5
                    if (state['config'].get('progress_aware_reset') and attempts
                            and attempts[-1].get('lean_open_goals_only')):
                        limit = 7  # Opt-in: a structurally sound proof with only open goals gets two more tries.
                    if key not in verified and len(attempts) >= limit:
                        state["blocked_targets"][key] = "No checked proof after three attempts and two attempts with a reset strategy."
                        target["status"] = "blocked"
                    elif floor and key not in verified:
                        state['blocked_targets'].pop(key, None)
                        target['status'] = 'ready' if all(dep in verified for dep in target['dependencies']) else 'waiting'
                main = next(item for item in state["targets"] if item["is_main"])
                if main["id"] in verified:
                    state.update(status="succeeded", stop_reason="main_theorem_lean_verified")
                    break
                if _remaining_seconds(state) <= 0:
                    state.update(status="stopped", stop_reason="campaign_deadline_reached")
                    break
                if state["iterations_reserved"] >= state["max_iterations"]:
                    state.update(status="stopped", stop_reason="iteration_cap_reached")
                    break
                if state["model_calls_charged"] >= state["max_model_calls"]:
                    state.update(status="stopped", stop_reason="model_call_cap_reached")
                    break
                recent = state["attempts"][-2:]
                if len(recent) == 2 and all(item["status"] == "provider_error" and not item.get("newly_verified_targets") for item in recent):
                    state.update(status="failed", stop_reason="repeated_provider_failure")
                    break
                if any(item["status"] == "adapter_budget_violation" for item in state["attempts"]):
                    state.update(status="failed", stop_reason="adapter_budget_violation")
                    break
                ready = [item for item in state["targets"] if item["status"] == "ready"]
                if not ready:
                    state.update(status="stopped", stop_reason="no_unblocked_dependency_ready_target")
                    break
                target = ready[0]
                history = [item for item in state["attempts"] if item["target_id"] == target["id"]]
                floor = state['config'].get('repair_windows', {}).get(target['id'], 0)
                recent_target = [item for item in history if item['iteration'] > floor]
                strategy = "initial" if not history else "reset" if len(recent_target) == 3 or (floor and not recent_target) else "repair"
                if state['config'].get('progress_aware_reset') and history:
                    # Opt-in: reset once, and only when the latest proof is not structurally sound.
                    # A proof whose only Lean errors are open goals keeps being repaired instead.
                    reset_done = any(item.get('strategy') == 'reset' for item in recent_target)
                    strategy = ('reset' if len(recent_target) >= 3 and not reset_done
                                and not history[-1].get('lean_open_goals_only') else 'repair')
                iteration = state["iterations_reserved"] + 1
                request = {"iteration": iteration, "target_id": target["id"], "strategy": strategy,
                           "previous_attempts": deepcopy(history),
                           "verified_certificates": [deepcopy(record) for record in state["certificate_records"]
                                                     if record.get("target_id") in verified and
                                                     _record_digest(record.get("proposal", {})) ==
                                                     state["verified_proposal_digests"].get(record.get("target_id"))],
                           "campaign_dir": str(directory), "max_model_calls": MAX_CALLS_PER_ATTEMPT,
                           "deadline": state["deadline"], "remaining_seconds": _remaining_seconds(state),
                           "remaining_model_calls": state["max_model_calls"] - state["model_calls_charged"]}
                attempt = {"iteration": iteration, "target_id": target["id"], "strategy": strategy,
                           "status": "running", "started_at": now(), "model_calls": None,
                           "model_calls_charged": MAX_CALLS_PER_ATTEMPT, "newly_verified_targets": []}
                state["iterations_reserved"] = iteration
                state["attempts"].append(attempt)
                atomic_json(directory / "attempts" / f"{iteration:03d}.request.json", request)
                _save(directory, state)  # Mandatory reservation before external work.
                try:
                    result = attempt_callback(request)
                    if not isinstance(result, dict):
                        raise TypeError("Adapter must return a result object.")
                except Exception as exc:
                    # Provider exception strings may contain headers or secrets.
                    result = {"status": "failed", "model_calls": None,
                              "summary": f"Attempt callback failed ({type(exc).__name__}); inspect the adapter's sanitized run log."}
                atomic_json(directory / "attempts" / f"{iteration:03d}.result.json", result)
                _apply_result(state, attempt, result)
                _refresh(state, state_provider)
                attempt["newly_verified_targets"] = sorted(set(state["verified_targets"]) - verified)
                _save(directory, state)
        except BaseException as exc:
            state.update(status="interrupted" if isinstance(exc, (KeyboardInterrupt, SystemExit)) else "failed",
                         stop_reason="runner_interrupted" if isinstance(exc, (KeyboardInterrupt, SystemExit)) else
                         f"state_or_runner_failure_{type(exc).__name__}")
            _save(directory, state)
            raise
        _save(directory, state)
        return state


def _md(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def _excerpt(value: object, limit: int = 900) -> str:
    """Bound report excerpts and redact accidental credential-shaped strings."""
    text = str(value or "").strip()
    text = re.sub(r"\bsk-(?:or-v1-)?[A-Za-z0-9_-]{16,}", "[redacted token]", text)
    text = re.sub(r"\bBearer\s+[A-Za-z0-9_.-]{16,}", "Bearer [redacted token]", text)
    return text if len(text) <= limit else text[:limit].rstrip() + " … [excerpt]"


def _report_native_path(directory: Path, item: dict) -> Path | None:
    if not isinstance(item.get("run_dir"), str):
        return None
    try:
        native = Path(item["run_dir"]).resolve()
        native.relative_to(directory.resolve() / "attempts")
        return native if native.is_dir() else None
    except (ValueError, OSError):
        return None


def _report_object(path: Path) -> dict:
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 16 * 1024 * 1024:
            return {}
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError, UnicodeError):
        return {}


def _next_repair_feedback(directory: Path, item: dict, state: dict) -> tuple[dict | None, dict]:
    """Read only the next matching CA request's persisted feedback fields."""
    next_item = next((row for row in state["attempts"] if row["iteration"] > item["iteration"]
                      and row["target_id"] == item["target_id"]), None)
    if not next_item:
        return None, {}
    native = _report_native_path(directory, next_item)
    if native is None:
        return next_item, {}
    path = native / "events.jsonl"
    try:
        if path.is_symlink() or path.stat().st_size > 16 * 1024 * 1024:
            return next_item, {}
        with path.open(encoding="utf-8") as handle:
            for index, line in enumerate(handle):
                if index >= 40:
                    break
                row = json.loads(line)
                if row.get("kind") != "model_request" or row.get("stage") not in ("CA", "Repair"):
                    continue
                for message in row.get("messages", []):
                    if message.get("role") != "user":
                        continue
                    payload = json.loads(message.get("content", "{}"))
                    feedback = payload.get("feedback") or {}
                    diagnostic = feedback.get("first_actionable_error") or (feedback.get("verification") or {}).get("repair_feedback") or {}
                    return next_item, diagnostic if isinstance(diagnostic, dict) else {}
    except (OSError, ValueError, UnicodeError, AttributeError):
        pass
    return next_item, {}


def _representative_evidence(directory: Path, item: dict, state: dict) -> list[str]:
    native = _report_native_path(directory, item)
    if native is None:
        return ["No native summary is available for this reservation; it is not counted as a completed proof.", ""]
    summary = _report_object(native / "summary.json")
    manifest = _report_object(native / "manifest.json")
    records = [row for row in summary.get("records", []) if isinstance(row, dict)]
    record = records[-1] if records else _report_object(native / "verified-checkpoint.json")
    proposal = record.get("proposal") or {}
    verification = record.get("verification") or {}
    relative = native.relative_to(directory.resolve()).as_posix()
    links = [f"[Native workflow report]({relative}/report.md)", f"[Native summary]({relative}/summary.json)"]
    for name in ("proof.lean", "verified-proof.lean", "repair-memory.json", "revision-evidence.json", "repair-state.json", "sa-repair-verification.json"):
        if (native / name).is_file():
            links.append(f"[{name}]({relative}/{name})")
    packet = manifest.get("benchmark") or {}
    formal_target = (packet.get("verification_contract") or {}).get("target") or item["target_id"]
    lines = [f"**Exact formal target:** `{_excerpt(formal_target, 200)}`.", "", " · ".join(links), ""]
    change = _report_object(native / "revision-evidence.json")
    if change.get("parent_iteration") is not None:
        lines.extend([f"**Repair lineage:** previous campaign iteration {change['parent_iteration']}; "
                      f"normalized proof changed: `{change.get('proof_changed')}`. Text changes alone do not certify progress.", ""])
    if not records and record:
        lines.extend(["The native review cycle did not complete; the retained checkpoint below records the local Lean check.", ""])
    if proposal:
        author = "Repair" if "Repair" in item.get("roles", []) else "CA"
        lines.extend([f"**{author} proposal:** {_excerpt(proposal.get('claim'), 700)}", "",
                      _excerpt(proposal.get("proof"), 1000) or "No mathematical explanation was recorded.", ""])
        certificate = proposal.get("certificate") or {}
        proof = (verification.get("proof_input") or {}).get("rendered_proof") or certificate.get("proof")
        if proof:
            excerpt = _excerpt("\n".join(str(proof).splitlines()[:20]), 1500).replace("```", "` ` `")
            lines.extend(["Submitted Lean excerpt (the source links contain the complete proof):", "", "```lean", excerpt, "```", ""])
    else:
        lines.extend(["**CA/Repair:** no completed proposal was saved in the native summary.", ""])
    status = verification.get("status", item.get("verification_status") or "not reached")
    lines.extend([f"**Actual Lean result at this iteration:** `{status}`. {_excerpt(verification.get('summary'), 500)}", ""])
    diagnostic = verification.get("repair_feedback") or {}
    first_gap = next(iter(verification.get("gaps") or []), "")
    message = diagnostic.get("message") or first_gap
    if message:
        lines.extend(["**First actionable diagnostic:** " + _excerpt(message, 1000), ""])
    if diagnostic.get("goal"):
        lines.extend(["Failed goal:", "", "```text", _excerpt(diagnostic["goal"], 1100).replace("```", "` ` `"), "```", ""])
    if diagnostic.get("failing_step"):
        lines.extend(["Failing step: " + _excerpt(diagnostic["failing_step"], 450), ""])
    if summary.get("error"):
        error = summary["error"]
        lines.extend(["**Execution interruption:** " + _excerpt(error.get("message") if isinstance(error, dict) else error, 600), ""])
    critique = record.get("critique") or {}
    if critique:
        lines.extend(["**SA assessment:** " + _excerpt(critique.get("assessment"), 900), ""])
        for gap in (critique.get("gaps") or [])[:3]:
            lines.append(f"- {_excerpt(gap.get('gap_id'), 100)} ({_excerpt(gap.get('severity'), 30)}): {_excerpt(gap.get('description'), 400)}")
        lines.append("")
    else:
        lines.extend(["**SA:** no completed assessment; consult the recorded roles and execution status above.", ""])
    advice = record.get("verification_advice") or {}
    if advice:
        lines.extend([f"**VA prediction:** `{_excerpt(advice.get('predicted_status'), 50)}`; agent advice is not certification.", "",
                      _excerpt(advice.get("diagnostic") or advice.get("assessment"), 800), "",
                      "Suggested next step: " + _excerpt(advice.get("suggested_next_step"), 600), ""])
    else:
        lines.extend(["**VA:** no completed decision was recorded.", ""])
    next_item, feedback = _next_repair_feedback(directory, item, state)
    if next_item:
        lines.extend([f"**Next attempt on this target:** iteration {next_item['iteration']} ({next_item['strategy']}).", ""])
        if feedback:
            lines.extend(["Recorded feedback delivered to that attempt: " +
                          _excerpt(feedback.get("message") or feedback.get("next_action"), 1000), ""])
        else:
            lines.extend(["No delivered diagnostic could be extracted from that attempt's saved request; the report does not infer delivery.", ""])
    return lines


def write_report(directory: Path, state: dict) -> None:
    directory = Path(directory)
    initial = set(state.get("initial_verified_targets") or [])
    verified = set(state.get("verified_targets", []))
    lines = ["# Hidden-q agent campaign report", "",
             f"Status: **{state['status']}**. Stop reason: `{state.get('stop_reason') or 'none'}`.", "",
             f"Iterations reserved: **{state['iterations_reserved']} / {state['max_iterations']}**. "
             f"Model calls reported: **{state.get('model_calls_reported', 0)}**; "
             f"conservatively charged: **{state.get('model_calls_charged', 0)} / {state['max_model_calls']}**.", "",
             f"Campaign deadline (UTC): `{state.get('deadline', 'unset')}`. No new iteration starts after the deadline.", "",
             "Interrupted or uncertain attempts consume their reserved iteration and up to three call slots. "
             "A reservation is saved before external work, and resume retains the original cap.", "",
             "## Mathematical outcome", "",
             ("The fixed main theorem has a fresh Lean verification receipt." if state["status"] == "succeeded" else
              "The full hidden-q theorem is not certified by this campaign."), "",
             f"Previously available proofs rechecked at campaign start: **{len(initial)}**. "
             f"New targets verified in this campaign: **{len(verified - initial)}**.", "",
             f"Last proof recheck: `{state.get('verification_checked_at') or 'not yet checked'}`. "
             "Saved JSON flags and agent claims are not accepted as verification receipts.", "",
             "## Workflow", "",
             "1. Recheck retained candidate proofs and their dependencies with Lean.",
             "2. Select one unproved target whose dependencies are verified.",
             "3. Reserve an iteration; run CA or repair, local Lean checking, then SA and VA where the proof interface permits review.",
             "4. Save native run evidence and recheck candidate certificates before crediting progress.",
             "5. After three unsuccessful attempts, reset strategy once. After two more, block that target and try an independent ready target.", "",
             "## Dependency status", "",
             "| Target | Status | Dependencies | Proof origin |", "| --- | --- | --- | --- |"]
    for target in state.get("targets", []):
        key = target["id"]
        origin = "rechecked baseline" if key in initial else "newly verified" if key in verified else "unproved"
        lines.append(f"| {_md(key)} | {target['status']} | {_md(', '.join(target['dependencies']) or 'none')} | {origin} |")
    if state.get('config', {}).get('research_question'):
        config = state['config']
        lines.extend(['', '## Research question and supplied context', '', config['research_question'], '',
                      config.get('provenance', ''), '',
                      f"Supplied foundational theorem declarations: **{len(config.get('supplied_theorems', []))}**. "
                      "These are provided context and are not counted as new agent proofs.", '',
                      'Recovery-target proof bodies and the completed reference solution are withheld from model prompts.', ''])
    if state.get('deadline_adjustment') or state.get('maintenance_events'):
        lines.extend(['', '## Operational corrections', ''])
        if state.get('deadline_adjustment'):
            lines.append('- '+state['deadline_adjustment']['reason'])
        lines.extend('- '+item['at']+': '+item['reason'] for item in state.get('maintenance_events',[]))
    audit = state.get("post_run_audit")
    if isinstance(audit, dict):
        lines.extend(["", "## Post-run Lean audit", "",
                      f"Checked at `{audit.get('checked_at', 'not recorded')}`. "
                      f"Additional targets verified: **{len(audit.get('additional_verified_targets', []))}**. "
                      f"Model calls added: **{audit.get('model_calls_added', 0)}**; iteration slots added: **{audit.get('iteration_slots_added', 0)}**.", "",
                      _excerpt(audit.get("note"), 1500), "",
                      "Post-run validation can verify a retained candidate after an interface repair. "
                      "The original iteration's recorded result is preserved in the table and evidence below.", ""])
        if audit.get("additional_verified_targets"):
            lines.extend(["Additional checked targets: " + ", ".join(f"`{_excerpt(key, 150)}`" for key in audit["additional_verified_targets"]) + ".", ""])
        for field, title in (("findings", "What this campaign established"), ("next_steps", "Next mathematical steps")):
            entries = audit.get(field)
            if isinstance(entries, list) and entries:
                lines.extend([f"## {title}", ""])
                lines.extend("- " + _excerpt(entry, 1400) for entry in entries)
                lines.append("")
    exports = (audit or {}).get("proof_exports", {}) if isinstance(audit, dict) else state.get("proof_exports", {})
    if isinstance(exports, dict) and exports:
        lines.extend(["## Verified proof exports", ""])
        for identifier, destination in sorted(exports.items()):
            if not isinstance(destination, str):
                continue
            try:
                path = (directory / destination).resolve()
                relative = path.relative_to(directory.resolve()).as_posix()
                if path.is_file():
                    lines.append(f"- [{_excerpt(identifier, 150)}]({relative})")
            except (ValueError, OSError):
                continue
        lines.append("")
    lines.extend(["", "## All iterations", "",
                  "| Iteration | Target | Strategy | Run status | Lean at the time | Calls | New verified targets | Native evidence |",
                  "| ---: | --- | --- | --- | --- | ---: | --- | --- |"])
    for item in state["attempts"]:
        link = "none"
        if item.get("run_dir"):
            relative = os.path.relpath(item["run_dir"], directory).replace("\\", "/")
            link = f"[run]({relative}/report.md)"
        lines.append(f"| {item['iteration']} | {_md(item['target_id'])} | {item['strategy']} | {item['status']} | "
                     f"{_md(item.get('verification_status') or 'not recorded')} | "
                     f"{item.get('model_calls') if item.get('model_calls') is not None else 'unknown'} | "
                     f"{_md(', '.join(item.get('newly_verified_targets', [])) or 'none')} | {link} |")
    representatives = []
    for item in state["attempts"]:
        if not representatives or item["strategy"] == "reset" or item.get("newly_verified_targets"):
            representatives.append(item)
    if state["attempts"] and state["attempts"][-1] not in representatives:
        representatives.append(state["attempts"][-1])
    lines.extend(["", "## Representative iterations", ""])
    for item in representatives:
        lines.extend([f"### Iteration {item['iteration']}: {item['target_id']}", "",
                      f"Strategy: **{item['strategy']}**. Roles recorded: {', '.join(item.get('roles', [])) or 'none yet'}.", "",
                      item.get("summary", "Reserved; no completed result yet."), "",
                      f"[Saved request](attempts/{item['iteration']:03d}.request.json)" +
                      (f" · [Saved result](attempts/{item['iteration']:03d}.result.json)" if
                       (directory / "attempts" / f"{item['iteration']:03d}.result.json").exists() else ""), ""])
        lines.extend(_representative_evidence(directory, item, state))
    lines.extend(["## Remaining work", ""])
    remaining = [target for target in state.get("targets", []) if target["status"] != "verified"]
    lines.extend([f"- `{item['id']}`: {item['status']}; dependencies: {', '.join(item['dependencies']) or 'none'}." for item in remaining]
                 or ["All registered targets have been verified."] if state.get("targets") else ["Dependency graph has not been loaded yet."])
    temporary = directory / "report.md.tmp"
    temporary.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.replace(temporary, directory / "report.md")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    start = sub.add_parser("start")
    start.add_argument("directory", type=Path)
    start.add_argument("--max-iterations", type=int, default=30)
    start.add_argument("--max-hours", type=float, default=5.0)
    start.add_argument("--config", type=Path, help="JSON configuration for the original workflow adapter.")
    start.add_argument("--seed-records", type=Path, help="Candidate proof records to recheck, never preverified flags.")
    start.add_argument("--adapter", default=DEFAULT_ADAPTER)
    resume = sub.add_parser("resume")
    resume.add_argument("directory", type=Path)
    status = sub.add_parser("status")
    status.add_argument("directory", type=Path)
    args = parser.parse_args(argv)
    directory = args.directory.resolve()
    if args.command == "start":
        config = json.loads(args.config.read_text(encoding="utf-8")) if args.config else {}
        seeds = json.loads(args.seed_records.read_text(encoding="utf-8")) if args.seed_records else []
        state = initialize_campaign(directory, config=config, max_iterations=args.max_iterations,
                                    seed_records=seeds, adapter=args.adapter, max_hours=args.max_hours)
    else:
        state = json.loads((directory / "campaign.json").read_text(encoding="utf-8"))
    if args.command != "status":
        try:
            module, name = state["adapter"].split(":", 1)
            callbacks = getattr(importlib.import_module(module), name)(state["config"], directory)
        except Exception as exc:
            with campaign_lock(directory):
                state = json.loads((directory / "campaign.json").read_text(encoding="utf-8"))
                state.update(status="failed", stop_reason=f"adapter_initialization_failed_{type(exc).__name__}")
                _save(directory, state)
            print(f"Campaign adapter initialization failed ({type(exc).__name__}). Report: {directory / 'report.md'}")
            return 1
        state = run_campaign(directory, *callbacks)
    print(json.dumps({key: state[key] for key in ("status", "stop_reason", "iterations_reserved",
                     "max_iterations", "model_calls_reported", "model_calls_charged", "verified_targets")}, indent=2))
    print(f"Report: {directory / 'report.md'}")
    return 0 if state["status"] in ("succeeded", "stopped", "ready", "running") else 1


if __name__ == "__main__":
    raise SystemExit(main())
