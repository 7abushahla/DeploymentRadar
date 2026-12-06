from pipeline.eval.review import render_review


def test_review_row_shows_roles_and_link():
    rec = {"item": {"id": "arxiv-1", "title": "KWS | on GAP9", "url": "https://arxiv.org/abs/1", "abstract_source": "arxiv"},
           "expected": {"in_scope": True, "execution_level": "measured-on-device",
                        "platforms": [{"name": "GAP9", "entity_id": "gap9", "role": "deployed-on"},
                                      {"name": "Cortex-M4", "entity_id": "cortex-m4", "role": "compared-against"}],
                        "applications": [{"name": "Keyword spotting", "entity_id": "kws"}], "precision": None,
                        "toolchains": None},
           "label_status": "draft", "label_source": "quant-survey", "source_ref": "k1"}
    md = render_review([rec], "Gold set")
    assert "[KWS / on GAP9](https://arxiv.org/abs/1)" in md
    assert "GAP9 (deployed-on); Cortex-M4 (compared-against)" in md
    assert "| unlabeled |" in md
