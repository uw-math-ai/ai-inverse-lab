"""Work with a study ledger on your own machine (the copy a run exports to output/ledger/, or one kept in git).

    python tools/ledger_cli.py show     <ledger.json>
    python tools/ledger_cli.py pending  <ledger.json>               statements waiting for your approval
    python tools/ledger_cli.py approve  <ledger.json> R3 <sha256>   freeze one; prints the verify-run input too
    python tools/ledger_cli.py confirm  <ledger.json> R3            you checked a kernel_verified result
    python tools/ledger_cli.py export   <ledger.json> --to "Lean Formalization/studies/<study>"
    python tools/ledger_cli.py seed     <ledger.json> > seed.json   the ledger_seed input for a run on another server

The ledger the runs use lives on the worker server (inside the lean-mathlib cache). A change made here reaches it
only through a run's input: ``approve``/``confirm`` for decisions, ``ledger_seed`` for a whole ledger. ``export``
writes ledger.json, Library.lean (the proved lemmas), gotchas.md and summary.md into a folder you commit to git.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from lps.ledger import Ledger, LedgerError, summary  # noqa: E402


def _path(p: str) -> Path:
    path = Path(p)
    return path / "ledger.json" if path.is_dir() else path


def _load(p: str) -> dict:
    return json.loads(_path(p).read_text(encoding="utf-8"))


def _with_ledger(p: str, fn):
    """Run fn(Ledger) on a temporary copy, then write the result back to the file."""
    data = _load(p)
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp) / data["study"]
        d.mkdir(parents=True)
        (d / "ledger.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        led = Ledger(data["study"], Path(tmp), log=lambda *_: None)
        out = fn(led)
        _path(p).write_text(json.dumps(led.reload(), ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["show", "pending", "approve", "confirm", "export", "seed"])
    ap.add_argument("ledger")
    ap.add_argument("args", nargs="*")
    ap.add_argument("--to", help="export: target folder")
    a = ap.parse_args(argv)
    try:
        if a.command == "show":
            print(summary(_load(a.ledger)))
        elif a.command == "pending":
            data = _load(a.ledger)
            for r in data["results"].values():
                audit = (r.get("lean") or {}).get("audit") or {}
                if audit.get("candidates") and r["state"] in ("conjecture", "numerically_supported", "informal_proof",
                                                               "referee_accepted", "analysis_checked"):
                    print(f"## {r['id']}: {r['title']}\n{r.get('claim') or r['statement']}\n"
                          f"equivalence of independent formalizations: {audit.get('equivalence')}")
                    for c in audit["candidates"]:
                        print(f"  {c['lean']}\n  sha256 {c['sha256']}{'  VACUOUS' if c.get('vacuous') else ''}")
                    print()
        elif a.command == "approve":
            rid, sha = a.args[:2]
            print(_with_ledger(a.ledger, lambda led: led.approve(rid, sha, "human (ledger_cli)")))
            print("Input for the next verify run:\n" + json.dumps({"approve": [{"id": rid, "sha256": sha}]}))
        elif a.command == "confirm":
            rid = a.args[0]

            def confirm(led):
                r = led.get(rid)
                if not r or r["state"] != "kernel_verified":
                    raise LedgerError(f"{rid} is not kernel_verified")
                led.advance(rid, "human_confirmed", "confirmed by a person (ledger_cli)")
                return f"{rid}: human_confirmed"
            print(_with_ledger(a.ledger, confirm))
            print("Input for the next verify run:\n" + json.dumps({"confirm": [rid]}))
        elif a.command == "export":
            if not a.to:
                ap.error("export needs --to <folder>")
            src, dst = _path(a.ledger).parent, Path(a.to)
            dst.mkdir(parents=True, exist_ok=True)
            for name in ("ledger.json", "Library.lean", "gotchas.md", "summary.md"):
                if (src / name).is_file():
                    shutil.copyfile(src / name, dst / name)
            if (src / "results").is_dir():
                shutil.copytree(src / "results", dst / "results", dirs_exist_ok=True)
            print(f"exported to {dst}; commit it with git")
        elif a.command == "seed":
            print(json.dumps(_load(a.ledger), ensure_ascii=False))
    except (LedgerError, OSError, ValueError, KeyError, IndexError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
