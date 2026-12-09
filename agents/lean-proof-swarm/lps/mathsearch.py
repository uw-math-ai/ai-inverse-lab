"""Mathlib name search for provers (Loogle's JSON API), used when Lean reports an unknown identifier.

Provers are one-shot model calls, so they cannot search Mathlib themselves; the parent looks up the names a
failed proof used and that Lean did not know, and shows the provers what does exist. Results are cached for the
run. Network errors return no hits (the search is a help, never a requirement).
"""
from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request

BASE = os.environ.get("LPS_LOOGLE_URL") or "https://loogle.lean-lang.org/json"
_cache: dict[str, list[dict]] = {}


def _get(url: str, timeout: float) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "lean-proof-swarm/1 (mathlib name search)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:    # noqa: S310 - fixed https endpoint
        return json.loads(resp.read().decode("utf-8", "replace"))


def search(query: str, k: int = 5, timeout: float = 15.0) -> list[dict]:
    """[{name, type, module}] for a name fragment (for example ``Matrix.norm`` or ``nhds``)."""
    q = (query or "").strip()
    if not q or os.environ.get("LPS_NO_MATHLIB_SEARCH") == "1":
        return []
    if q in _cache:
        return _cache[q][:k]
    try:
        data = _get(f"{BASE}?q={urllib.parse.quote(q)}", timeout)
    except Exception:                                   # noqa: BLE001 - offline, rate limited, bad JSON
        return []
    hits = []
    for h in (data.get("hits") or [])[:20] if isinstance(data, dict) else []:
        if isinstance(h, dict) and h.get("name"):
            hits.append({"name": str(h["name"])[:200], "type": " ".join(str(h.get("type") or "").split())[:400],
                         "module": str(h.get("module") or "")[:200]})
    _cache[q] = hits
    return hits[:k]
