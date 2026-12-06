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
    assert ov["item_id"] == "arxiv-2612.00001" and ov["checked"] is True and ov["out_of_scope"] is False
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
