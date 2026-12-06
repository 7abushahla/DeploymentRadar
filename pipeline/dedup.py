"""One paper, one item: match an incoming item to a stored one by DOI, arXiv id, or title and first author."""

from __future__ import annotations

import hashlib
import re
import unicodedata

from pipeline.text import normalize

FILL_FIELDS = ("url", "venue")


def _surname(item: dict) -> str:
    authors = item.get("authors") or []
    return normalize(authors[0]).split()[-1] if authors and normalize(authors[0]) else ""


def _title_key(title: str) -> str:
    """Letters and digits only, accents folded: "TinyKWS: Keyword Spotting" and "TinyKWS — keyword spotting?" agree."""
    folded = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().casefold()
    return re.sub(r"[^a-z0-9]", "", folded)


def match_key(item: dict) -> list[str]:
    ids = item.get("ids") or {}
    keys = []
    if ids.get("doi"):
        keys.append(f"doi:{ids['doi'].lower()}")
    if ids.get("arxiv"):
        keys.append(f"arxiv:{ids['arxiv']}")
    title = _title_key(item.get("title") or "")
    if title:
        keys.append(f"title:{title}|{_surname(item)}")
    return keys


class KeyMap:
    """Match key -> item id, built once, so merging is a lookup instead of a scan of the whole store."""

    def __init__(self, index: dict[str, dict]):
        self.keys: dict[str, str] = {}
        for iid, it in index.items():
            self.add(it, iid)

    def add(self, item: dict, item_id: str) -> None:
        for k in match_key(item):
            self.keys.setdefault(k, item_id)

    def find(self, item: dict) -> str | None:
        for k in match_key(item):
            if k in self.keys:
                return self.keys[k]
        return None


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


def add_or_merge(index: dict[str, dict], incoming: dict, keymap: KeyMap | None = None) -> tuple[dict, bool]:
    keymap = keymap or KeyMap(index)
    found = keymap.find(incoming)
    if found is not None and found in index:
        merged = merge(index[found], incoming)
        index[found] = merged
        keymap.add(merged, found)
        return merged, False
    if incoming["id"] in index:  # same id, different paper: never overwrite
        suffix = hashlib.sha1((incoming.get("title") or "").encode()).hexdigest()[:6]
        incoming = dict(incoming, id=f"{incoming['id']}-{suffix}")
    index[incoming["id"]] = incoming
    keymap.add(incoming, incoming["id"])
    return incoming, True
