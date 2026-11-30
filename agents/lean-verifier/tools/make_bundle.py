"""Build the Lean toolchain dataset from an extracted official release (run on a workstation).

    python tools/make_bundle.py /path/to/lean-4.35.0-linux /path/to/out/lean-4.35.0-linux

Keeps only what checking needs, copies files in place of symlinks, and prints the digest that
belongs in toolchain.json. Upload the output folder to the lab's datasets folder.
"""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from leanverifier.toolchain import tree_sha256  # noqa: E402


def wanted(rel):
    name, posix = rel.name, rel.as_posix()
    if posix == "bin/lean":
        return True
    return (posix.startswith("lib/lean/") and not name.endswith((".a", ".ilean"))
            and not posix.startswith(("lib/lean/Lake", "lib/lean/LeanChecker", "lib/lean/LeanExport")))


def main(source, target):
    for path in sorted(source.rglob("*")):
        rel = path.relative_to(source)
        if path.is_file() and wanted(rel):
            (target / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target / rel)
    files = [p for p in target.rglob("*") if p.is_file()]
    print(f"{len(files)} files, {sum(p.stat().st_size for p in files) / 2**20:.0f} MiB")
    print("bundle_sha256:", tree_sha256(target))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
