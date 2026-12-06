import pytest

from pipeline.eval.score import score


def _exp(platforms=(), apps=None, precision=None, toolchains=None, in_scope=True, level="measured-on-device"):
    return {"in_scope": in_scope, "execution_level": level,
            "platforms": [{"name": n, "entity_id": e, "role": r} for n, e, r in platforms],
            "applications": None if apps is None else [{"name": a, "entity_id": a} for a in apps],
            "precision": precision,
            "toolchains": None if toolchains is None else [{"name": t, "entity_id": t} for t in toolchains]}


def _gold(item_id, **kw):
    return {"item": {"id": item_id}, "expected": _exp(**kw), "label_status": "checked", "label_source": "quant-survey"}


def _pred(item_id, platforms=(), apps=(), precision=(), toolchains=(), in_scope=True, level="measured-on-device",
          status="tagged"):
    tags = None if status != "tagged" else {
        "in_scope": in_scope, "execution_level": level,
        "platforms": [{"name": n, "entity_id": e, "role": r, "evidence": "x"} for n, e, r in platforms],
        "applications": [{"name": a, "entity_id": a, "evidence": "x"} for a in apps],
        "precision": list(precision),
        "toolchains": [{"name": t, "entity_id": t, "evidence": "x"} for t in toolchains]}
    return {"item_id": item_id, "status": status, "tags": tags}


def test_platform_role_pairs_must_match_role(reg):
    s = score([_pred("a", platforms=[("MAX78000", "max78000", "compared-against")])],
              [_gold("a", platforms=[("MAX78000", "max78000", "deployed-on")])], reg)
    assert s["platform_role"]["tp"] == 0 and s["platform_role"]["fp"] == 1 and s["platform_role"]["fn"] == 1


def test_part_matches_family_only_gold(reg):
    s = score([_pred("a", platforms=[("STM32N6", "stm32n6", "deployed-on")])],
              [_gold("a", platforms=[("STM32", "stm32", "deployed-on")])], reg)
    assert s["platform_role"]["tp"] == 1 and s["platform_role"]["f1"] == 1.0


def test_family_does_not_match_part_gold(reg):
    s = score([_pred("a", platforms=[("STM32", "stm32", "deployed-on")])],
              [_gold("a", platforms=[("STM32N6", "stm32n6", "deployed-on")])], reg)
    assert s["platform_role"]["tp"] == 0


def test_unresolved_names_match_by_normalized_name(reg):
    s = score([_pred("a", platforms=[("Quasar 9", None, "deployed-on")])],
              [_gold("a", platforms=[("quasar-9", None, "deployed-on")])], reg)
    assert s["platform_role"]["tp"] == 1


def test_mentions_are_not_scored(reg):
    s = score([_pred("a", platforms=[("GAP9", "gap9", "mentioned")])], [_gold("a")], reg)
    assert s["platform_role"]["fp"] == 0


def test_unlabeled_field_is_skipped(reg):
    s = score([_pred("a", apps=["kws"])], [_gold("a", apps=None)], reg)
    assert s["application"]["n"] == 0


def test_in_scope_precision_recall(reg):
    golds = [_gold("a"), _gold("b", in_scope=False), _gold("c")]
    preds = [_pred("a"), _pred("b", in_scope=True), _pred("c", in_scope=False)]
    s = score(preds, golds, reg)["in_scope"]
    assert (s["tp"], s["fp"], s["fn"]) == (1, 1, 1)
    assert s["p"] == pytest.approx(0.5) and s["r"] == pytest.approx(0.5)


def test_untagged_counts_as_empty_prediction(reg):
    s = score([_pred("a", status="untagged")], [_gold("a", platforms=[("GAP9", "gap9", "deployed-on")])], reg)
    assert s["platform_role"]["fn"] == 1 and s["untagged"] == 1


def test_execution_level_accuracy_over_in_scope_gold(reg):
    golds = [_gold("a", level="measured-on-device"), _gold("b", level="vendor-simulator"), _gold("c", in_scope=False)]
    preds = [_pred("a"), _pred("b", level="measured-on-device"), _pred("c", level="none")]
    assert score(preds, golds, reg)["execution_level_accuracy"] == pytest.approx(0.5)


def test_items_missing_from_predictions_are_excluded(reg):
    s = score([], [_gold("a", platforms=[("GAP9", "gap9", "deployed-on")])], reg)
    assert s["items"] == 0 and s["platform_role"]["fn"] == 0


def test_deployed_on_field_ignores_baselines(reg):
    s = score([_pred("a", platforms=[("GAP9", "gap9", "deployed-on"), ("Loihi 2", "loihi-2", "compared-against")])],
              [_gold("a", platforms=[("GAP9", "gap9", "deployed-on")])], reg)
    assert s["deployed_on"]["f1"] == 1.0 and s["platform_role"]["fp"] == 1


def test_unresolved_applications_compare_as_other(reg):
    golds = [{"item": {"id": "a"}, "expected": {"in_scope": True, "execution_level": "measured-on-device", "platforms": [],
              "applications": [{"name": "wireless symbol detection", "entity_id": None}], "precision": None, "toolchains": None}}]
    preds = [{"item_id": "a", "status": "tagged", "tags": {"in_scope": True, "execution_level": "measured-on-device",
              "platforms": [], "applications": [{"name": "wireless communication symbol detection", "entity_id": None,
              "evidence": "x"}], "precision": [], "toolchains": []}}]
    assert score(preds, golds, reg)["application"]["tp"] == 1
