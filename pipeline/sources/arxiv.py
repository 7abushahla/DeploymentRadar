"""arXiv: recent submissions by category, and HTML full text."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser

import httpx

from pipeline.http import FetchError, get_text

API = "https://export.arxiv.org/api/query"
MIN_INTERVAL = 3.0  # arXiv API rule: one request every three seconds
NS = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
PAGE = 200


def _arxiv_id(entry_id: str) -> str:
    raw = entry_id.rsplit("/abs/", 1)[-1]
    return re.sub(r"v\d+$", "", raw)


def _entry_to_item(entry: ET.Element) -> dict:
    aid = _arxiv_id(entry.findtext("a:id", default="", namespaces=NS))
    doi_el = entry.find("arxiv:doi", NS)
    published = entry.findtext("a:published", default="", namespaces=NS)
    summary = " ".join((entry.findtext("a:summary", default="", namespaces=NS) or "").split())
    title = " ".join((entry.findtext("a:title", default="", namespaces=NS) or "").split())
    return {
        "id": f"arxiv-{aid}",
        "kind": "paper",
        "title": title or "(untitled)",
        "authors": [a.findtext("a:name", default="", namespaces=NS) for a in entry.findall("a:author", NS)],
        "date": published[:10],
        "url": f"https://arxiv.org/abs/{aid}",
        "venue": "arXiv",
        "ids": {"doi": doi_el.text.strip() if doi_el is not None and doi_el.text else None, "arxiv": aid,
                "openalex": None},
        "institutions": [],
        "abstract": summary or None,
        "abstract_source": "arxiv" if summary else "none",
        "low_confidence": False,
    }


def recent(client: httpx.Client, categories: list[str], days: int, now: datetime | None = None,
           max_results: int = 2000) -> list[dict]:
    """Items submitted in the last `days` days in any of `categories`, newest first."""
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=days)
    query = " OR ".join(f"cat:{c}" for c in categories)
    items: list[dict] = []
    start = 0
    while start < max_results:
        xml = get_text(client, API, {"search_query": query, "sortBy": "submittedDate", "sortOrder": "descending",
                                     "start": start, "max_results": PAGE}, min_interval=MIN_INTERVAL)
        entries = ET.fromstring(xml).findall("a:entry", NS)
        if not entries:
            break
        for entry in entries:
            published = datetime.fromisoformat(entry.findtext("a:published", namespaces=NS).replace("Z", "+00:00"))
            if published < cutoff:
                return items
            items.append(_entry_to_item(entry))
        if len(entries) < PAGE:
            break
        start += PAGE
    return items


class _TextExtractor(HTMLParser):
    SKIP = {"script", "style", "nav", "header", "footer", "noscript"}

    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def html_to_text(html: str) -> str:
    parser = _TextExtractor()
    parser.feed(html)
    text = " ".join(" ".join(parser.parts).split())
    return re.sub(r"\s+([.,;:!?])", r"\1", text)


def fulltext(client: httpx.Client, arxiv_id: str) -> str | None:
    try:
        html = get_text(client, f"https://arxiv.org/html/{arxiv_id}", min_interval=MIN_INTERVAL)
    except FetchError as exc:
        if exc.status == 404:
            return None
        raise
    return html_to_text(html) or None


def by_id(client: httpx.Client, arxiv_id: str) -> dict | None:
    xml = get_text(client, API, {"id_list": arxiv_id, "max_results": 1}, min_interval=MIN_INTERVAL)
    entries = ET.fromstring(xml).findall("a:entry", NS)
    if not entries or entries[0].find("a:published", NS) is None:
        return None
    return _entry_to_item(entries[0])


def find_by_title(client: httpx.Client, title: str, min_ratio: float = 0.9) -> dict | None:
    from difflib import SequenceMatcher

    from pipeline.text import normalize

    words = re.sub(r"[^\w\s-]", " ", title)
    xml = get_text(client, API, {"search_query": f'ti:"{words}"', "max_results": 3}, min_interval=MIN_INTERVAL)
    for entry in ET.fromstring(xml).findall("a:entry", NS):
        item = _entry_to_item(entry)
        if SequenceMatcher(None, normalize(title), normalize(item["title"])).ratio() >= min_ratio:
            return item
    return None


def count(client: httpx.Client, query: str, year: int) -> int:
    """Total arXiv submissions in a calendar year matching an arXiv search query."""
    q = f"({query}) AND submittedDate:[{year}01010000 TO {year}12312359]"
    xml = get_text(client, API, {"search_query": q, "max_results": 0}, min_interval=MIN_INTERVAL)
    total = ET.fromstring(xml).find("{http://a9.com/-/spec/opensearch/1.1/}totalResults")
    return int(total.text) if total is not None and total.text else 0
