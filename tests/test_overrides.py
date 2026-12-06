import copy

from pipeline.overrides import effective
from test_store import item

TAGS = {"in_scope": True, "execution_level": "measured-on-device",
        "platforms": [{"name": "GAP9", "entity_id": "gap9", "role": "deployed-on", "evidence": "on GAP9"},
                      {"name": "Cortex-M4", "entity_id": None, "role": "deployed-on", "evidence": "M4"}],
        "applications": [], "precision": ["int8"], "toolchains": [], "method_families": [], "training_on_device": False,
        "measurements": {"power": True, "energy": False, "latency": True, "memory": False}, "news_type": None,
        "companies": []}


def tagged():
    it = item()
    it["tags"] = copy.deepcopy(TAGS)
    return it


def test_no_override_is_machine(reg):
    eff, warnings = effective(tagged(), None, reg)
    assert eff["review"] == "machine" and warnings == []


def test_checked_marks_review(reg):
    eff, _ = effective(tagged(), {"item_id": "arxiv-2612.00001", "reviewer": "r", "checked": True}, reg)
    assert eff["review"] == "checked"


def test_remove_and_add_platform(reg):
    ov = {"item_id": "x", "reviewer": "r", "checked": True,
          "remove_platforms": [{"name": "Cortex-M4", "role": "deployed-on"}],
          "add_platforms": [{"entity_id": "max78000", "role": "compared-against"}]}
    eff, _ = effective(tagged(), ov, reg)
    pairs = {(p["entity_id"], p["role"]) for p in eff["tags"]["platforms"]}
    assert pairs == {("gap9", "deployed-on"), ("max78000", "compared-against")}


def test_out_of_scope_override(reg):
    eff, _ = effective(tagged(), {"item_id": "x", "reviewer": "r", "checked": True, "out_of_scope": True}, reg)
    assert eff["tags"]["in_scope"] is False


def test_set_replaces_field(reg):
    eff, _ = effective(tagged(), {"item_id": "x", "reviewer": "r", "set": {"precision": ["int4-or-mixed"]}}, reg)
    assert eff["tags"]["precision"] == ["int4-or-mixed"] and eff["review"] == "machine"


def test_override_survives_retag(reg):
    ov = {"item_id": "x", "reviewer": "r", "checked": True, "remove_platforms": [{"entity_id": "gap9", "role": "deployed-on"}]}
    retagged = tagged()
    retagged["tags"]["platforms"].reverse()
    a, _ = effective(tagged(), ov, reg)
    b, _ = effective(retagged, ov, reg)
    key = lambda e: sorted((p["entity_id"] or p["name"], p["role"]) for p in e["tags"]["platforms"])
    assert key(a) == key(b)


def test_unknown_entity_warns_not_drops(reg):
    ov = {"item_id": "x", "reviewer": "r", "add_platforms": [{"entity_id": "quasar-9", "role": "deployed-on"}]}
    eff, warnings = effective(tagged(), ov, reg)
    assert any(p["entity_id"] == "quasar-9" for p in eff["tags"]["platforms"]) and "quasar-9" in warnings[0]


def test_untagged_item_with_override(reg):
    eff, _ = effective(item(), {"item_id": "x", "reviewer": "r", "out_of_scope": True, "checked": True}, reg)
    assert eff["tags"]["in_scope"] is False and eff["review"] == "checked"


def test_removal_matches_unresolved_retag_by_name(reg):
    ov = {"item_id": "x", "reviewer": "r", "remove_platforms": [{"entity_id": "gap9", "role": "deployed-on"}]}
    it = tagged()
    it["tags"]["platforms"][0].update(name="GAP 9 module", entity_id=None)
    eff, _ = effective(it, ov, reg)
    assert all(p["name"] != "GAP 9 module" for p in eff["tags"]["platforms"])
