import json

from pipeline.eval import run as run_mod
from pipeline.tagger.client import FakeClient, ModelReply, UsageLimitReached


def _gold_line(i):
    return {"item": {"id": f"g{i}", "kind": "paper", "title": f"Paper {i}", "authors": [], "date": "2024-01-01",
                     "url": None, "ids": {"doi": None, "arxiv": None, "openalex": None}, "institutions": [],
                     "abstract": f"Abstract {i} on GAP9.", "abstract_source": "crossref", "low_confidence": False},
            "expected": {"in_scope": True, "execution_level": "measured-on-device",
                         "platforms": [{"name": "GAP9", "entity_id": "gap9", "role": "deployed-on"}],
                         "applications": None, "precision": None, "toolchains": None},
            "label_status": "checked", "label_source": "quant-survey"}


REPLY = json.dumps({"in_scope": True, "execution_level": "measured-on-device",
                    "platforms": [{"name": "GAP9", "role": "deployed-on", "evidence": "on GAP9"}],
                    "applications": [], "precision": [], "toolchains": [], "method_families": [],
                    "training_on_device": False,
                    "measurements": {"power": False, "energy": False, "latency": False, "memory": False},
                    "news_type": None, "companies": []})


class LimitAfter:
    def __init__(self, n):
        self.n, self.calls = n, 0

    def complete(self, system, user, model):
        self.calls += 1
        if self.calls > self.n:
            raise UsageLimitReached("limit")
        return ModelReply(REPLY, 100, 10)


def test_run_resumes_and_stops_on_usage_limit(tmp_path, reg):
    gold = tmp_path / "gold.jsonl"
    gold.write_text("\n".join(json.dumps(_gold_line(i)) for i in range(4)) + "\n")
    out = tmp_path / "results"
    code = run_mod.run(gold, "abstract", "m", out, LimitAfter(2), reg, set_name="gold")
    assert code == run_mod.EXIT_LIMIT
    path = run_mod.result_path(out, "gold", "abstract", "m")
    first = json.loads(path.read_text())
    assert [p["item_id"] for p in first["predictions"]] == ["g0", "g1"]
    client = FakeClient([REPLY, REPLY], usage=(100, 10))
    assert run_mod.run(gold, "abstract", "m", out, client, reg, set_name="gold") == 0
    assert client.calls == 2
    final = json.loads(path.read_text())
    assert len(final["predictions"]) == 4
    assert final["scores"]["platform_role"]["f1"] == 1.0
    assert final["totals"]["input_tokens"] == 400 and final["totals"]["tagged"] == 4


def test_title_mode_when_abstract_missing(tmp_path, reg):
    line = _gold_line(0)
    line["item"]["abstract"] = None
    gold = tmp_path / "gold.jsonl"
    gold.write_text(json.dumps(line) + "\n")
    client = FakeClient([REPLY])
    run_mod.run(gold, "abstract", "m", tmp_path / "r", client, reg, set_name="gold")
    pred = json.loads(run_mod.result_path(tmp_path / "r", "gold", "abstract", "m").read_text())["predictions"][0]
    assert pred["input_mode"] == "title"
    assert "Paper 0" in client.prompts[0]


def test_fulltext_mode_skips_items_without_arxiv(tmp_path, reg):
    gold = tmp_path / "gold.jsonl"
    gold.write_text(json.dumps(_gold_line(0)) + "\n")
    client = FakeClient([])
    run_mod.run(gold, "fulltext", "m", tmp_path / "r", client, reg, set_name="gold", fetch_fulltext=lambda aid: None)
    data = json.loads(run_mod.result_path(tmp_path / "r", "gold", "fulltext", "m").read_text())
    assert data["predictions"] == [] and data["skipped"] == ["g0"] and client.calls == 0
