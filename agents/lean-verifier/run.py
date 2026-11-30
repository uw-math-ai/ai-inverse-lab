"""Lean verification agent entrypoint. Exit 0: a verdict was reached (it may be `rejected`).
Exit 2: bad input. Exit 3: no usable Lean. Exit 4: a self-check failed or the result is inconclusive."""
import json
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True          # the source tree is read-only on the platform
sys.path.insert(0, str(Path(__file__).resolve().parent))
from leanverifier import proof, report, scan, workflow                      # noqa: E402
from leanverifier.toolchain import PIN, Lean, ToolchainError          # noqa: E402

KEYS = {"mode", "workflow", "trajectory", "preamble", "statement", "lemmas", "proof", "file", "lean_timeout_seconds",
        "text", "folder", "max_pieces"}
MAX_FILE = 4 * 1024 * 1024


def log(message):
    print(message, flush=True)


def progress(value):
    print(json.dumps({"progress": value}), flush=True)


def load_file(name, root=None):
    root = root or os.environ.get("AGENT_DATASETS_DIR")
    if not root:
        raise workflow.SpecError("`file` needs a dataset: select one when launching")
    base, path = Path(root).resolve(), (Path(root) / name).resolve()
    if not path.is_relative_to(base) or not path.is_file() or path.stat().st_size > MAX_FILE:
        raise workflow.SpecError(f"`file` {name!r} is not a regular dataset file of at most {MAX_FILE} bytes")
    text = path.read_text(encoding="utf-8")
    if path.suffix in (".yaml", ".yml"):
        import yaml
        data = yaml.safe_load(text)
    else:
        data = json.loads(text)
    if not isinstance(data, dict) or set(data) - (KEYS - {"file"}):
        raise workflow.SpecError("the file must hold an object with the same fields as the inputs")
    return data


def parent_files():
    value = os.environ.get("AGENT_PARENT_FILES_DIR")
    return Path(value) if value and Path(value).is_dir() else None


def scan_texts(inputs):
    """Everything to scan: inline text, a dataset folder, and files handed over by a parent agent."""
    texts, skipped, sources = [], [], 0
    if inputs.get("text"):
        texts.append(("text", inputs["text"]))
        sources += 1
    folder, parent = inputs.get("folder"), parent_files()
    if folder:
        root = os.environ.get("AGENT_DATASETS_DIR")
        base = Path(root).resolve() if root else None
        path = (base / folder).resolve() if base else None
        if not path or path == base or not path.is_relative_to(base) or not path.is_dir():
            raise workflow.SpecError(f"`folder` {folder!r} is not a folder in a selected dataset")
        more, missed = scan.read_tree(path)
        texts, skipped, sources = texts + more, skipped + missed, sources + 1
    if parent and (parent / "scan").is_dir():
        more, missed = scan.read_tree(parent / "scan")
        texts, skipped, sources = texts + more, skipped + missed, sources + 1
    if not sources:
        raise workflow.SpecError("scan mode needs `text` or `folder`")
    return texts, skipped


def read_inputs():
    inputs = json.loads(Path(os.environ["AGENT_INPUT_PATH"]).read_text(encoding="utf-8"))
    if not isinstance(inputs, dict) or set(inputs) - KEYS:
        raise workflow.SpecError("unexpected input fields")
    if inputs.get("file"):
        inputs = {**load_file(inputs["file"]), **{k: v for k, v in inputs.items() if k != "file"}}
    parent = parent_files()
    if parent and (parent / "task.json").is_file():       # started by another agent (shared/lean_verify.py)
        inputs = {**load_file("task.json", parent), **inputs}
    mode = inputs.get("mode")
    if mode not in ("workflow", "proof", "scan"):
        raise workflow.SpecError("mode must be 'workflow', 'proof' or 'scan'")
    timeout = inputs.get("lean_timeout_seconds", 120)
    if isinstance(timeout, bool) or not isinstance(timeout, int) or not 10 <= timeout <= 1800:
        raise workflow.SpecError("lean_timeout_seconds must be an integer from 10 to 1800")
    if mode == "workflow":
        if "workflow" not in inputs:
            raise workflow.SpecError("workflow mode needs `workflow`")
        workflow.Workflow(inputs["workflow"], workflow.Ids())      # reject malformed input before starting Lean
    elif mode == "scan":
        pieces = inputs.get("max_pieces", 60)
        if isinstance(pieces, bool) or not isinstance(pieces, int) or not 1 <= pieces <= 500:
            raise workflow.SpecError("max_pieces must be an integer from 1 to 500")
        if not all(isinstance(inputs.get(k, ""), str) for k in ("text", "folder")):
            raise workflow.SpecError("`text` and `folder` must be strings")
        inputs["_texts"] = scan_texts(inputs)
    else:
        for key in ("statement", "proof"):
            if not isinstance(inputs.get(key), str) or not inputs[key].strip():
                raise workflow.SpecError(f"proof mode needs a non-empty `{key}`")
        for key in ("preamble", "lemmas"):
            if not isinstance(inputs.get(key, ""), str):
                raise workflow.SpecError(f"`{key}` must be a string")
    return inputs, mode, timeout


def main():
    output = Path(os.environ["AGENT_OUTPUT_DIR"])
    result = {"verdict": "unavailable", "mode": None, "summary": "", "checks": [], "required_lean": PIN["lean_version"]}

    def finish(code):
        report.write(output, result)
        log(f"VERDICT: {result['verdict']} - {result['summary']}")
        return code

    try:
        inputs, mode, timeout = read_inputs()
    except (workflow.SpecError, ValueError, OSError, RecursionError) as exc:
        result.update(verdict="invalid_input", summary=str(exc) or type(exc).__name__)
        return finish(2)
    result["mode"] = mode
    log(f"Mode: {mode}. Looking for Lean {PIN['lean_version']}")
    progress(0.05)
    lean = None
    try:
        lean = Lean(min(timeout, 300) if mode == "scan" else timeout)     # a scan must end within the job limit
        result["lean"] = {"version": lean.version, "source": lean.source}
        log(f"Lean found ({lean.source}): {lean.version}")
        if mode == "workflow":
            lean.library()
            log("FormalAgent library compiled; its soundness theorem holds")
        progress(0.15)
        log("Quality check: running canaries (known-good and known-bad inputs)")
        canaries = {"workflow": workflow, "proof": proof, "scan": scan}[mode].run_canaries(lean)
        result["canaries"] = canaries
        for c in canaries:
            log(f"  {'ok  ' if c['ok'] else 'FAIL'} {c['name']}: {c['got']}")
        if not all(c["ok"] for c in canaries):
            result.update(verdict="self_check_failed", summary="A canary gave the wrong answer, so no verdict is issued.")
            return finish(4)
        progress(0.6)
        log("Verifying the submission")
        if mode == "workflow":
            result.update(workflow.check_workflow(lean, inputs["workflow"], inputs.get("trajectory")))
        elif mode == "scan":
            texts, skipped = inputs["_texts"]
            result.update(scan.check_all(lean, texts, skipped, inputs.get("max_pieces", 60), log))
        else:
            result.update(proof.check_proof(lean, inputs))
        for c in result["checks"]:
            if c["status"] != "passed":
                log(f"  {c['status']}: layer {c['layer']} {c['name']} {c.get('node', '')} {c['detail']}"[:500])
        progress(0.95)
        code = finish(4 if result["verdict"] == "inconclusive" else 0)
        progress(1.0)
        return code
    except ToolchainError as exc:
        result.update(verdict="unavailable", summary=str(exc))
        return finish(3)
    except workflow.SpecError as exc:
        result.update(verdict="invalid_input", summary=str(exc))
        return finish(2)
    except workflow.CheckerDisagreement as exc:
        result.update(verdict="self_check_failed", summary=str(exc))
        return finish(4)
    finally:
        if lean:
            lean.close()


if __name__ == "__main__":
    sys.exit(main())
