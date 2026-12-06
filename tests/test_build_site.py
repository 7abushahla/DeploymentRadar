import json

import yaml

from pipeline.build_site import build
from pipeline.store import save
from test_store import item


def test_build_copies_site_and_effective_items(tmp_path, reg):
    site = tmp_path / "site"; (site / "assets").mkdir(parents=True)
    (site / "index.html").write_text("<html></html>"); (site / "assets" / "app.css").write_text("body{}")
    agg = tmp_path / "agg"; (agg / "all-12m").mkdir(parents=True)
    (agg / "entities.json").write_text("{}"); (agg / "all-12m" / "kpi.json").write_text("{}")
    items = tmp_path / "items"
    it = item(); it["tags"] = {"in_scope": True, "execution_level": "measured-on-device", "platforms": [], "applications": [],
                               "precision": [], "toolchains": [], "method_families": [], "training_on_device": False,
                               "measurements": {"power": False, "energy": False, "latency": False, "memory": False},
                               "news_type": None, "companies": []}
    save(items, it)
    ovr = tmp_path / "ovr"; ovr.mkdir()
    (ovr / "arxiv-2612.00001.yaml").write_text(yaml.safe_dump({"item_id": "arxiv-2612.00001", "reviewer": "r",
                                                               "checked": True, "out_of_scope": True}))
    out = tmp_path / "_site"
    counts = build(out, site_dir=site, agg_dir=agg, items_root=items, overrides_root=ovr, registry=reg)
    assert (out / "index.html").exists() and (out / "data" / "all-12m" / "kpi.json").exists()
    built = json.loads((out / "data" / "items" / "arxiv-2612.00001.json").read_text())
    assert built["review"] == "checked" and built["tags"]["in_scope"] is False
    assert counts["items"] == 1 and (out / ".nojekyll").exists()
