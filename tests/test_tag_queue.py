import json

from pipeline import tag_queue as tq
from pipeline.store import load_all, save
from pipeline.tagger.client import FakeClient, ModelError, ModelReply, UsageLimitReached
from test_store import item

REPLY = json.dumps({"in_scope": True, "execution_level": "measured-on-device",
                    "platforms": [{"name": "GAP9", "role": "deployed-on", "evidence": "on GAP9"}],
                    "applications": [], "precision": [], "toolchains": [], "method_families": [],
                    "training_on_device": False,
                    "measurements": {"power": False, "energy": False, "latency": False, "memory": False},
                    "news_type": None, "companies": []})


def _seed(root, n):
    for i in range(n):
        save(root, item(i=f"arxiv-2612.0000{i}", date=f"2026-12-0{i + 1}",
                        ids={"doi": None, "arxiv": f"2612.0000{i}", "openalex": None}))


def test_cap_stops_and_counts_remaining(tmp_path, reg):
    _seed(tmp_path, 4)
    r = tq.run_queue(tmp_path, FakeClient([REPLY] * 2, usage=(10, 1)), reg, "m", cap=2)
    assert (r["tagged"], r["remaining"], r["stopped"]) == (2, 2, "cap")
    assert r["input_tokens"] == 20


def test_newest_first(tmp_path, reg):
    _seed(tmp_path, 3)
    tq.run_queue(tmp_path, FakeClient([REPLY]), reg, "m", cap=1)
    tagged = [i for i, it in load_all(tmp_path).items() if it.get("tags")]
    assert tagged == ["arxiv-2612.00002"]


class LimitAfter:
    def __init__(self, n):
        self.n, self.calls = n, 0

    def complete(self, system, user, model):
        self.calls += 1
        if self.calls > self.n:
            raise UsageLimitReached("limit")
        return ModelReply(REPLY, 1, 1)


def test_usage_limit_keeps_tagged_and_exits_cleanly(tmp_path, reg):
    _seed(tmp_path, 3)
    r = tq.run_queue(tmp_path, LimitAfter(1), reg, "m", cap=10)
    assert (r["tagged"], r["remaining"], r["stopped"]) == (1, 2, "usage-limit")
    assert sum(1 for it in load_all(tmp_path).values() if it.get("tags")) == 1


class ErrorOnce:
    def __init__(self):
        self.calls = 0

    def complete(self, system, user, model):
        self.calls += 1
        if self.calls == 1:
            raise ModelError("timeout")
        return ModelReply(REPLY, 1, 1)


def test_model_error_marks_untagged_and_continues(tmp_path, reg):
    _seed(tmp_path, 2)
    r = tq.run_queue(tmp_path, ErrorOnce(), reg, "m", cap=10)
    assert (r["tagged"], r["untagged"], r["stopped"]) == (1, 1, "done")
    assert "timeout" in r["errors"][0]


def test_tagged_item_has_provenance_and_is_valid(tmp_path, reg):
    _seed(tmp_path, 1)
    tq.run_queue(tmp_path, FakeClient([REPLY]), reg, "m", cap=1)
    it = load_all(tmp_path)["arxiv-2612.00000"]
    assert it["tags"]["platforms"][0]["entity_id"] == "gap9" and it["provenance"]["model"] == "m"


def test_time_budget_stops_cleanly(tmp_path, reg):
    _seed(tmp_path, 4)
    ticks = iter([0, 10, 100, 1000, 2000, 3000])
    r = tq.run_queue(tmp_path, FakeClient([REPLY] * 4), reg, "m", cap=10, time_budget_s=500, clock=lambda: next(ticks))
    assert r["stopped"] == "time" and r["tagged"] == 2


class AlwaysError:
    def complete(self, system, user, model):
        raise ModelError("authentication failed")


def test_consecutive_errors_abort_with_failure(tmp_path, reg):
    _seed(tmp_path, 8)
    r = tq.run_queue(tmp_path, AlwaysError(), reg, "m", cap=10)
    assert r["stopped"] == "errors" and r["untagged"] == tq.MAX_CONSECUTIVE_ERRORS
    assert tq.exit_code(r) == 1 and tq.exit_code({"stopped": "usage-limit"}) == 0


def test_missing_token_in_ci_fails_fast(monkeypatch):
    import pytest
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("RADAR_MODEL_BACKEND", "cli")
    monkeypatch.delenv("CLAUDE_CODE_OAUTH_TOKEN", raising=False)
    with pytest.raises(SystemExit):
        tq.check_credentials()
