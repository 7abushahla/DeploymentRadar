"""Nightly ingest: pull new papers from arXiv and Semantic Scholar, keep those that pass the filter, merge
duplicates and store them (untagged).

python -m pipeline.ingest [--days N]
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

from pipeline.dedup import KeyMap, add_or_merge
from pipeline.entities import Registry
from pipeline.filter import load_terms, passes
from pipeline.measure.common import ARXIV_CATEGORIES, S2_QUERY
from pipeline.sources import abstracts, arxiv, semanticscholar
from pipeline.store import load_all, save


def ingest(client: httpx.Client | None, registry: Registry, terms: list[str], items_root: Path, now: datetime,
           days: int = 7, s2_days: int = 45) -> dict:
    """arXiv exposes a paper a working day or more after submission and Semantic Scholar indexes journal papers weeks
    after their publication date, so both windows overlap generously; merging makes the overlap harmless."""
    report = {"started": now.isoformat(), "pulled_arxiv": 0, "pulled_s2": 0, "passed_filter": 0, "new": 0,
              "merged": 0, "errors": []}
    incoming: list[dict] = []
    try:
        got = arxiv.recent(client, ARXIV_CATEGORIES, days=days, now=now, max_results=8000)
        report["pulled_arxiv"] = len(got)
        incoming += got
    except Exception as exc:  # one failing source must not stop the other
        report["errors"].append(f"arxiv: {exc}")
    try:
        since = (now - timedelta(days=s2_days)).date().isoformat()
        got = [semanticscholar.to_item(p) for p in semanticscholar.recent(client, S2_QUERY, since=since)]
        report["pulled_s2"] = len(got)
        incoming += got
    except Exception as exc:
        report["errors"].append(f"semanticscholar: {exc}")
    cov_path = Path(items_root).parent / "coverage.json"  # earliest day the store is complete from
    window_start = (now - timedelta(days=days)).date().isoformat()
    old = json.loads(cov_path.read_text()).get("start") if cov_path.exists() else None
    cov_path.parent.mkdir(parents=True, exist_ok=True)
    cov_path.write_text(json.dumps({"start": min(filter(None, [old, window_start]))}))
    index = load_all(items_root)
    keymap = KeyMap(index)
    today = now.date().isoformat()
    for item in incoming:
        if item["date"] > today:  # journal issue dates can lie in the future; date = earliest of published, first seen
            item = dict(item, date=today)
        if not passes(f"{item['title']} {item.get('abstract') or ''}", registry, terms).passed:
            continue
        report["passed_filter"] += 1
        merged, is_new = add_or_merge(index, item, keymap)
        if is_new:
            merged = abstracts.fill(merged, client) if client is not None else merged
            report["new"] += 1
        else:
            report["merged"] += 1
        save(items_root, merged)
    return report


def main() -> None:
    from pipeline.config import REPO_ROOT
    from pipeline.http import make_client
    from pipeline.store import ITEMS_ROOT

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--days", type=int, default=7)
    args = ap.parse_args()
    now = datetime.now(timezone.utc)
    report = ingest(make_client(), Registry.load(REPO_ROOT / "data" / "entities"),
                    load_terms(REPO_ROOT / "data" / "filter_terms.txt"), ITEMS_ROOT, now, args.days)
    out = REPO_ROOT / "data" / "runs" / f"{now.date().isoformat()}-ingest.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
