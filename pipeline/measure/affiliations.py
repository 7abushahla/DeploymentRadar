"""Does OpenAlex carry affiliations for fresh arXiv-only deployment preprints? The map depends on it.

python -m pipeline.measure.affiliations
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx

from pipeline.measure.common import DEPLOYMENT_QUERY, write
from pipeline.sources import openalex


def run(client: httpx.Client, days: int = 60, now: datetime | None = None, max_items: int = 400) -> dict:
    now = now or datetime.now(timezone.utc)
    start = (now - timedelta(days=days)).date().isoformat()
    works = openalex.search(client, DEPLOYMENT_QUERY, start, now.date().isoformat(), max_items=max_items,
                            extra_filter=f"locations.source.id:{openalex.ARXIV_SOURCE}")
    n = inst = ror = country = 0
    for work in works:
        if not openalex.arxiv_only(work):
            continue
        n += 1
        insts = [i for a in work.get("authorships") or [] for i in a.get("institutions") or []]
        inst += bool(insts)
        ror += any(i.get("ror") for i in insts)
        country += any(i.get("country_code") for i in insts)
    frac = (lambda k: k / n) if n else (lambda k: None)
    return {"measured_at": now.isoformat(), "days": days, "arxiv_only_works": n, "with_institution": frac(inst),
            "with_ror": frac(ror), "with_country": frac(country)}


def main() -> None:
    from pipeline.http import make_client

    print(write("affiliations", run(make_client())))


if __name__ == "__main__":
    main()
