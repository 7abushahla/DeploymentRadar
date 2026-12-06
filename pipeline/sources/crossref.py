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
