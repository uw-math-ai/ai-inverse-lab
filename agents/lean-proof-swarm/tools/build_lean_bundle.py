"""Build the 'lean-prelude' shared dataset from a local, already-built Lake project (run on a lab machine).

    python tools/build_lean_bundle.py --project "<path>/Lean Formalization/TauCeti" --out <folder>
        [--module Mathlib.Tactic.Ring ...] [--toolchain-zip lean-4.36.0-rc2-linux.zip]
        [--verify-lean <path to lean or lean.exe>]

It computes the import closure of the domain prelude by reading the `import` headers of the package sources
(including the module system's `public`/`meta`/`all` forms), copies the compiled files Lean needs for each
module (.olean, .olean.private, .olean.server, .ir, .ir.sig; .olean files are platform independent, which is
why Mathlib's cache serves one set to every OS) into <out>/oleans/, and writes <out>/bundle.json. With
--toolchain-zip it also unpacks the runnable part of a Linux release zip into <out>/toolchain/, so runs need
no download. Upload <out> to the lab OneDrive as datasets/lean-prelude-4.36.0-rc2 (section 7 of
agents/instructions.md); a run's datasets may total 4 GiB.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
from lps.lean_env import DEFAULT_PRELUDE, DEFAULT_VERSION, extract_toolchain  # noqa: E402

CORE = ("Init", "Std", "Lean", "Lake")
EXTS = (".olean", ".olean.private", ".olean.server", ".ir", ".ir.sig")
IMPORT = re.compile(r"^(?:public\s+)?(?:meta\s+)?import\s+(?:all\s+)?([A-Za-z0-9_.'«»]+)\s*$")


def header_imports(src: Path) -> list[str]:
    text = src.read_text(encoding="utf-8", errors="replace")
    text = re.sub(r"/-.*?-/", "", text, flags=re.S)           # block comments and module docs
    out = []
    for line in text.splitlines():
        s = line.split("--", 1)[0].strip()
        if not s or s in ("module", "prelude"):
            continue
        m = IMPORT.match(s)
        if not m:
            break
        out.append(m.group(1))
    return out


def roots(project: Path) -> list[tuple[Path, Path]]:
    """(source root, build lib root) for the project and each package."""
    pairs = [(project, project / ".lake" / "build" / "lib" / "lean")]
    pk = project / ".lake" / "packages"
    if pk.is_dir():
        pairs += [(p, p / ".lake" / "build" / "lib" / "lean") for p in sorted(pk.iterdir()) if p.is_dir()]
    return pairs


def locate(module: str, pairs) -> tuple[Path, Path] | None:
    rel = Path(*module.split("."))
    for src_root, lib in pairs:
        if (lib / rel.with_suffix(".olean")).is_file():
            src = src_root / rel.with_suffix(".lean")
            return (src if src.is_file() else None), lib
    return None


def closure(modules: list[str], pairs) -> tuple[list[tuple[str, Path]], list[str]]:
    seen, order, missing, stack = set(), [], [], list(modules)
    while stack:
        m = stack.pop()
        if m in seen or m.split(".")[0] in CORE:
            continue
        seen.add(m)
        hit = locate(m, pairs)
        if hit is None:
            missing.append(m)
            continue
        src, lib = hit
        order.append((m, lib))
        if src is not None:
            stack.extend(header_imports(src))
        else:
            missing.append(m + " (no source to read imports from)")
    return order, missing


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--module", action="append", help="prelude module (repeatable; default: the agent's prelude)")
    ap.add_argument("--toolchain-zip", type=Path)
    ap.add_argument("--verify-lean", type=Path, help="lean binary used to test-compile the prelude from the bundle")
    a = ap.parse_args()
    modules = a.module or list(DEFAULT_PRELUDE)
    pairs = roots(a.project.resolve())
    t0 = time.time()
    order, missing = closure(modules, pairs)
    if missing:
        print("missing modules (not built in this project?):", *missing[:20], sep="\n  ")
        return 1
    dest = a.out / "oleans"
    nbytes = 0
    for m, lib in order:
        rel = Path(*m.split("."))
        for ext in EXTS:
            f = lib / (str(rel) + ext)
            if f.is_file():
                target = dest / (str(rel) + ext)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, target)
                nbytes += f.stat().st_size
    manifest = {}
    mpath = a.project / "lake-manifest.json"
    if mpath.is_file():
        for p in json.loads(mpath.read_text(encoding="utf-8")).get("packages", []):
            manifest[p.get("name")] = p.get("rev")
    tc = (a.project / "lean-toolchain").read_text(encoding="utf-8").strip() if (a.project / "lean-toolchain").is_file() else ""
    version = tc.split(":v")[-1] if ":v" in tc else DEFAULT_VERSION
    meta = {"lean_version": version, "lean_toolchain": tc, "prelude": modules, "modules": len(order),
            "bytes": nbytes, "built": time.strftime("%Y-%m-%d"), "package_revs": manifest,
            "toolchain_included": bool(a.toolchain_zip)}
    if a.toolchain_zip:
        tmp = Path(tempfile.mkdtemp(prefix="lps_tc_"))
        lean = extract_toolchain(a.toolchain_zip, tmp, print)
        top = lean.parent.parent
        shutil.copytree(top, a.out / "toolchain", dirs_exist_ok=True)
        shutil.rmtree(tmp, ignore_errors=True)
    (a.out / "bundle.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"bundle: {len(order)} modules, {nbytes / 2**20:.0f} MiB in {time.time() - t0:.0f}s -> {a.out}")
    if a.verify_lean:
        test = a.out / "_verify.lean"
        test.write_text("".join(f"import {m}\n" for m in modules) + "\nexample : (2 : ℕ) + 2 = 4 := by norm_num\n",
                        encoding="utf-8", newline="\n")
        env = {**os.environ, "LEAN_PATH": str(dest)}
        r = subprocess.run([str(a.verify_lean), "--json", str(test)], capture_output=True, text=True, env=env,
                           encoding="utf-8", errors="replace")
        test.unlink()
        print("verify:", "OK" if r.returncode == 0 else f"FAILED ({r.returncode})\n{r.stdout[-2000:]}{r.stderr[-1000:]}")
        return 0 if r.returncode == 0 else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
