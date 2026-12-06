import json
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest

from pipeline import http
from pipeline.measure import affiliations, feeds, quota, volume

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    monkeypatch.setattr(http.time, "sleep", lambda s: None)
    http._last_call.clear()


def client_for(handler):
    return http.make_client(transport=httpx.MockTransport(handler))


def test_volume_weekly_counts_filter_hits(reg, monkeypatch):
    monkeypatch.setattr(volume.openalex, "count_by_year", lambda c, q, years: {y: 10 for y in years})
    monkeypatch.setattr(volume.openalex, "count", lambda c, q, a, b: 55)
    monkeypatch.setattr(volume.arxiv, "count", lambda c, q, y: 2)
    monkeypatch.setattr(volume.semanticscholar, "count", lambda c, q, y: 7)
    items = [{"title": "KWS on GAP9", "abstract": "We deploy on GAP9."},
             {"title": "Large language models", "abstract": "Scaling laws."},
             {"title": "Tiny models", "abstract": "Inference on a microcontroller."}]
    monkeypatch.setattr(volume.arxiv, "recent", lambda c, cats, days, **kw: items)
    out = volume.run(client_for(lambda r: httpx.Response(500)), reg, ["microcontroller"],
                     now=datetime(2026, 12, 6, tzinfo=timezone.utc))
    assert out["arxiv_weekly_pre"] == 3 and out["arxiv_weekly_post"] == 2
    assert out["openalex_by_year"][2015] == 10 and out["openalex_last_7_days"] == 55
    assert out["backfill_items"] == 10 * 12
    assert out["arxiv_by_year"][2026] == 2 and out["arxiv_backfill_items"] == 24
    assert out["s2_backfill_items"] == 7 * 12


def _work(institutions, arxiv_only=True):
    loc = {"landing_page_url": "https://arxiv.org/abs/2612.00001" if arxiv_only else "https://doi.org/10.1/x",
           "pdf_url": None, "source": None}
    return {"locations": [loc], "authorships": [{"author": {"display_name": "A"}, "institutions": institutions}]}


def test_affiliation_fractions(monkeypatch):
    works = [_work([{"id": "I1", "display_name": "U", "ror": "https://ror.org/1", "country_code": "AE"}]),
             _work([{"id": "I2", "display_name": "V", "ror": None, "country_code": None}]),
             _work([]),
             _work([{"id": "I3", "display_name": "W", "ror": "r", "country_code": "IT"}], arxiv_only=False)]
    monkeypatch.setattr(affiliations.openalex, "search", lambda *a, **k: iter(works))
    out = affiliations.run(client_for(lambda r: httpx.Response(500)), days=60,
                           now=datetime(2026, 12, 6, tzinfo=timezone.utc))
    assert out["arxiv_only_works"] == 3
    assert out["with_institution"] == pytest.approx(2 / 3)
    assert out["with_ror"] == pytest.approx(1 / 3)
    assert out["with_country"] == pytest.approx(1 / 3)


def _feed_client(routes):
    def handler(request):
        url = str(request.url)
        for key, fixture in routes.items():
            if url.endswith(key):
                return httpx.Response(200, content=(FIX / "feeds" / fixture).read_bytes())
        return httpx.Response(404)
    return client_for(handler)


def _sources(tmp_path, url):
    p = tmp_path / "sources.yaml"
    p.write_text(f"vendors:\n  - id: v1\n    name: Vendor One\n    newsroom_url: {url}\n")
    return p


def test_feed_found_via_link_tag(tmp_path):
    c = _feed_client({"/newsroom": "page_with_link.html", "/news/feed.xml": "rss.xml"})
    out = feeds.probe(c, _sources(tmp_path, "https://vendor.example/newsroom"))
    v = out["vendors"][0]
    assert v["feed_url"] == "https://vendor.example/news/feed.xml" and v["method"] == "link-tag"
    assert v["newest_entry"] == "2026-12-01" and v["entries"] == 2


def test_feed_found_via_common_path(tmp_path):
    c = _feed_client({"/newsroom": "page_plain.html", "/newsroom/feed": "rss.xml"})
    v = feeds.probe(c, _sources(tmp_path, "https://vendor.example/newsroom"))["vendors"][0]
    assert v["feed_url"] == "https://vendor.example/newsroom/feed" and v["method"] == "common-path"


def test_feed_absent(tmp_path):
    c = _feed_client({"/newsroom": "page_plain.html"})
    v = feeds.probe(c, _sources(tmp_path, "https://vendor.example/newsroom"))["vendors"][0]
    assert v["feed_url"] is None and v["method"] is None and v["page_status"] == 200


def test_quota_nights_rounds_up(tmp_path):
    f = tmp_path / "gold-abstract-m-p1.json"
    f.write_text(json.dumps({"model": "m", "input": "abstract", "predictions": [
        {"usage": [3000, 300]}, {"usage": [3400, 260]}, {"usage": [None, None]}]}))
    out = quota.estimate([f], weekly_post=700, backfill_items=10_001, nightly_tokens=1_000_000)
    row = out["by_run"]["m/abstract"]
    assert row["mean_input"] == 3200 and row["mean_output"] == 280
    assert row["items_per_night"] == 1_000_000 // 3480
    assert row["nights_backfill"] == -(-10_001 // row["items_per_night"])
    assert row["nights_weekly"] == -(-700 // row["items_per_night"])


def test_feed_found_inside_page_script(tmp_path):
    c = _feed_client({"/newsroom": "page_script_feed.html", "/releases?pagetemplate=rss": "rss.xml"})
    v = feeds.probe(c, _sources(tmp_path, "https://vendor.example/newsroom"))["vendors"][0]
    assert v["feed_url"] == "https://news.vendor.example/releases?pagetemplate=rss" and v["method"] == "page-script"


def test_feed_found_at_site_root(tmp_path):
    c = _feed_client({"/en/newsroom": "page_plain.html", "vendor.example/feed": "rss.xml"})
    v = feeds.probe(c, _sources(tmp_path, "https://vendor.example/en/newsroom"))["vendors"][0]
    assert v["feed_url"] == "https://vendor.example/feed" and v["method"] == "site-root"


def test_client_rendered_page_is_flagged(tmp_path):
    c = _feed_client({"/newsroom": "page_script_feed.html"})
    v = feeds.probe(c, _sources(tmp_path, "https://vendor.example/newsroom"))["vendors"][0]
    assert v["feed_url"] is None and v["client_rendered"] is True
