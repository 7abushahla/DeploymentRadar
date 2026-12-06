"""Entity registry: canonical ids, aliases, families and the queue of unknown names."""

from __future__ import annotations

from pathlib import Path

import yaml

from pipeline.schemas import SchemaError, validate
from pipeline.text import compact, normalize

REGISTRY_FILES = ("platforms", "toolchains", "vendors", "applications")
CANDIDATES_FILE = "_candidates.yaml"


def load_candidates(directory: Path) -> list[dict]:
    path = Path(directory) / CANDIDATES_FILE
    if not path.exists():
        return []
    return yaml.safe_load(path.read_text()) or []


class Registry:
    def __init__(self, directory: Path, entities: dict[str, dict]):
        self.directory = Path(directory)
        self._entities = entities
        self._by_norm: dict[str, str] = {}
        self._by_compact: dict[str, str | None] = {}
        for eid, entity in entities.items():
            for alias in {entity["id"], entity["name"], *entity["aliases"]}:
                norm = normalize(alias)
                owner = self._by_norm.get(norm)
                if owner is not None and owner != eid:
                    raise ValueError(f"alias {norm!r} claimed by {owner!r} and {eid!r}")
                self._by_norm[norm] = eid
                key = norm.replace(" ", "")
                prior = self._by_compact.get(key, eid)
                self._by_compact[key] = eid if prior == eid else None  # None marks an ambiguous compact form

    @classmethod
    def load(cls, directory: Path) -> "Registry":
        directory = Path(directory)
        entities: dict[str, dict] = {}
        for name in REGISTRY_FILES:
            path = directory / f"{name}.yaml"
            if not path.exists():
                continue
            for entity in yaml.safe_load(path.read_text()) or []:
                try:
                    validate("entity", entity)
                except SchemaError as exc:
                    raise ValueError(f"{path.name}: {entity.get('id')!r}: {exc}") from exc
                if entity["id"] in entities:
                    raise ValueError(f"duplicate entity id {entity['id']!r}")
                entities[entity["id"]] = entity
        for entity in entities.values():
            parent = entity.get("parent")
            if parent is not None and parent not in entities:
                raise ValueError(f"{entity['id']!r} has unknown parent {parent!r}")
        return cls(directory, entities)

    def get(self, entity_id: str) -> dict:
        return self._entities[entity_id]

    def ids(self, type: str | None = None) -> list[str]:
        return [e for e, v in self._entities.items() if type is None or v["type"] == type]

    def aliases(self, types: tuple[str, ...] | None = None) -> dict[str, str]:
        """Normalized alias to entity id, optionally limited to entity types, for matching names inside text."""
        return {a: e for a, e in self._by_norm.items() if types is None or self._entities[e]["type"] in types}

    def resolve(self, name: str, type: str | None = None) -> str | None:
        eid = self._by_norm.get(normalize(name))
        if eid is None:
            eid = self._by_compact.get(compact(name))
        if eid is None:
            return None
        if type is not None and self._entities[eid]["type"] != type:
            return None
        return eid

    def ancestors(self, entity_id: str) -> list[str]:
        chain: list[str] = []
        parent = self._entities[entity_id].get("parent")
        while parent is not None:
            chain.append(parent)
            parent = self._entities[parent].get("parent")
        return chain

    def add_candidate(self, name: str, item_id: str) -> None:
        candidates = load_candidates(self.directory)
        norm = normalize(name)
        for cand in candidates:
            if cand["normalized"] == norm or cand["normalized"].replace(" ", "") == norm.replace(" ", ""):
                if item_id not in cand["items"]:
                    cand["items"].append(item_id)
                break
        else:
            candidates.append({"name": name, "normalized": norm, "items": [item_id]})
        (self.directory / CANDIDATES_FILE).write_text(yaml.safe_dump(candidates, sort_keys=False, allow_unicode=True))
