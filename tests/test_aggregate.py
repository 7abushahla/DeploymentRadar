from datetime import date

import pytest

from pipeline.aggregate import aggregate

TODAY = date(2026, 12, 6)


def paper(i, d, platforms=(), level="measured-on-device", in_scope=True, apps=(), precision=(), tools=()):
    return {"id": i, "kind": "paper", "title": f"Paper {i}", "authors": [], "date": d, "url": None,
            "ids": {"doi": None, "arxiv": None, "openalex": None}, "institutions": [], "abstract": "x",
            "abstract_source": "arxiv", "low_confidence": False,
            "tags": {"in_scope": in_scope, "execution_level": level,
                     "platforms": [{"name": e, "entity_id": e, "role": r, "evidence": "x"} for e, r in platforms],
                     "applications": [{"name": a, "entity_id": a, "evidence": "x"} for a in apps],
                     "precision": list(precision), "toolchains": [{"name": t, "entity_id": t, "evidence": "x"} for t in tools],
                     "method_families": [], "training_on_device": False,
                     "measurements": {"power": False, "energy": False, "latency": False, "memory": False},
                     "news_type": None, "companies": []},
            "provenance": {"tagger_version": "0.1.0", "prompt_version": "1", "model": "m", "input_mode": "abstract",
                           "tagged_at": "2026-12-06T00:00:00Z"}}


ITEMS = {p["id"]: p for p in [
    paper("a", "2026-11-01", [("gap9", "deployed-on")], apps=["kws"], precision=["int8"], tools=["ai8x"]),
    paper("b", "2026-10-01", [("stm32n6", "deployed-on")], apps=["kws"], precision=["int8"]),
    paper("c", "2026-09-01", [("loihi-2", "deployed-on")], precision=["spiking"]),
    paper("d", "2026-08-01", [("loihi-2", "deployed-on")], level="vendor-simulator"),
    paper("e", "2026-07-01", [("gap9", "deployed-on")], in_scope=False),
    paper("f", "2026-06-01", [("max78000", "compared-against"), ("gap9", "deployed-on")]),
    paper("g", "2025-06-01", [("max78000", "deployed-on")]),
    paper("h", "2025-05-01", [("gap9", "deployed-on")]),
]}


def test_share_denominator_excludes_simulator_and_out_of_scope(reg):
    agg = aggregate(ITEMS, {}, reg, TODAY)
    assert agg["per_year_class"]["population"]["2026"] == 4  # a, b, c, f


def test_part_rolls_up_into_family(reg):
    rows = {r["entity_id"]: r for r in aggregate(ITEMS, {}, reg, TODAY)["leaderboard"]["rows"]}
    assert rows["stm32n6"]["count"] == 1 and rows["stm32"]["count"] == 1 and rows["stm32"]["family"] is True


def test_compared_against_not_counted(reg):
    rows = {r["entity_id"]: r for r in aggregate(ITEMS, {}, reg, TODAY)["leaderboard"]["rows"]}
    assert "max78000" not in rows  # only deployed-on in the last 12 months: g is older than 12 months


def test_leaderboard_share_and_delta_in_points(reg):
    rows = {r["entity_id"]: r for r in aggregate(ITEMS, {}, reg, TODAY)["leaderboard"]["rows"]}
    assert rows["gap9"]["share"] == pytest.approx(2 / 4)      # a, f over a, b, c, f
    assert rows["gap9"]["prev_share"] == pytest.approx(1 / 2)  # h over g, h
    assert rows["gap9"]["delta_pts"] == pytest.approx(0.0)


def test_override_changes_counts(reg):
    ov = {"a": {"item_id": "a", "reviewer": "r", "checked": True, "out_of_scope": True}}
    agg = aggregate(ITEMS, ov, reg, TODAY)
    assert agg["per_year_class"]["population"]["2026"] == 3


def test_empty_window_gives_null_share(reg):
    agg = aggregate({"g": ITEMS["g"]}, {}, reg, TODAY)
    assert agg["leaderboard"]["population"] == 0 and agg["leaderboard"]["rows"] == []
    assert agg["toolchains"]["rows"] == [] and agg["toolchains"]["population"] == 0


def test_heatmap_and_precision(reg):
    agg = aggregate(ITEMS, {}, reg, TODAY)
    assert agg["heatmap"]["counts"]["kws"]["mcu-npu"] == 2
    assert agg["precision_by_year"]["shares"]["2026"]["int8"] == pytest.approx(2 / 4)


def test_feed_index_lists_every_item_with_review(reg):
    agg = aggregate(ITEMS, {}, reg, TODAY)
    assert len(agg["feed_all"]["items"]) == 8 and agg["feed_all"]["items"][0]["review"] == "machine"
    assert {i["id"] for i in agg["feed_index"]["items"]} == {"a", "b", "c", "d", "f", "g", "h"}  # in scope only


def test_neuromorphic_variant_restricts_population(reg):
    agg = aggregate(ITEMS, {}, reg, TODAY, group="neuromorphic")
    assert agg["per_year_class"]["population"]["2026"] == 1  # c only (d is simulator)
    assert {r["entity_id"] for r in agg["leaderboard"]["rows"]} == {"loihi-2"}


def test_conventional_variant(reg):
    agg = aggregate(ITEMS, {}, reg, TODAY, group="conventional")
    assert agg["per_year_class"]["population"]["2026"] == 3  # a, b, f


def test_window_three_years(reg):
    agg = aggregate(ITEMS, {}, reg, TODAY, window_days=3 * 365)
    rows = {r["entity_id"]: r for r in agg["leaderboard"]["rows"]}
    assert rows["max78000"]["count"] == 1 and agg["leaderboard"]["population"] == 6


def test_entities_listing(reg):
    ents = aggregate(ITEMS, {}, reg, TODAY)["entities"]
    assert ents["stm32n6"] == {"name": "STM32N6", "class": "mcu-npu", "parent": "stm32", "type": "platform"}


def test_new_platforms_count_only_registry_entities(reg):
    items = {"x": paper("x", "2026-11-20", [("gap9", "deployed-on")]), "y": paper("y", "2026-11-21")}
    items["y"]["tags"]["platforms"] = [{"name": "FPGA", "entity_id": None, "role": "deployed-on", "evidence": "x"}]
    kpi = aggregate(items, {}, reg, TODAY)["kpi"]
    assert kpi["new_platforms"] == ["gap9"]


def test_override_warnings_reach_meta(reg):
    ov = {"a": {"item_id": "a", "reviewer": "r", "add_platforms": [{"entity_id": "quasar-9", "role": "deployed-on"}]}}
    meta = aggregate(ITEMS, ov, reg, TODAY)["meta"]
    assert any("quasar-9" in w for w in meta["override_warnings"])


def test_lookbacks_before_coverage_are_null(reg):
    kpi = aggregate(ITEMS, {}, reg, TODAY, coverage_start=date(2026, 11, 29))["kpi"]
    assert kpi["four_week_mean"] is None and kpi["new_platforms_90d"] is None and kpi["papers_this_week"] is not None
    kpi = aggregate(ITEMS, {}, reg, TODAY, coverage_start=date(2025, 1, 1))["kpi"]
    assert kpi["four_week_mean"] is not None and kpi["new_platforms_90d"] is not None


def test_new_platforms_ignore_out_of_scope_items(reg):
    items = {"e": paper("e", "2026-11-20", [("max78000", "deployed-on")], in_scope=False)}
    assert aggregate(items, {}, reg, TODAY, coverage_start=date(2025, 1, 1))["kpi"]["new_platforms"] == []


def test_written_aggregates_are_compact(tmp_path, reg):
    from pipeline.aggregate import write
    write({"kpi": {"a": 1, "b": [1, 2]}}, tmp_path)
    assert (tmp_path / "kpi.json").read_text() == '{"a":1,"b":[1,2]}'
