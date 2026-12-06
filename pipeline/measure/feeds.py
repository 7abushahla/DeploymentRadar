"""Which vendor newsrooms publish an RSS or Atom feed.

python -m pipeline.measure.feeds
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from time import mktime
from urllib.parse import urljoin, urlsplit

import feedparser
import httpx
import yaml

from pipeline.http import FetchError, get_text
from pipeline.measure.common import write

COMMON_PATHS = ("/feed", "/rss", "/rss.xml", "/news/rss", "/feed.xml")
_LINK = re.compile(r"<link[^>]+>", re.IGNORECASE)
_SCRIPT_URL = re.compile(r"https?://[^\s\"'<>\\]+?(?:rss|atom|feed)[^\s\"'<>\\]*", re.IGNORECASE)
_CLIENT_MARKERS = ("__NEXT_DATA__", "id=\"__next\"", "ng-version", "data-reactroot", "id=\"app\"></div>")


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
           "method": None, "entries": None, "newest_entry": None, "client_rendered": None}
    try:
        html = get_text(client, url, min_interval=0.5, retries=0)
        row["page_status"] = 200
    except FetchError as exc:
        row["page_status"] = exc.status
        html = ""
    candidates = [(u, "link-tag") for u in _feed_links(html, url)]
    candidates += [(u.rstrip("\\/"), "page-script") for u in dict.fromkeys(_SCRIPT_URL.findall(html))
                   if not re.search(r"feedback|\.(js|css|png|svg|jpg)(\?|$)", u, re.I)][:8]
    candidates += [(url.rstrip("/") + p, "common-path") for p in COMMON_PATHS]
    parts = urlsplit(url)
    root = f"{parts.scheme}://{parts.netloc}"
    if root.rstrip("/") != url.rstrip("/"):
        candidates += [(root + p, "site-root") for p in COMMON_PATHS]
    row["client_rendered"] = any(m in html for m in _CLIENT_MARKERS)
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

    client = make_client(timeout=10.0)
    client.headers["User-Agent"] = "Mozilla/5.0 (compatible; DeploymentRadar/0.1; +https://github.com/7abushahla/DeploymentRadar)"
    print(write("feeds", probe(client, REPO_ROOT / "data" / "sources.yaml")))


if __name__ == "__main__":
    main()
