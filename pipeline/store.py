"""The item store: one JSON file per item under data/items/<yyyy>/<id>.json."""

from __future__ import annotations

import json
from pathlib import Path

from pipeline.config import REPO_ROOT
from pipeline.schemas import validate

ITEMS_ROOT = REPO_ROOT / "data" / "items"


def item_path(root: Path, item: dict) -> Path:
    return Path(root) / item["date"][:4] / f"{item['id']}.json"


def load_all(root: Path = ITEMS_ROOT) -> dict[str, dict]:
    out = {}
    for path in sorted(Path(root).glob("*/*.json")):
        item = json.loads(path.read_text())
        out[item["id"]] = item
    return out


def save(root: Path, item: dict) -> Path:
    validate("item", item)
    path = item_path(root, item)
    path.parent.mkdir(parents=True, exist_ok=True)
    for stale in Path(root).glob(f"*/{item['id']}.json"):  # the date, hence the folder, may have changed
        if stale != path:
            stale.unlink()
    path.write_text(json.dumps(item, indent=1, ensure_ascii=False) + "\n")
    return path
