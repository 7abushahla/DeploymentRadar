"""Fallback chain for abstracts: OpenAlex (already on the item), Crossref, Semantic Scholar, then none."""

from __future__ import annotations

import httpx

from pipeline.http import FetchError
from pipeline.sources import crossref, semanticscholar


def fill(item: dict, client: httpx.Client) -> dict:
    item = dict(item)
    if item.get("abstract"):
        item["low_confidence"] = False
        return item
    doi = (item.get("ids") or {}).get("doi")
    if doi:
        for source, fetch in (("crossref", crossref.abstract), ("semanticscholar", semanticscholar.abstract)):
            try:
                text = fetch(client, doi)
            except FetchError:
                text = None
            if text:
                item.update(abstract=text, abstract_source=source, low_confidence=False)
                return item
    item.update(abstract=None, abstract_source="none", low_confidence=True)
    return item
