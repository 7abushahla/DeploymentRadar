"""How many items the pipeline sees: deployment works per year (OpenAlex) and per week (arXiv, before and after
the keyword filter).

python -m pipeline.measure.volume
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx

from pipeline.entities import Registry
from pipeline.filter import load_terms, passes
from pipeline.measure.common import ARXIV_CATEGORIES, ARXIV_QUERY, DEPLOYMENT_QUERY, S2_QUERY, write
from pipeline.sources import arxiv, openalex, semanticscholar

YEARS = range(2015, 2027)


def run(client: httpx.Client, registry: Registry, terms: list[str], now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    by_year = openalex.count_by_year(client, DEPLOYMENT_QUERY, YEARS)
    arxiv_by_year = {y: arxiv.count(client, ARXIV_QUERY, y) for y in YEARS}
    s2_by_year = {y: semanticscholar.count(client, S2_QUERY, y) for y in YEARS}
    week_ago = (now - timedelta(days=7)).date().isoformat()
    last7 = openalex.count(client, DEPLOYMENT_QUERY, week_ago, now.date().isoformat())
    items = arxiv.recent(client, ARXIV_CATEGORIES, days=7, now=now, max_results=8000)
    post = [i for i in items if passes(f"{i['title']} {i.get('abstract') or ''}", registry, terms).passed]
    return {
        "measured_at": now.isoformat(),
        "query": DEPLOYMENT_QUERY,
        "openalex_by_year": by_year,
        "openalex_last_7_days": last7,
        "arxiv_categories": ARXIV_CATEGORIES,
        "arxiv_weekly_pre": len(items),
        "arxiv_weekly_post": len(post),
        "backfill_items": sum(by_year.values()),
        "arxiv_query": ARXIV_QUERY,
        "arxiv_by_year": arxiv_by_year,
        "arxiv_backfill_items": sum(arxiv_by_year.values()),
        "s2_query": S2_QUERY,
        "s2_by_year": s2_by_year,
        "s2_backfill_items": sum(s2_by_year.values()),
    }


def main() -> None:
    from pipeline.config import REPO_ROOT
    from pipeline.http import make_client

    reg = Registry.load(REPO_ROOT / "data" / "entities")
    data = run(make_client(), reg, load_terms(REPO_ROOT / "data" / "filter_terms.txt"))
    print(write("volume", data))


if __name__ == "__main__":
    main()
