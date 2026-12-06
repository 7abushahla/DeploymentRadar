import copy

import pytest

from pipeline.schemas import SchemaError, validate

VALID_OUTPUT = {
    "in_scope": True,
    "execution_level": "measured-on-device",
    "platforms": [
        {"name": "MAX78000", "role": "deployed-on", "evidence": "deployed on the MAX78000"},
        {"name": "Cortex-M4F", "role": "compared-against", "evidence": "the Cortex-M4F baseline"},
    ],
    "applications": [{"name": "keyword spotting", "evidence": "keyword spotting"}],
    "precision": ["int8"],
    "toolchains": [{"name": "ai8x", "evidence": "ai8x-training"}],
    "method_families": ["qat"],
    "training_on_device": False,
    "measurements": {"power": True, "energy": True, "latency": True, "memory": False},
    "news_type": None,
    "companies": [],
}

VALID_ITEM = {
    "id": "doi-10.1000-xyz",
    "kind": "paper",
    "title": "Keyword spotting on the MAX78000",
    "authors": ["A. Author"],
    "date": "2024-05-01",
    "url": "https://doi.org/10.1000/xyz",
    "ids": {"doi": "10.1000/xyz", "arxiv": None, "openalex": "W1"},
    "institutions": [{"name": "Some University", "ror": None, "country": "AE", "lat": None, "lon": None}],
    "abstract": "We deploy ...",
    "abstract_source": "openalex",
    "low_confidence": False,
}


def test_valid_tagger_output_passes():
    validate("tagger_output", VALID_OUTPUT)


def test_platform_without_evidence_fails():
    bad = copy.deepcopy(VALID_OUTPUT)
    bad["platforms"][0]["evidence"] = ""
    with pytest.raises(SchemaError):
        validate("tagger_output", bad)


def test_unknown_role_fails():
    bad = copy.deepcopy(VALID_OUTPUT)
    bad["platforms"][0]["role"] = "used"
    with pytest.raises(SchemaError):
        validate("tagger_output", bad)


def test_extra_field_fails():
    bad = copy.deepcopy(VALID_OUTPUT)
    bad["confidence"] = 0.9
    with pytest.raises(SchemaError):
        validate("tagger_output", bad)


def test_item_with_tags_passes():
    item = copy.deepcopy(VALID_ITEM)
    tags = copy.deepcopy(VALID_OUTPUT)
    tags["platforms"][0]["entity_id"] = "max78000"
    tags["platforms"][1]["entity_id"] = None
    item["tags"] = tags
    item["provenance"] = {
        "tagger_version": "0.1.0",
        "prompt_version": "1",
        "model": "claude-sonnet-5-5",
        "input_mode": "abstract",
        "tagged_at": "2026-12-06T00:00:00Z",
    }
    validate("item", item)


def test_platform_entity_requires_class():
    entity = {"id": "max78000", "name": "MAX78000", "type": "platform", "aliases": [], "parent": None, "vendor": "adi"}
    with pytest.raises(SchemaError):
        validate("entity", entity)
    entity["class"] = "mcu-npu"
    validate("entity", entity)
