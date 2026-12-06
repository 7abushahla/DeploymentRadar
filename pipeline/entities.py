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
        self._match_only: dict[str, str] = {}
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
            for alias in entity.get("match_aliases") or []:
                norm = normalize(alias)
                owner = self._by_norm.get(norm) or self._match_only.get(norm)
                if owner is not None and owner != eid:
                    raise ValueError(f"alias {norm!r} claimed by {owner!r} and {eid!r}")
                self._match_only[norm] = eid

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
        """Exact normalized alias, then the alias with spaces removed, then a single alias found inside the name
        ("NXP MCXN947 microcontroller"). An inside match naming two different entities resolves to nothing."""
        eid = self._by_norm.get(normalize(name))
        if eid is None:
            eid = self._by_compact.get(compact(name))
        if eid is None:
            eid = self._match_only.get(normalize(name))
        if eid is not None:
            return eid if type is None or self._entities[eid]["type"] == type else None
        found = self.find_within(name, (type,) if type else None)
        return found[0] if len(found) == 1 else None

    def find_within(self, text: str, types: tuple[str, ...] | None = None, max_ngram: int = 5) -> list[str]:
        """Entities whose alias appears inside a text, dropping one whose every match sits inside another's
        ("Loihi" inside "Loihi 2")."""
        tokens = normalize(text).replace("(", " ").replace(")", " ").replace(",", " ").split()
        spaced, packed = set(), set()
        for n in range(1, max_ngram + 1):
            for i in range(len(tokens) - n + 1):
                spaced.add(" ".join(tokens[i : i + n]))
                packed.add("".join(tokens[i : i + n]))
        matched: dict[str, set[str]] = {}
        for alias, eid in self.aliases(types).items():
            if alias in spaced or alias.replace(" ", "") in packed:
                matched.setdefault(eid, set()).add(alias)

        def inside(a: str, b: str) -> bool:
            return a != b and f" {a} " in f" {b} "

        keep = []
        for eid, aliases in matched.items():
            others = [x for oid, xs in matched.items() if oid != eid for x in xs]
            if not all(any(inside(a, o) for o in others) for a in aliases):
                keep.append(eid)
        return sorted(keep)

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
