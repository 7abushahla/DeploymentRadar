"""Semantic Scholar: abstract by DOI."""

from __future__ import annotations

import httpx

from pipeline.http import FetchError, get_json

MIN_INTERVAL = 1.0


def abstract(client: httpx.Client, doi: str) -> str | None:
    try:
        data = get_json(client, f"https://api.semanticscholar.org/graph/v1/paper/DOI:{doi}", {"fields": "abstract"},
                        min_interval=MIN_INTERVAL)
    except FetchError as exc:
        if exc.status == 404:
            return None
        raise
    value = (data.get("abstract") or "").strip()
    return value or None
