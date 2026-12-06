import pytest

from conftest import PLATFORMS, write_registry
from pipeline.entities import Registry, load_candidates
from pipeline.text import normalize


def test_resolve_spelling_variants(reg):
    for s in ["MAX78000", "max 78000", "MAX78000 EVKIT", "max78000-evkit"]:
        assert reg.resolve(s) == "max78000", s


def test_resolve_compact_digits():
    assert normalize("MAX 78000").replace(" ", "") == normalize("MAX78000").replace(" ", "")


def test_resolve_by_type(reg):
    assert reg.resolve("ai8x-training", type="toolchain") == "ai8x"
    assert reg.resolve("ai8x-training", type="platform") is None


def test_family_ancestors(reg):
    assert reg.ancestors("stm32n6") == ["stm32"]
    assert reg.ancestors("stm32") == []


def test_unknown_name_is_none(reg):
    assert reg.resolve("Quasar-9 NPU") is None


def test_duplicate_alias_rejected(tmp_path):
    clash = PLATFORMS + [{"id": "gap9-evk", "name": "GAP9 EVK", "type": "platform", "aliases": ["gap9"],
                          "parent": None, "vendor": "greenwaves", "class": "mcu-npu"}]
    with pytest.raises(ValueError, match="gap9"):
        Registry.load(write_registry(tmp_path / "e", platforms=clash))


def test_duplicate_id_rejected(tmp_path):
    with pytest.raises(ValueError, match="max78000"):
        Registry.load(write_registry(tmp_path / "e", platforms=PLATFORMS + [PLATFORMS[0]]))


def test_invalid_entity_rejected(tmp_path):
    bad = [dict(PLATFORMS[0], **{"class": None})]
    with pytest.raises(ValueError):
        Registry.load(write_registry(tmp_path / "e", platforms=bad))


def test_candidate_merges_item_ids(tmp_path):
    d = write_registry(tmp_path / "e")
    reg = Registry.load(d)
    reg.add_candidate("Quasar-9", "a")
    reg.add_candidate("quasar 9", "b")
    reg.add_candidate("Quasar-9", "a")
    assert load_candidates(d) == [{"name": "Quasar-9", "normalized": "quasar 9", "items": ["a", "b"]}]


def test_resolve_finds_alias_inside_longer_name(reg):
    assert reg.resolve("Greenwaves GAP9 processor") == "gap9"
    assert reg.resolve("Intel Loihi 2 chip") == "loihi-2"
    assert reg.resolve("STM32N657 discovery kit") == "stm32n6"


def test_resolve_inside_is_none_when_ambiguous(reg):
    assert reg.resolve("GAP9 and MAX78000 boards") is None


def test_evk_suffix_is_dropped(reg):
    assert reg.resolve("GAP9 EVK") == "gap9"


def test_match_aliases_resolve_but_never_reach_the_filter(tmp_path):
    from conftest import PLATFORMS, write_registry
    from pipeline.filter import passes
    odin = {"id": "odin-asic", "name": "ODIN ASIC", "type": "platform", "aliases": [], "match_aliases": ["ODIN"],
            "parent": None, "vendor": None, "class": "neuromorphic"}
    reg = Registry.load(write_registry(tmp_path / "e", platforms=PLATFORMS + [odin]))
    assert reg.resolve("ODIN") == "odin-asic"
    assert not passes("Odin, the Norse god", reg, []).passed
