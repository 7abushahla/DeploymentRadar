"""Assemble the deployable site: the static pages, the aggregates, and each item with corrections applied.

python -m pipeline.build_site --out _site
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from pipeline import config
from pipeline.aggregate import AGG_ROOT
from pipeline.entities import Registry
from pipeline.overrides import OVERRIDES_ROOT, effective, load_overrides
from pipeline.store import ITEMS_ROOT, load_all

SITE_DIR = config.REPO_ROOT / "site"


def build(out: Path, site_dir: Path = SITE_DIR, agg_dir: Path = AGG_ROOT, items_root: Path = ITEMS_ROOT,
          overrides_root: Path = OVERRIDES_ROOT, registry: Registry | None = None) -> dict:
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(site_dir, out)
    data = out / "data"
    if Path(agg_dir).exists():
        shutil.copytree(agg_dir, data, dirs_exist_ok=True)
    registry = registry or Registry.load(config.REPO_ROOT / "data" / "entities")
    overrides = load_overrides(overrides_root)
    (data / "items").mkdir(parents=True, exist_ok=True)
    n = 0
    for iid, item in load_all(items_root).items():
        eff, _ = effective(item, overrides.get(iid), registry)
        (data / "items" / f"{iid}.json").write_text(json.dumps(eff, ensure_ascii=False))
        n += 1
    (out / ".nojekyll").write_text("")
    return {"items": n, "aggregates": len(list(data.glob("**/*.json"))) - n}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=config.REPO_ROOT / "_site")
    print(build(ap.parse_args().out))


if __name__ == "__main__":
    main()
