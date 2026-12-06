import json

from pipeline.eval.errors import platform_errors
from pipeline.eval.run import rescore


def _gold(item_id, abstract, platforms, in_scope=True):
    return {"item": {"id": item_id, "title": "T", "abstract": abstract, "ids": {}},
            "expected": {"in_scope": in_scope, "execution_level": "measured-on-device",
                         "platforms": [{"name": n, "entity_id": e, "role": r} for n, e, r in platforms],
                         "applications": None, "precision": None, "toolchains": None}}


def _pred(item_id, platforms):
    return {"item_id": item_id, "status": "tagged", "input_mode": "abstract", "usage": [1, 1], "error": None,
            "tags": {"in_scope": True, "execution_level": "measured-on-device", "applications": [], "precision": [],
                     "toolchains": [], "platforms": [{"name": n, "entity_id": e, "role": r, "evidence": "x"}
                                                     for n, e, r in platforms]}}


def test_error_causes(reg):
    golds = [_gold("a", None, [("GAP9", "gap9", "deployed-on")]),
             _gold("b", "We run on an unnamed board.", [("GAP9", "gap9", "deployed-on")]),
             _gold("c", "Deployed on the MAX78000.", [("MAX78000", "max78000", "deployed-on")]),
             _gold("d", "Runs on Loihi 2.", [("Loihi 2", "loihi-2", "deployed-on")])]
    preds = [_pred("a", []), _pred("b", []),
             _pred("c", [("MAX78000", "max78000", "compared-against")]),
             _pred("d", [("Loihi 2", "loihi-2", "deployed-on"), ("neuromorphic hardware", None, "deployed-on")])]
    out = platform_errors(preds, golds, reg)
    assert out["fn_causes"] == {"no-abstract": 1, "name-not-in-text": 1, "role-mismatch": 1}
    assert out["fp_causes"] == {"role-mismatch": 1, "unresolved-name": 1}


def test_rescore_reresolves_names(tmp_path, reg):
    gold = tmp_path / "gold.jsonl"
    gold.write_text(json.dumps(_gold("a", "x", [("GAP9", "gap9", "deployed-on")])) + "\n")
    res = tmp_path / "r.json"
    res.write_text(json.dumps({"set": "gold", "input": "abstract", "model": "m", "prompt_version": "1",
                               "predictions": [_pred("a", [("GAP9 EVK", None, "deployed-on")])], "skipped": []}))
    rescore(res, gold, reg)
    data = json.loads(res.read_text())
    assert data["predictions"][0]["tags"]["platforms"][0]["entity_id"] == "gap9"
    assert data["scores"]["platform_role"]["tp"] == 1
