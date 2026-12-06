from datetime import datetime, timezone

from pipeline import ingest as ing
from pipeline.store import load_all
from test_store import item

NOW = datetime(2026, 12, 6, tzinfo=timezone.utc)


def _patch(monkeypatch, arxiv_items=(), s2_papers=(), arxiv_error=None):
    def arx(client, cats, days, now=None, **kw):
        if arxiv_error:
            raise arxiv_error
        return list(arxiv_items)
    monkeypatch.setattr(ing.arxiv, "recent", arx)
    monkeypatch.setattr(ing.semanticscholar, "recent", lambda c, q, since, **kw: list(s2_papers))
    monkeypatch.setattr(ing.abstracts, "fill", lambda it, c: it)


S2_PAPER = {"paperId": "p1", "title": "TinyML keyword spotting on the nRF52840", "abstract": "We deploy on a microcontroller.",
            "externalIds": {"DOI": "10.1109/IOTJ.2026.1"}, "venue": "IoT-J", "publicationDate": "2026-12-03",
            "authors": [{"name": "Lina Haddad"}]}


def test_new_items_saved_and_counted(tmp_path, reg, monkeypatch):
    _patch(monkeypatch, arxiv_items=[item(abstract="Inference on a microcontroller.")], s2_papers=[S2_PAPER])
    report = ing.ingest(None, reg, ["microcontroller"], tmp_path, NOW)
    assert report["pulled_arxiv"] == 1 and report["pulled_s2"] == 1 and report["new"] == 2
    assert set(load_all(tmp_path)) == {"arxiv-2612.00001", "doi-10.1109-iotj.2026.1"}


def test_filtered_out_items_not_saved(tmp_path, reg, monkeypatch):
    _patch(monkeypatch, arxiv_items=[item(title="Large language model scaling", abstract="Scaling laws.")])
    report = ing.ingest(None, reg, ["microcontroller"], tmp_path, NOW)
    assert report["passed_filter"] == 0 and load_all(tmp_path) == {}


def test_merge_counts_existing(tmp_path, reg, monkeypatch):
    _patch(monkeypatch, arxiv_items=[item(abstract="On a microcontroller.")])
    ing.ingest(None, reg, ["microcontroller"], tmp_path, NOW)
    report = ing.ingest(None, reg, ["microcontroller"], tmp_path, NOW)
    assert report["new"] == 0 and report["merged"] == 1 and len(load_all(tmp_path)) == 1


def test_failing_source_is_reported_and_others_continue(tmp_path, reg, monkeypatch):
    _patch(monkeypatch, s2_papers=[S2_PAPER], arxiv_error=RuntimeError("arxiv down"))
    report = ing.ingest(None, reg, ["microcontroller"], tmp_path, NOW)
    assert report["new"] == 1 and "arxiv" in report["errors"][0]


def test_future_publication_date_is_clamped_to_first_seen(tmp_path, reg, monkeypatch):
    future = dict(S2_PAPER, publicationDate="2027-01-01")
    _patch(monkeypatch, s2_papers=[future])
    ing.ingest(None, reg, ["microcontroller"], tmp_path, NOW)
    assert load_all(tmp_path)["doi-10.1109-iotj.2026.1"]["date"] == "2026-12-06"


def test_windows_cover_announcement_and_indexing_lag(tmp_path, reg, monkeypatch):
    seen = {}
    monkeypatch.setattr(ing.arxiv, "recent", lambda c, cats, days, now=None, **kw: seen.setdefault("arxiv_days", days) and [])
    monkeypatch.setattr(ing.semanticscholar, "recent", lambda c, q, since, **kw: seen.setdefault("s2_since", since) and [])
    ing.ingest(None, reg, ["microcontroller"], tmp_path, NOW)
    assert seen["arxiv_days"] >= 7
    assert seen["s2_since"] <= "2026-10-22"  # at least 45 days back


def test_ingest_records_coverage_start(tmp_path, reg, monkeypatch):
    _patch(monkeypatch)
    ing.ingest(None, reg, ["microcontroller"], tmp_path, NOW, days=7)
    import json
    assert json.loads((tmp_path.parent / "coverage.json").read_text())["start"] == "2026-11-29"
