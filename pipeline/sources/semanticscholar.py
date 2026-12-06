"""Semantic Scholar: abstract by DOI."""

from __future__ import annotations

import os

import httpx

from pipeline.http import FetchError, get_json

MIN_INTERVAL = 1.0


def _headers() -> dict | None:
    """Semantic Scholar's free key (S2_API_KEY); without it requests share a pool that is often throttled."""
    key = os.environ.get("S2_API_KEY", "").strip()
    return {"x-api-key": key} if key else None


def abstract(client: httpx.Client, doi: str) -> str | None:
    try:
        data = get_json(client, f"https://api.semanticscholar.org/graph/v1/paper/DOI:{doi}", {"fields": "abstract"},
                        min_interval=MIN_INTERVAL, headers=_headers())
    except FetchError as exc:
        if exc.status == 404:
            return None
        raise
    value = (data.get("abstract") or "").strip()
    return value or None


def count(client: httpx.Client, query: str, year: int) -> int:
    """Total papers in a year matching a bulk-search query (syntax: + AND, | OR, quoted phrases)."""
    data = get_json(client, "https://api.semanticscholar.org/graph/v1/paper/search/bulk",
                    {"query": query, "year": str(year), "fields": "title"}, min_interval=MIN_INTERVAL,
                    headers=_headers())
    return int(data.get("total") or 0)
