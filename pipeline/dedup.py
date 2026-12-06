"""One paper, one item: match an incoming item to a stored one by DOI, arXiv id, or title and first author."""

from __future__ import annotations

from pipeline.text import normalize

FILL_FIELDS = ("url", "venue")


def _surname(item: dict) -> str:
    authors = item.get("authors") or []
    return normalize(authors[0]).split()[-1] if authors and normalize(authors[0]) else ""


def match_key(item: dict) -> list[str]:
    ids = item.get("ids") or {}
    keys = []
    if ids.get("doi"):
        keys.append(f"doi:{ids['doi'].lower()}")
    if ids.get("arxiv"):
        keys.append(f"arxiv:{ids['arxiv']}")
    title = normalize(item.get("title") or "").rstrip(" .")
    if title:
        keys.append(f"title:{title}|{_surname(item)}")
    return keys


def merge(existing: dict, incoming: dict) -> dict:
    out = dict(existing)
    out["ids"] = {k: existing["ids"].get(k) or incoming["ids"].get(k) for k in ("doi", "arxiv", "openalex")}
    for f in FILL_FIELDS:
        if not out.get(f) and incoming.get(f):
            out[f] = incoming[f]
    if not out.get("abstract") and incoming.get("abstract"):
        out.update(abstract=incoming["abstract"], abstract_source=incoming["abstract_source"], low_confidence=False)
    if not out.get("institutions") and incoming.get("institutions"):
        out["institutions"] = incoming["institutions"]
    out["date"] = min(existing["date"], incoming["date"])
    return out


def add_or_merge(index: dict[str, dict], incoming: dict) -> tuple[dict, bool]:
    keys = set(match_key(incoming))
    for item_id, existing in index.items():
        if keys & set(match_key(existing)):
            merged = merge(existing, incoming)
            index[item_id] = merged
            return merged, False
    index[incoming["id"]] = incoming
    return incoming, True
