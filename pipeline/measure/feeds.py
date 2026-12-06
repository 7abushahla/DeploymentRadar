"""Which vendor newsrooms publish an RSS or Atom feed.

python -m pipeline.measure.feeds
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from time import mktime
from urllib.parse import urljoin

import feedparser
import httpx
import yaml

from pipeline.http import FetchError, get_text
from pipeline.measure.common import write

COMMON_PATHS = ("/feed", "/rss", "/rss.xml", "/news/rss", "/feed.xml")
_LINK = re.compile(r"<link[^>]+>", re.IGNORECASE)


def _feed_links(html: str, base: str) -> list[str]:
    out = []
    for tag in _LINK.findall(html):
        if re.search(r'rel=["\']?alternate', tag, re.I) and re.search(r"application/(rss|atom)\+xml", tag, re.I):
            m = re.search(r'href=["\']([^"\']+)', tag, re.I)
            if m:
                out.append(urljoin(base, m.group(1)))
    return out


def _parse(client: httpx.Client, url: str) -> dict | None:
    try:
        body = get_text(client, url, min_interval=0.5, retries=0)
    except FetchError:
        return None
    feed = feedparser.parse(body)
    if feed.bozo or not feed.entries:
        return None
    dates = [e.get("published_parsed") or e.get("updated_parsed") for e in feed.entries]
    dates = [datetime.fromtimestamp(mktime(d)).date().isoformat() for d in dates if d]
    return {"entries": len(feed.entries), "newest_entry": max(dates) if dates else None}


def probe_one(client: httpx.Client, vendor: dict) -> dict:
    url = vendor["newsroom_url"]
    row = {"id": vendor["id"], "name": vendor["name"], "newsroom_url": url, "page_status": None, "feed_url": None,
           "method": None, "entries": None, "newest_entry": None}
    try:
        html = get_text(client, url, min_interval=0.5, retries=0)
        row["page_status"] = 200
    except FetchError as exc:
        row["page_status"] = exc.status
        html = ""
    candidates = [(u, "link-tag") for u in _feed_links(html, url)]
    candidates += [(url.rstrip("/") + p, "common-path") for p in COMMON_PATHS]
    for candidate, method in candidates:
        parsed = _parse(client, candidate)
        if parsed:
            row.update(feed_url=candidate, method=method, **parsed)
            break
    return row


def probe(client: httpx.Client, sources_path: Path) -> dict:
    vendors = yaml.safe_load(Path(sources_path).read_text())["vendors"]
    rows = []
    for v in vendors:
        rows.append(probe_one(client, v))
        print(f"{v['id']}: {rows[-1]['feed_url']}", flush=True)
    return {"vendors": rows, "with_feed": sum(r["feed_url"] is not None for r in rows), "total": len(rows)}


def main() -> None:
    from pipeline.config import REPO_ROOT
    from pipeline.http import make_client

    print(write("feeds", probe(make_client(timeout=10.0), REPO_ROOT / "data" / "sources.yaml")))


if __name__ == "__main__":
    main()
