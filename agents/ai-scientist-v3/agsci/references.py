"""Reference retrieval for the paper (AI-Scientist-v3 ``retrieve-references`` skill, condensed).

Queries OpenAlex (falling back to the arXiv API) over HTTPS through the job's internet gateway and builds
BibTeX only from returned metadata, so the writer can cite real works only. No identifying information
about the researcher is sent: requests carry a generic User-Agent and no contact address.
"""
from __future__ import annotations

import json
import re
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from .util import log

UA = {"User-Agent": "ai-scientist-v3-research-agent/1.0"}


def _get(url: str, timeout: float = 30) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as response:
        return response.read()


def _abstract(inv: dict | None, limit: int = 600) -> str:
    if not isinstance(inv, dict):
        return ""
    pos = sorted((p, w) for w, ps in inv.items() for p in ps)
    return " ".join(w for _, w in pos)[:limit]


def openalex(query: str, n: int = 6) -> list[dict]:
    url = ("https://api.openalex.org/works?per-page=%d&search=%s&select=id,doi,display_name,publication_year,"
           "authorships,primary_location,cited_by_count,abstract_inverted_index,type") % (n, urllib.parse.quote(query))
    data = json.loads(_get(url))
    out = []
    for w in data.get("results", []):
        venue = (((w.get("primary_location") or {}).get("source")) or {}).get("display_name")
        authors = [((a.get("author") or {}).get("display_name")) for a in w.get("authorships") or []]
        out.append({"title": w.get("display_name"), "year": w.get("publication_year"),
                    "authors": [a for a in authors if a][:12], "venue": venue,
                    "doi": (w.get("doi") or "").replace("https://doi.org/", "") or None,
                    "url": w.get("id"), "citations": w.get("cited_by_count") or 0,
                    "abstract": _abstract(w.get("abstract_inverted_index")), "source": "openalex", "query": query,
                    "type": w.get("type")})
    return out


def arxiv(query: str, n: int = 5) -> list[dict]:
    url = "https://export.arxiv.org/api/query?max_results=%d&search_query=all:%s" % (n, urllib.parse.quote(query))
    ns = {"a": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(_get(url))
    out = []
    for e in root.findall("a:entry", ns):
        title = " ".join((e.findtext("a:title", "", ns) or "").split())
        year = (e.findtext("a:published", "", ns) or "")[:4]
        authors = [" ".join((a.findtext("a:name", "", ns) or "").split()) for a in e.findall("a:author", ns)]
        out.append({"title": title, "year": int(year) if year.isdigit() else None, "authors": authors[:12],
                    "venue": "arXiv preprint", "doi": None, "url": e.findtext("a:id", "", ns), "citations": 0,
                    "abstract": " ".join((e.findtext("a:summary", "", ns) or "").split())[:600], "source": "arxiv",
                    "query": query, "type": "preprint"})
    return out


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _ascii(s: str) -> str:
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()


def search(queries: list[str], max_refs: int) -> list[dict]:
    found: dict[str, dict] = {}
    for q in queries:
        items: list[dict] = []
        try:
            items = openalex(q)
        except Exception as exc:  # noqa: BLE001 - network is best-effort
            log(f"OpenAlex query failed ({type(exc).__name__}); trying arXiv")
        if not items:
            try:
                items = arxiv(q)
            except Exception as exc:  # noqa: BLE001
                log(f"arXiv query failed ({type(exc).__name__})")
        for rank, it in enumerate(items):
            if not it.get("title") or not it.get("authors") or not it.get("year"):
                continue
            if it.get("type") in ("paratext", "erratum", "retraction", "peer-review"):
                continue
            key = _norm(it.get("doi") or it["title"])
            it["score"] = (it.get("citations") or 0) ** 0.5 + (6 - rank) * 2
            if key not in found or found[key]["score"] < it["score"]:
                found[key] = it
    ranked = sorted(found.values(), key=lambda r: -r["score"])
    per_query: dict[str, int] = {}
    chosen = []
    for item in ranked:  # keep coverage: at most 4 works per query
        if per_query.get(item["query"], 0) >= 4:
            continue
        per_query[item["query"]] = per_query.get(item["query"], 0) + 1
        chosen.append(item)
        if len(chosen) >= max_refs:
            break
    keys: set[str] = set()
    for item in chosen:
        last = re.sub(r"[^A-Za-z]", "", _ascii(item["authors"][0].split()[-1])) or "anon"
        word = next((w for w in re.findall(r"[A-Za-z]+", _ascii(item["title"])) if len(w) > 3), "work")
        key = f"{last.lower()}{item['year']}{word.lower()}"
        while key in keys:
            key += "x"
        keys.add(key)
        item["key"] = key
    return chosen


def _bib_escape(s: str) -> str:
    s = _ascii(s)
    for ch in "&%$#_":
        s = s.replace(ch, "\\" + ch)
    return s.replace("{", "").replace("}", "")


def bibtex(refs: list[dict]) -> str:
    entries = []
    for r in refs:
        kind = "article" if r.get("venue") and r.get("source") == "openalex" else "misc"
        fields = [f"  title = {{{{{_bib_escape(r['title'])}}}}}",
                  f"  author = {{{' and '.join(_bib_escape(a) for a in r['authors'])}}}",
                  f"  year = {{{r['year']}}}"]
        if r.get("venue"):
            fields.append(f"  {'journal' if kind == 'article' else 'howpublished'} = {{{_bib_escape(r['venue'])}}}")
        if r.get("doi"):
            fields.append(f"  doi = {{{r['doi']}}}")
        elif r.get("url"):
            fields.append(f"  url = {{{r['url']}}}")
        entries.append(f"@{kind}{{{r['key']},\n" + ",\n".join(fields) + "\n}")
    return "\n\n".join(entries) + "\n"
