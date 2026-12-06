import json

from pipeline.placeholder import render_page


def _write(tmp_path):
    (tmp_path / "measure-volume.json").write_text(json.dumps({
        "openalex_by_year": {"2015": 757, "2016": 992}, "arxiv_by_year": {"2015": 90, "2016": 182},
        "backfill_items": 1749, "arxiv_backfill_items": 272, "arxiv_weekly_pre": 2366, "arxiv_weekly_post": 91,
        "openalex_last_7_days": 316, "measured_at": "2026-12-06T10:00:00+00:00"}))
    (tmp_path / "measure-feeds.json").write_text(json.dumps({"with_feed": 1, "total": 2, "vendors": [
        {"name": "BrainChip", "feed_url": "https://brainchip.com/feed/", "newest_entry": "2026-12-01"},
        {"name": "Texas Instruments", "feed_url": None, "newest_entry": None}]}))
    (tmp_path / "measure-affiliations.json").write_text(json.dumps({"arxiv_only_works": 308, "with_country": 0.847}))


def test_page_shows_measured_numbers(tmp_path):
    _write(tmp_path)
    html = render_page(tmp_path)
    assert "1,749" in html and "272" in html and "85%" in html and "1 of 2" in html
    assert "BrainChip" in html and "Texas Instruments" in html


def test_page_has_bar_tooltips_and_data_table(tmp_path):
    _write(tmp_path)
    html = render_page(tmp_path)
    assert "<title>2016: 992</title>" in html
    assert "<table" in html and "<td>2015</td><td>90</td><td>757</td>" in html


def test_page_escapes_vendor_names(tmp_path):
    _write(tmp_path)
    feeds = json.loads((tmp_path / "measure-feeds.json").read_text())
    feeds["vendors"][0]["name"] = "<script>x</script>"
    (tmp_path / "measure-feeds.json").write_text(json.dumps(feeds))
    assert "<script>x</script>" not in render_page(tmp_path)
