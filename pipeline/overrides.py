"""Human corrections, applied after model tags so that they survive re-tagging.

An override (data/overrides/<item-id>.yaml) may hold: item_id, reviewer, date, checked, out_of_scope,
set {field: value}, add_platforms and remove_platforms ([{entity_id or name, role}]), note.
"""

from __future__ import annotations

import copy
from pathlib import Path

import yaml

from pipeline.config import REPO_ROOT
from pipeline.entities import Registry
from pipeline.text import compact

OVERRIDES_ROOT = REPO_ROOT / "data" / "overrides"
EMPTY_TAGS = {"in_scope": False, "execution_level": "none", "platforms": [], "applications": [], "precision": [],
              "toolchains": [], "method_families": [], "training_on_device": False,
              "measurements": {"power": False, "energy": False, "latency": False, "memory": False},
              "news_type": None, "companies": []}


def load_overrides(root: Path = OVERRIDES_ROOT) -> dict[str, dict]:
    out = {}
    for path in sorted(Path(root).glob("*.yaml")):
        ov = yaml.safe_load(path.read_text()) or {}
        out[ov.get("item_id") or path.stem] = ov
    return out


def _same(entry: dict, target: dict, registry: Registry | None = None) -> bool:
    """Same platform and role. An entry left unresolved by a re-tag still matches when its name resolves to the
    target's entity (a removal of gap9 keeps removing "GAP 9 module")."""
    if entry.get("role") != target.get("role"):
        return False
    if target.get("entity_id"):
        if entry.get("entity_id") == target["entity_id"]:
            return True
        return (entry.get("entity_id") is None and registry is not None
                and registry.resolve(entry.get("name", ""), "platform") == target["entity_id"])
    return compact(entry.get("name", "")) == compact(target.get("name", ""))


def effective(item: dict, override: dict | None, registry: Registry) -> tuple[dict, list[str]]:
    eff = copy.deepcopy(item)
    warnings: list[str] = []
    eff["review"] = "machine"
    if not override:
        return eff, warnings
    tags = eff.get("tags") or copy.deepcopy(EMPTY_TAGS)
    for field, value in (override.get("set") or {}).items():
        tags[field] = value
    if override.get("out_of_scope"):
        tags["in_scope"] = False
    tags["platforms"] = [p for p in tags.get("platforms", [])
                         if not any(_same(p, r, registry) for r in override.get("remove_platforms") or [])]
    known = set(registry.ids())
    for add in override.get("add_platforms") or []:
        eid = add.get("entity_id")
        if eid and eid not in known:
            warnings.append(f"{item['id']}: unknown entity id {eid!r} in override")
        name = add.get("name") or (registry.get(eid)["name"] if eid in known else eid or "")
        entry = {"name": name, "entity_id": eid, "role": add["role"], "evidence": "added by reviewer"}
        if not any(_same(p, entry, registry) for p in tags["platforms"]):
            tags["platforms"].append(entry)
    eff["tags"] = tags
    if override.get("checked"):
        eff["review"] = "checked"
    return eff, warnings
