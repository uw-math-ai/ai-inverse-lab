"""TheoremSearch (https://api.theoremsearch.com) at intake and at claim time.

POST /search {query, n_results} -> {theorems: [{theorem_id, name, body, slogan, theorem_type, link,
paper: {title, authors, year, link}, similarity}]}; fallback GET /graph/embedding?query=&n_results=&mode=full
(POST there returns 405). Latency was 3.5-23 s cold in December 2026, so timeouts are generous. Scores sit in
a narrow band, so hits are reported, never thresholded. Failures are returned, never raised.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://api.theoremsearch.com"


def _req(method: str, url: str, body: dict | None, timeout: float):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json", "User-Agent": "lean-proof-swarm"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


def search(query: str, n_results: int = 5, timeout: float = 45.0, base: str = BASE) -> dict:
    query = (query or "").strip()[:1000]
    out = {"query": query, "ok": False, "hits": [], "error": None, "endpoint": None, "seconds": None}
    if not query:
        out["error"] = "empty query"
        return out
    t0 = time.time()
    try:
        payload = _req("POST", base + "/search", {"query": query, "n_results": int(n_results)}, timeout)
        for t in payload.get("theorems", []):
            paper = t.get("paper") or {}
            out["hits"].append({"id": f"ts:thm:{t.get('theorem_id')}", "name": t.get("name"),
                                "kind": t.get("theorem_type"), "statement": (t.get("body") or "")[:1500],
                                "slogan": t.get("slogan"), "title": paper.get("title"),
                                "authors": list(paper.get("authors") or [])[:6], "year": paper.get("year"),
                                "link": t.get("link") or paper.get("link"), "similarity": t.get("similarity")})
        out.update(ok=True, endpoint="/search")
    except (urllib.error.URLError, OSError, ValueError) as exc:
        first = f"{type(exc).__name__}: {str(exc)[:200]}"
        try:
            qs = urllib.parse.urlencode({"query": query, "n_results": int(n_results), "mode": "full"})
            payload = _req("GET", base + "/graph/embedding?" + qs, None, timeout)
            for t in payload.get("results", []):
                out["hits"].append({"id": f"ts:stmt:{t.get('statement_id')}", "name": t.get("name"),
                                    "kind": t.get("kind"), "statement": (t.get("body") or "")[:1500],
                                    "slogan": t.get("slogan"), "title": t.get("title"),
                                    "authors": list(t.get("authors") or [])[:6], "year": t.get("year"),
                                    "link": t.get("url"), "similarity": t.get("similarity")})
            out.update(ok=True, endpoint="/graph/embedding")
        except (urllib.error.URLError, OSError, ValueError) as exc2:
            out["error"] = f"/search: {first}; /graph/embedding: {type(exc2).__name__}: {str(exc2)[:200]}"
    out["seconds"] = round(time.time() - t0, 2)
    return out


def digest(result: dict, k: int = 5, chars: int = 500) -> str:
    """Compact text for prompts."""
    if not result or not result.get("hits"):
        return "(no literature hits)"
    lines = []
    for h in result["hits"][:k]:
        who = ", ".join(h.get("authors") or [])
        lines.append(f"- [{h.get('id')}] {h.get('title') or '?'} ({who}, {h.get('year') or '?'}) {h.get('name') or ''}: "
                     f"{(h.get('statement') or '').strip()[:chars]}")
    return "\n".join(lines)
