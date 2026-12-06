"""Crossref: abstract by DOI (JATS markup stripped)."""

from __future__ import annotations

import httpx

from pipeline.http import FetchError, get_json
from pipeline.text import strip_jats

MIN_INTERVAL = 1.0


def abstract(client: httpx.Client, doi: str) -> str | None:
    try:
        data = get_json(client, f"https://api.crossref.org/works/{doi}", min_interval=MIN_INTERVAL)
    except FetchError as exc:
        if exc.status == 404:
            return None
        raise
    return strip_jats((data.get("message") or {}).get("abstract")) or None


def _title_ratio(a: str, b: str) -> float:
    from difflib import SequenceMatcher

    from pipeline.text import normalize

    return SequenceMatcher(None, normalize(a), normalize(b)).ratio()


def _meta(msg: dict) -> dict:
    parts = (msg.get("issued") or {}).get("date-parts") or [[None]]
    y, m, d = (parts[0] + [1, 1])[:3] if parts[0] and parts[0][0] else (1900, 1, 1)
    return {
        "doi": msg.get("DOI"),
        "title": (msg.get("title") or [""])[0],
        "date": f"{int(y):04d}-{int(m or 1):02d}-{int(d or 1):02d}",
        "venue": (msg.get("container-title") or [None])[0],
        "authors": [" ".join(filter(None, (a.get("given"), a.get("family")))) for a in msg.get("author") or []],
        "abstract": strip_jats(msg.get("abstract")) or None,
    }


def lookup(client: httpx.Client, doi: str | None = None, title: str | None = None,
           min_ratio: float = 0.9) -> dict | None:
    """Metadata by DOI, or by title search with a similarity check. Crossref needs no key."""
    try:
        if doi:
            data = get_json(client, f"https://api.crossref.org/works/{doi}", min_interval=MIN_INTERVAL)
            return _meta(data.get("message") or {})
        if title:
            data = get_json(client, "https://api.crossref.org/works",
                            {"query.bibliographic": title, "rows": 3}, min_interval=MIN_INTERVAL)
            for msg in (data.get("message") or {}).get("items", []):
                if _title_ratio(title, (msg.get("title") or [""])[0]) >= min_ratio:
                    return _meta(msg)
    except FetchError as exc:
        if exc.status == 404:
            return None
        raise
    return None
