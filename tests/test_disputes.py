from pipeline.eval.disputes import disputes, render


def _gold(platforms, apps):
    return {"item": {"id": "a", "title": "T | x", "url": "https://arxiv.org/abs/1"},
            "expected": {"in_scope": True, "execution_level": "measured-on-device",
                         "platforms": [{"name": n, "entity_id": e, "role": "deployed-on"} for n, e in platforms],
                         "applications": [{"name": a, "entity_id": a} for a in apps], "precision": None, "toolchains": None}}


def _res(platforms, apps, mode="fulltext"):
    return {"input": mode, "predictions": [{"item_id": "a", "tags": {
        "platforms": [{"name": n, "entity_id": e, "role": "deployed-on", "evidence": "q"} for n, e in platforms],
        "applications": [{"name": a, "entity_id": a, "evidence": "q"} for a in apps]}}]}


def test_disputes_list_both_directions_and_skip_family_matches(reg):
    rows = disputes([_res([("STM32N6", "stm32n6"), ("MAX78000", "max78000")], ["kws"])],
                    {"a": _gold([("STM32", "stm32"), ("GAP9", "gap9")], ["har"])}, reg)
    got = {(r["kind"], r["name"]) for r in rows}
    assert got == {("model added", "MAX78000"), ("label only", "GAP9"), ("model added", "kws"), ("label only", "har")}


def test_label_only_rows_come_from_full_text_runs_only(reg):
    rows = disputes([_res([], [], mode="abstract")], {"a": _gold([("GAP9", "gap9")], [])}, reg)
    assert rows == []


def test_render_escapes_pipes(reg):
    md = render(disputes([_res([("MAX78000", "max78000")], [])], {"a": _gold([], [])}, reg))
    assert "T / x" in md
