import json

from pipeline.measure.report import gate_line, render


def _scores(pr, app):
    return {"items": 10, "untagged": 0, "platform_role": {"f1": pr, "p": pr, "r": pr, "n": 10},
            "deployed_on": {"f1": pr, "p": pr, "r": pr, "n": 10},
            "application": {"f1": app, "p": app, "r": app, "n": 8}, "precision": {"f1": None, "n": 0},
            "toolchain": {"f1": 0.5, "n": 4}, "in_scope": {"f1": 0.9, "p": 0.9, "r": 0.9, "n": 10},
            "execution_level_accuracy": 0.7}


def test_render_marks_gate(tmp_path):
    (tmp_path / "gold-abstract-m-p1.json").write_text(json.dumps({
        "set": "gold", "input": "abstract", "model": "m", "prompt_version": "1", "predictions": [], "skipped": [],
        "scores": _scores(0.86, 0.79), "totals": {"input_tokens": 0, "output_tokens": 0, "tagged": 10, "untagged": 0}}))
    md = render(tmp_path)
    assert "failed (application 0.79 < 0.80)" in md


def test_gate_line_passes_and_handles_missing():
    assert gate_line(_scores(0.9, 0.85)) == "passed"
    assert gate_line(_scores(None, 0.85)).startswith("not measured")


def test_render_includes_volume_and_feeds(tmp_path):
    (tmp_path / "measure-volume.json").write_text(json.dumps({
        "openalex_by_year": {"2015": 100, "2016": 200}, "openalex_last_7_days": 50, "arxiv_weekly_pre": 3000,
        "arxiv_weekly_post": 400, "backfill_items": 300, "query": "q", "arxiv_categories": ["cs.LG"]}))
    (tmp_path / "measure-feeds.json").write_text(json.dumps({"vendors": [
        {"name": "Vendor One", "newsroom_url": "u", "page_status": 200, "feed_url": "f", "method": "link-tag",
         "entries": 5, "newest_entry": "2026-12-01"}], "with_feed": 1, "total": 1}))
    md = render(tmp_path)
    assert "| 2016 | 200 |" in md and "Vendor One" in md and "400" in md


def test_gate_uses_deployed_on():
    s = _scores(0.5, 0.85)
    s["deployed_on"] = {"f1": 0.9, "p": 0.9, "r": 0.9, "n": 10}  # platform-role 0.5 no longer decides
    assert gate_line(s) == "passed"
