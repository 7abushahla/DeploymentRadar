import pytest

from pipeline.schemas import SchemaError
from pipeline.store import item_path, load_all, save


def item(i="arxiv-2612.00001", date="2026-12-01", **over):
    base = {"id": i, "kind": "paper", "title": "Keyword Spotting on GAP9", "authors": ["Marco Rossi"], "date": date,
            "url": None, "ids": {"doi": None, "arxiv": "2612.00001", "openalex": None}, "institutions": [],
            "abstract": "We deploy.", "abstract_source": "arxiv", "low_confidence": False}
    base.update(over)
    return base


def test_item_path_by_year(tmp_path):
    assert item_path(tmp_path, item()) == tmp_path / "2026" / "arxiv-2612.00001.json"


def test_roundtrip(tmp_path):
    save(tmp_path, item())
    assert load_all(tmp_path)["arxiv-2612.00001"]["title"] == "Keyword Spotting on GAP9"


def test_save_validates(tmp_path):
    with pytest.raises(SchemaError):
        save(tmp_path, item(kind="tweet"))
