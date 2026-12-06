from pathlib import Path

import yaml

from pipeline.corrections import apply_issue, parse_issue
from pipeline.overrides import effective
from test_overrides import tagged

BODY = (Path(__file__).parent / "fixtures" / "issues" / "correction_body.md").read_text()


def _event(login="7abushahla", body=BODY):
    return {"issue": {"number": 12, "user": {"login": login}, "body": body}}


def test_parse_issue_form_body(reg):
    ov = parse_issue(BODY, reg)
    assert ov["item_id"] == "arxiv-2612.00001" and ov["checked"] is True and ov["scope"] is None
    assert ov["remove_platforms"] == [{"name": "Cortex-M4", "entity_id": None, "role": "deployed-on"}]
    assert {"entity_id": "max78000", "role": "compared-against"} in [{k: a[k] for k in ("entity_id", "role")} for a in ov["add_platforms"]]
    assert "core inside" in ov["note"]


def test_no_response_fields_are_empty(reg):
    body = BODY.replace("Cortex-M4, deployed-on", "_No response_").replace("max78000, compared-against\nQuasar-9, deployed-on", "_No response_")
    ov = parse_issue(body, reg)
    assert ov["remove_platforms"] == [] and ov["add_platforms"] == []


def test_non_reviewer_rejected(tmp_path, reg):
    assert apply_issue(_event(login="stranger"), ["7abushahla"], tmp_path, reg) is None
    assert list(tmp_path.glob("*.yaml")) == []


def test_written_override_validates_through_effective(tmp_path, reg):
    path = apply_issue(_event(), ["7abushahla"], tmp_path, reg)
    ov = yaml.safe_load(path.read_text())
    assert ov["reviewer"] == "7abushahla" and ov["issue"] == 12
    eff, warnings = effective(tagged(), ov, reg)
    pairs = {(p["entity_id"] or p["name"], p["role"]) for p in eff["tags"]["platforms"]}
    assert ("max78000", "compared-against") in pairs and ("Cortex-M4", "deployed-on") not in pairs
    assert eff["review"] == "checked"


def test_second_correction_merges(tmp_path, reg):
    apply_issue(_event(), ["7abushahla"], tmp_path, reg)
    body2 = BODY.replace("Cortex-M4, deployed-on", "GAP9, deployed-on").replace("max78000, compared-against\nQuasar-9, deployed-on", "_No response_")
    path = apply_issue(_event(body=body2), ["7abushahla"], tmp_path, reg)
    ov = yaml.safe_load(path.read_text())
    assert len(ov["remove_platforms"]) == 2 and len(ov["add_platforms"]) == 2


def test_unknown_or_unsafe_item_id_rejected(tmp_path, reg):
    for bad in ("../escaped", "arxiv-9999.99999"):
        body = BODY.replace("arxiv-2612.00001", bad)
        assert apply_issue(_event(body=body), ["7abushahla"], tmp_path / "ovr", reg, known_ids={"arxiv-2612.00001"}) is None
    assert not (tmp_path / "ovr").exists() and not (tmp_path / "escaped.yaml").exists()


def test_second_issue_keeps_set_and_checked(tmp_path, reg):
    (tmp_path / "arxiv-2612.00001.yaml").write_text(yaml.safe_dump(
        {"item_id": "arxiv-2612.00001", "reviewer": "r", "checked": True, "set": {"precision": ["int8"]}}))
    body = BODY.replace("### Mark as checked\n\nYes", "### Mark as checked\n\nUnchanged")
    ov = yaml.safe_load(apply_issue(_event(body=body), ["7abushahla"], tmp_path, reg).read_text())
    assert ov["set"] == {"precision": ["int8"]} and ov["checked"] is True


def test_later_removal_undoes_earlier_addition(tmp_path, reg):
    apply_issue(_event(), ["7abushahla"], tmp_path, reg)
    body = BODY.replace("Cortex-M4, deployed-on", "max78000, compared-against").replace(
        "max78000, compared-against\nQuasar-9, deployed-on", "_No response_")
    ov = yaml.safe_load(apply_issue(_event(body=body), ["7abushahla"], tmp_path, reg).read_text())
    eff, _ = effective(tagged(), ov, reg)
    assert ("max78000", "compared-against") not in {(p["entity_id"], p["role"]) for p in eff["tags"]["platforms"]}


def test_scope_and_level_can_be_set(tmp_path, reg):
    body = BODY.replace("### Scope\n\nUnchanged", "### Scope\n\nIn scope").replace(
        "### Execution level\n\nUnchanged", "### Execution level\n\nran-on-device-unmeasured")
    ov = yaml.safe_load(apply_issue(_event(body=body), ["7abushahla"], tmp_path, reg).read_text())
    it = tagged(); it["tags"]["in_scope"] = False
    eff, _ = effective(it, ov, reg)
    assert eff["tags"]["in_scope"] is True and eff["tags"]["execution_level"] == "ran-on-device-unmeasured"
