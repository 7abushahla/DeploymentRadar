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


BULK = "https://api.semanticscholar.org/graph/v1/paper/search/bulk"
RECENT_FIELDS = "title,abstract,externalIds,venue,publicationDate,year,authors"


def recent(client: httpx.Client, query: str, since: str, max_items: int = 1000) -> list[dict]:
    """Papers published on or after `since` (YYYY-MM-DD) matching a bulk-search query, following the paging token."""
    papers: list[dict] = []
    token = None
    while len(papers) < max_items:
        params = {"query": query, "fields": RECENT_FIELDS, "publicationDateOrYear": f"{since}:"}
        if token:
            params["token"] = token
        data = get_json(client, BULK, params, min_interval=MIN_INTERVAL, headers=_headers())
        papers.extend(data.get("data") or [])
        token = data.get("token")
        if not token:
            break
    return papers[:max_items]


def to_item(paper: dict) -> dict:
    from pipeline.sources.openalex import item_id

    ext = paper.get("externalIds") or {}
    doi, arxiv = ext.get("DOI"), ext.get("ArXiv")
    abstract = (paper.get("abstract") or "").strip() or None
    date = paper.get("publicationDate") or f"{paper.get('year') or 1900}-01-01"
    return {
        "id": item_id(doi, arxiv, None) if (doi or arxiv) else f"s2-{paper.get('paperId')}",
        "kind": "paper",
        "title": paper.get("title") or "(untitled)",
        "authors": [a.get("name") or "" for a in paper.get("authors") or []],
        "date": date,
        "url": f"https://doi.org/{doi}" if doi else (f"https://arxiv.org/abs/{arxiv}" if arxiv else
                                                      f"https://www.semanticscholar.org/paper/{paper.get('paperId')}"),
        "venue": paper.get("venue") or None,
        "ids": {"doi": doi, "arxiv": arxiv, "openalex": None},
        "institutions": [],
        "abstract": abstract,
        "abstract_source": "semanticscholar" if abstract else "none",
        "low_confidence": False,
    }
