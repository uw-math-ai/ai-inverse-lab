"""Run the agent end to end on this machine: the fake platform stands in for subagents, Lean is local.

    python tests/run_local.py smoke_swarm --bundle <lean-prelude folder> --lean-bin <lean or lean.exe>
    python tests/run_local.py inputs.json --bundle ... --lean-bin ...

The bundle is the folder tools/build_lean_bundle.py writes (the same thing the website mounts as a dataset),
so this exercises the dataset code path; --lean-bin replaces the Linux toolchain download. Presets with
llm=mock make no model calls. Output goes to tests/_out/<name>/ (ignored by git).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AGENT = HERE.parent
sys.path.insert(0, str(HERE))
from fake_platform import FakePlatform  # noqa: E402


def run(target: str, bundle: Path | None, lean_bin: Path | None, quiet: bool = False) -> tuple[int, dict, Path]:
    if target.endswith(".json"):
        inputs, name = json.loads(Path(target).read_text(encoding="utf-8")), Path(target).stem
    else:
        inputs, name = {"preset": target}, target
    out = HERE / "_out" / name
    if out.exists():
        for f in out.iterdir():
            f.unlink()
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="lps_local_"))
    (tmp / "inputs.json").write_text(json.dumps(inputs), encoding="utf-8")
    lean_env = {}
    if bundle:
        lean_env["LPS_BUNDLE_DIR"] = str(bundle)
    if lean_bin:
        lean_env["LPS_LEAN_BIN"] = str(lean_bin)
    with FakePlatform(tmp / "platform", extra_env=lean_env) as fp:
        env = {**os.environ, **fp.env(), **lean_env, "AGENT_INPUT_PATH": str(tmp / "inputs.json"),
               "AGENT_OUTPUT_DIR": str(out), "LPS_SCRATCH": str(tmp)}
        for k in ("AGENT_PROVIDER", "AGENT_DATASETS_DIR"):
            env.pop(k, None)
        t0 = time.time()
        proc = subprocess.run([sys.executable, "run.py"], cwd=AGENT, env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
    (out / "_stdout.log").write_text(proc.stdout + proc.stderr, encoding="utf-8")
    if not quiet:
        print(proc.stdout[-6000:], proc.stderr[-3000:], sep="\n")
    result = json.loads((out / "result.json").read_text(encoding="utf-8")) if (out / "result.json").exists() else {}
    print(f"== {name}: exit {proc.returncode}, status {result.get('status')}, claim {result.get('claim_type')}, "
          f"{time.time() - t0:.0f}s, subagents {(result.get('subagents') or {}).get('spawned', 0)}, output {out}")
    return proc.returncode, result, out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("target", help="preset name or an inputs .json file")
    ap.add_argument("--bundle", type=Path, default=os.environ.get("LPS_TEST_BUNDLE"))
    ap.add_argument("--lean-bin", type=Path, default=os.environ.get("LPS_TEST_LEAN"))
    a = ap.parse_args()
    code, _, _ = run(a.target, a.bundle, a.lean_bin)
    sys.exit(code)
