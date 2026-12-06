"""OpenAlex: counts by year, search with cursor paging, works by DOI, conversion to items."""

from __future__ import annotations

import os
import re
from typing import Iterator

import httpx

from pipeline.http import FetchError, get_json

BASE = "https://api.openalex.org"
MIN_INTERVAL = 0.2
_ARXIV_DOI = re.compile(r"^10\.48550/arxiv\.(.+)$", re.IGNORECASE)
_ARXIV_URL = re.compile(r"arxiv\.org/(?:abs|pdf)/([^/?#v]+(?:v\d+)?)", re.IGNORECASE)


def _params(**extra) -> dict:
    params = {k: v for k, v in extra.items() if v is not None}
    key = os.environ.get("OPENALEX_API_KEY", "").strip()
    if key:
        params["api_key"] = key
    return params


def _ta(query: str) -> str:
    """Filter clause searching titles and abstracts only (plain `search` also matches full text)."""
    return f"title_and_abstract.search:{query.replace(',', ' ')}"


def count_by_year(client: httpx.Client, search: str, years: range) -> dict[int, int]:
    params = _params(filter=f"{_ta(search)},publication_year:{years.start}-{years.stop - 1}",
                     group_by="publication_year")
    data = get_json(client, f"{BASE}/works", params, min_interval=MIN_INTERVAL)
    counts = {year: 0 for year in years}
    for group in data.get("group_by", []):
        year = int(group["key"])
        if year in counts:
            counts[year] = int(group["count"])
    return counts


def search(client: httpx.Client, search: str, from_date: str, to_date: str, per_page: int = 200,
           max_items: int | None = None, extra_filter: str | None = None) -> Iterator[dict]:
    flt = f"{_ta(search)},from_publication_date:{from_date},to_publication_date:{to_date}"
    if extra_filter:
        flt += "," + extra_filter
    cursor: str | None = "*"
    yielded = 0
    while cursor:
        data = get_json(client, f"{BASE}/works", _params(filter=flt, per_page=per_page, cursor=cursor),
                        min_interval=MIN_INTERVAL)
        for work in data.get("results", []):
            yield work
            yielded += 1
            if max_items is not None and yielded >= max_items:
                return
        cursor = data.get("meta", {}).get("next_cursor")


def work_by_doi(client: httpx.Client, doi: str) -> dict | None:
    try:
        return get_json(client, f"{BASE}/works/doi:{doi}", _params(), min_interval=MIN_INTERVAL)
    except FetchError as exc:
        if exc.status == 404:
            return None
        raise


def _short(openalex_id: str | None) -> str | None:
    return openalex_id.rsplit("/", 1)[-1] if openalex_id else None


def _doi(raw: str | None) -> str | None:
    if not raw:
        return None
    return re.sub(r"^https?://(dx\.)?doi\.org/", "", raw, flags=re.IGNORECASE)


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9.]+", "-", s.lower()).strip("-")


def arxiv_id_of(work: dict) -> str | None:
    doi = _doi(work.get("doi") or (work.get("ids") or {}).get("doi"))
    if doi:
        m = _ARXIV_DOI.match(doi)
        if m:
            return re.sub(r"v\d+$", "", m.group(1))
    for loc in work.get("locations") or []:
        for url in (loc.get("landing_page_url"), loc.get("pdf_url")):
            m = _ARXIV_URL.search(url or "")
            if m:
                return re.sub(r"v\d+$", "", m.group(1))
    return None


def arxiv_only(work: dict) -> bool:
    """True when every location of the work is an arXiv one (a fresh preprint)."""
    locs = work.get("locations") or []
    if not locs:
        return False
    for loc in locs:
        urls = " ".join(filter(None, (loc.get("landing_page_url"), loc.get("pdf_url"))))
        if "arxiv.org" not in urls.lower():
            return False
    return True


def item_id(doi: str | None, arxiv: str | None, openalex: str | None) -> str:
    if arxiv:
        return f"arxiv-{arxiv}"
    if doi:
        return f"doi-{_slug(doi)}"
    return f"openalex-{openalex}"


def to_item(work: dict) -> dict:
    from pipeline.text import from_inverted_index

    doi = _doi(work.get("doi") or (work.get("ids") or {}).get("doi"))
    arxiv = arxiv_id_of(work)
    if doi and _ARXIV_DOI.match(doi):
        doi = None  # an arXiv DOI identifies the preprint, which the arXiv id already does
    oa = _short(work.get("id") or (work.get("ids") or {}).get("openalex"))
    institutions: dict[str, dict] = {}
    authors = []
    for authorship in work.get("authorships") or []:
        authors.append((authorship.get("author") or {}).get("display_name") or "")
        for inst in authorship.get("institutions") or []:
            key = inst.get("id") or inst.get("display_name")
            if key and key not in institutions:
                institutions[key] = {"name": inst.get("display_name") or "", "ror": inst.get("ror"),
                                     "country": inst.get("country_code"), "lat": None, "lon": None}
    abstract = from_inverted_index(work.get("abstract_inverted_index")) or None
    primary = work.get("primary_location") or {}
    venue = (primary.get("source") or {}).get("display_name") if primary else None
    date = work.get("publication_date") or f"{work.get('publication_year', 1900)}-01-01"
    url = f"https://doi.org/{doi}" if doi else (f"https://arxiv.org/abs/{arxiv}" if arxiv else primary.get("landing_page_url"))
    return {
        "id": item_id(doi, arxiv, oa),
        "kind": "paper",
        "title": work.get("title") or work.get("display_name") or "(untitled)",
        "authors": authors,
        "date": date,
        "url": url,
        "venue": venue,
        "ids": {"doi": doi, "arxiv": arxiv, "openalex": oa},
        "institutions": list(institutions.values()),
        "abstract": abstract,
        "abstract_source": "openalex" if abstract else "none",
        "low_confidence": False,
    }


ARXIV_SOURCE = "S4306400194"  # OpenAlex source id of arXiv


def count(client: httpx.Client, search: str, from_date: str, to_date: str) -> int:
    params = _params(filter=f"{_ta(search)},from_publication_date:{from_date},to_publication_date:{to_date}",
                     per_page=1)
    return int(get_json(client, f"{BASE}/works", params, min_interval=MIN_INTERVAL)["meta"]["count"])
