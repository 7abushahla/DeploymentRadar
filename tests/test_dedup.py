from pipeline.dedup import add_or_merge, match_key, merge
from test_store import item


def published(**over):
    base = item(i="doi-10.1109-x.2027.1", date="2027-01-15", title="Keyword spotting on GAP9.", url="https://doi.org/10.1109/X.2027.1",
                ids={"doi": "10.1109/X.2027.1", "arxiv": None, "openalex": None}, abstract_source="semanticscholar")
    base.update(over)
    return base


def test_match_keys_order():
    keys = match_key(published())
    assert keys[0] == "doi:10.1109/x.2027.1" and keys[-1] == "title:keyword spotting on gap9|rossi"


def test_preprint_and_published_merge_by_title_and_author():
    pre = item()
    pre["tags"] = {"in_scope": True}
    index = {pre["id"]: pre}
    merged, is_new = add_or_merge(index, published())
    assert not is_new and len(index) == 1
    assert merged["id"] == "arxiv-2612.00001" and merged["ids"]["doi"] == "10.1109/X.2027.1"
    assert merged["tags"] == {"in_scope": True} and merged["date"] == "2026-12-01"


def test_doi_match_beats_title():
    a = published(title="Completely different title")
    index = {a["id"]: a}
    _, is_new = add_or_merge(index, published())
    assert not is_new


def test_different_first_author_does_not_merge():
    index = {"arxiv-2612.00001": item()}
    _, is_new = add_or_merge(index, published(ids={"doi": None, "arxiv": None, "openalex": None}, authors=["Ana Silva"]))
    assert is_new and len(index) == 2


def test_merge_fills_missing_abstract():
    pre = item(abstract=None, abstract_source="none", low_confidence=True)
    m = merge(pre, published(abstract="Published abstract."))
    assert m["abstract"] == "Published abstract." and m["abstract_source"] == "semanticscholar" and not m["low_confidence"]
