"""Reuse only declared supporting targets, freshly checked against current packets."""
import json
from pathlib import Path

from .benchmarks import load_benchmark
from .records import digest, write_json
from .verification import is_verified_receipt, verify

DEFAULT_MEMORY = Path(__file__).resolve().parent / "runs" / ".lemma-memory"


class LemmaMemory:
    def __init__(self, root: Path = DEFAULT_MEMORY):
        self.root = Path(root)
        if any(path.is_symlink() for path in (self.root, *self.root.parents)):
            raise ValueError("Lemma memory cannot use symbolic links.")

    def publish(self, proposal: dict, packet: dict, receipt: dict) -> bool:
        if not is_verified_receipt(proposal, receipt):
            return False
        identifier = packet["id"]
        trusted = load_benchmark(identifier)
        if packet != trusted:
            return False
        self.root.mkdir(parents=True, exist_ok=True)
        path = self.root / (identifier + ".json")
        if path.is_symlink() or path.with_name(path.name + ".tmp").is_symlink():
            raise ValueError("Symlinked lemma memory entry.")
        write_json(path, {"schema_version": 1, "benchmark_id": identifier,
                          "benchmark_sha256": digest(packet), "proposal": proposal,
                          "source_sha256": receipt["source_sha256"], "toolchain": receipt["toolchain"],
                          "dependencies": packet.get("milestone_ids", [])})
        return True

    def retrieve(self, packet: dict) -> list[dict]:
        result = []
        # Never retrieve the current target or arbitrary matching theorems.
        for identifier in packet.get("milestone_ids", [])[:8]:
            if identifier == packet["id"]:
                continue
            path = self.root / (identifier + ".json")
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 1_000_000:
                continue
            try:
                saved = json.loads(path.read_text(encoding="utf-8"))
                supporting = load_benchmark(identifier)
                if saved.get("benchmark_sha256") != digest(supporting):
                    continue
                checked = verify(saved["proposal"], supporting)
                if not is_verified_receipt(saved["proposal"], checked):
                    continue
                result.append({"benchmark_id": identifier, "statement": supporting["statement"],
                               "assumptions": supporting["assumptions"],
                               "formal_target": supporting["verification_contract"]["target"],
                               "proof": saved["proposal"]["certificate"]["proof"],
                               "source_sha256": checked["source_sha256"], "freshly_verified": True})
            except (ValueError, KeyError, TypeError, OSError):
                continue
        return result
