import json
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest

from pipeline import http
from pipeline.schemas import validate
from pipeline.sources import abstracts, arxiv, crossref, openalex, semanticscholar

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    monkeypatch.setattr(http.time, "sleep", lambda s: None)
    http._last_call.clear()


def router(routes: dict[str, str | int], seen: list | None = None):
    """Map a URL substring to a fixture path (relative to fixtures/) or an HTTP status."""
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if seen is not None:
            seen.append(url)
        for key, target in routes.items():
            if key in url:
                if isinstance(target, int):
                    return httpx.Response(target)
                body = (FIX / target).read_bytes()
                return httpx.Response(200, content=body)
        return httpx.Response(404)
    return http.make_client(transport=httpx.MockTransport(handler))


def test_count_by_year_parses_groups_and_fills_zeros():
    c = router({"group_by=publication_year": "openalex/group_by_year.json"})
    counts = openalex.count_by_year(c, "microcontroller neural network", range(2022, 2026))
    assert counts == {2022: 0, 2023: 7276, 2024: 7820, 2025: 10975}


def test_api_key_sent_when_set(monkeypatch):
    monkeypatch.setenv("OPENALEX_API_KEY", "k123")
    seen = []
    c = router({"group_by=publication_year": "openalex/group_by_year.json"}, seen)
    openalex.count_by_year(c, "x", range(2023, 2026))
    assert "api_key=k123" in seen[0]


def test_search_follows_cursor():
    seen = []
    c = router({"cursor=CURSOR2": "openalex/page2.json", "MAX78000": "openalex/page1.json"}, seen)
    works = list(openalex.search(c, "MAX78000", "2024-01-01", "2026-12-31"))
    assert [w["title"] for w in works] == ["TinyML Acceleration with MAX78000",
                                           "Embedded Artificial Intelligence for IoT Applications Using the MAX78000"]
    assert len(seen) == 2


def test_search_respects_max_items():
    c = router({"cursor=CURSOR2": "openalex/page2.json", "MAX78000": "openalex/page1.json"})
    assert len(list(openalex.search(c, "MAX78000", "2024-01-01", "2026-12-31", max_items=1))) == 1


def test_to_item_is_schema_valid_and_has_institutions():
    work = json.loads((FIX / "openalex/page1.json").read_text())["results"][0]
    item = openalex.to_item(work)
    validate("item", item)
    assert item["id"] == "doi-10.1007-978-3-031-71518-1-57"
    assert item["ids"]["doi"] == "10.1007/978-3-031-71518-1_57"
    assert item["abstract"] == "We deploy a CNN on MAX78000."
    assert item["abstract_source"] == "openalex"
    assert any(i["name"] == "University of Genoa" and i["country"] == "IT" for i in item["institutions"])
    assert item["venue"] == "Lecture notes in electrical engineering"


def test_to_item_arxiv_doi_gives_arxiv_id_and_no_abstract():
    work = json.loads((FIX / "openalex/work_arxiv_no_abstract.json").read_text())
    item = openalex.to_item(work)
    validate("item", item)
    assert item["id"] == "arxiv-2612.00001"
    assert item["ids"]["arxiv"] == "2612.00001"
    assert item["abstract"] is None and item["abstract_source"] == "none"
    assert openalex.arxiv_only(work)


def test_work_by_doi_404_is_none():
    assert openalex.work_by_doi(router({}), "10.1000/missing") is None


def test_arxiv_recent_parses_atom():
    c = router({"export.arxiv.org/api/query": "arxiv/query.xml"})
    items = arxiv.recent(c, ["cs.AR"], days=30, now=datetime(2026, 12, 6, tzinfo=timezone.utc))
    assert len(items) == 2
    first = items[0]
    validate("item", first)
    assert first["id"] == "arxiv-2612.06132"
    assert first["ids"]["arxiv"] == "2612.06132"
    assert first["abstract_source"] == "arxiv" and first["abstract"].startswith("GPUs have emerged")


def test_arxiv_recent_drops_old_entries():
    c = router({"export.arxiv.org/api/query": "arxiv/query.xml"})
    assert arxiv.recent(c, ["cs.AR"], days=1, now=datetime(2027, 1, 30, tzinfo=timezone.utc)) == []


def test_fulltext_strips_markup():
    c = router({"arxiv.org/html/2612.00001": "arxiv/html_page.html"})
    text = arxiv.fulltext(c, "2612.00001")
    assert "We deploy the model on the GAP9 evaluation kit and measure 1.2 mW." in text
    assert "var a" not in text and "Menu" not in text


def test_fulltext_404_is_none():
    assert arxiv.fulltext(router({}), "2612.99999") is None


def test_crossref_abstract_strips_jats():
    c = router({"api.crossref.org/works/10.1000/test.1": "crossref/work.json"})
    assert crossref.abstract(c, "10.1000/test.1") == "We quantize a CNN to 4 bits and run it on a GAP9 MCU."


def test_semanticscholar_null_abstract_is_none():
    c = router({"DOI:10.1000/test.2": "s2/paper_null.json"})
    assert semanticscholar.abstract(c, "10.1000/test.2") is None


def _bare_item(doi="10.1000/test.1", abstract=None):
    return {"id": "doi-x", "kind": "paper", "title": "T", "authors": [], "date": "2024-01-01", "url": None,
            "ids": {"doi": doi, "arxiv": None, "openalex": None}, "institutions": [], "abstract": abstract,
            "abstract_source": "openalex" if abstract else "none", "low_confidence": False}


def test_fill_prefers_openalex():
    seen = []
    item = abstracts.fill(_bare_item(abstract="Already here."), router({}, seen))
    assert item["abstract"] == "Already here." and item["abstract_source"] == "openalex" and seen == []


def test_fill_falls_back_to_crossref():
    c = router({"api.crossref.org/works/10.1000/test.1": "crossref/work.json"})
    item = abstracts.fill(_bare_item(), c)
    assert item["abstract_source"] == "crossref" and not item["low_confidence"]


def test_fill_falls_back_to_semanticscholar():
    c = router({"api.crossref.org/works/10.1000/test.2": "crossref/work_no_abstract.json",
                "DOI:10.1000/test.2": "s2/paper.json"})
    item = abstracts.fill(_bare_item(doi="10.1000/test.2"), c)
    assert item["abstract_source"] == "semanticscholar"
    assert item["abstract"].startswith("A spiking network")


def test_fill_marks_low_confidence_when_all_missing():
    item = abstracts.fill(_bare_item(doi="10.1000/none"), router({}))
    assert item["abstract"] is None and item["abstract_source"] == "none" and item["low_confidence"]


def test_search_uses_title_and_abstract_filter():
    seen = []
    c = router({"cursor=CURSOR2": "openalex/page2.json", "MAX78000": "openalex/page1.json"}, seen)
    list(openalex.search(c, "MAX78000", "2024-01-01", "2026-12-31"))
    assert "title_and_abstract.search" in seen[0] and "&search=" not in seen[0]


def test_arxiv_count_reads_total_results():
    seen = []
    c = router({"export.arxiv.org/api/query": "arxiv/query.xml"}, seen)
    assert arxiv.count(c, 'abs:microcontroller', 2024) == 9884
    assert "submittedDate" in seen[0]


def test_semanticscholar_sends_key(monkeypatch):
    monkeypatch.setenv("S2_API_KEY", "s2k")
    seen_headers = []

    def handler(request):
        seen_headers.append(request.headers.get("x-api-key"))
        return httpx.Response(200, content=(FIX / "s2/paper.json").read_bytes())

    c = http.make_client(transport=httpx.MockTransport(handler))
    semanticscholar.abstract(c, "10.1000/x")
    assert seen_headers == ["s2k"]


def test_arxiv_count_asks_for_one_result():
    seen = []
    c = router({"export.arxiv.org/api/query": "arxiv/query.xml"}, seen)
    arxiv.count(c, "abs:mcu", 2024)
    assert "max_results=1" in seen[0]


def test_semanticscholar_count_reads_total():
    seen = []
    c = router({"paper/search/bulk": "s2/bulk.json"}, seen)
    assert semanticscholar.count(c, '"neural network" + microcontroller', 2024) == 4321
    assert "year=2024" in seen[0]


def test_s2_recent_follows_token():
    seen = []
    c = router({"token=T2": "s2/bulk_recent_2.json", "paper/search/bulk": "s2/bulk_recent_1.json"}, seen)
    papers = semanticscholar.recent(c, "q", since="2026-12-01")
    assert [p["paperId"] for p in papers] == ["p1", "p2"] and "publicationDateOrYear=2026-12-01%3A" in seen[0]


def test_s2_to_item_maps_ids_and_abstract():
    p = json.loads((FIX / "s2/bulk_recent_1.json").read_text())["data"][0]
    item = semanticscholar.to_item(p)
    validate("item", item)
    assert item["id"] == "doi-10.1109-iotj.2026.1" and item["ids"]["doi"] == "10.1109/IOTJ.2026.1"
    assert item["abstract_source"] == "semanticscholar" and item["venue"] == "IEEE Internet of Things Journal"


def test_s2_to_item_without_abstract_or_date():
    p = json.loads((FIX / "s2/bulk_recent_2.json").read_text())["data"][0]
    item = semanticscholar.to_item(p)
    validate("item", item)
    assert item["id"] == "arxiv-2612.01234" and item["abstract"] is None and item["abstract_source"] == "none"
    assert item["date"] == "2026-01-01" and item["venue"] is None


def test_s2_item_without_doi_or_arxiv_gets_s2_id():
    item = semanticscholar.to_item({"paperId": "abc123", "title": "T", "externalIds": {"CorpusId": 5}, "authors": []})
    assert item["id"] == "s2-abc123"
