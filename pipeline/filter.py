"""Keyword filter: which pulled items reach the tagger.

An item passes on any generic deployment term or any platform or toolchain alias. Platform names alone never gate,
so a chip missing from the registry is still found through the generic terms. Application and vendor names are not
evidence of deployment and are not used.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from pipeline.entities import Registry
from pipeline.text import normalize

FILTER_ENTITY_TYPES = ("platform", "toolchain")
MAX_NGRAM = 5


@dataclass
class FilterHit:
    passed: bool
    terms: list[str] = field(default_factory=list)
    entities: list[str] = field(default_factory=list)


def load_terms(path: Path) -> list[str]:
    terms = []
    for line in Path(path).read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            terms.append(line)
    return terms


def _ngrams(text: str) -> tuple[set[str], set[str]]:
    """Spaced and compact n-grams of the normalized text."""
    tokens = normalize(text).replace("(", " ").replace(")", " ").replace(",", " ").split()
    spaced, compact = set(), set()
    for n in range(1, MAX_NGRAM + 1):
        for i in range(len(tokens) - n + 1):
            gram = tokens[i : i + n]
            spaced.add(" ".join(gram))
            compact.add("".join(gram))
    return spaced, compact


def passes(text: str, registry: Registry, terms: list[str]) -> FilterHit:
    spaced, compact = _ngrams(text)
    hit_terms = []
    for term in terms:
        norm = normalize(term)
        if norm in spaced or norm + "s" in spaced:
            hit_terms.append(term)
    hit_entities: list[str] = []
    for alias, eid in registry.aliases(FILTER_ENTITY_TYPES).items():
        if eid in hit_entities:
            continue
        if alias in spaced or alias.replace(" ", "") in compact:
            hit_entities.append(eid)
    hit_entities.sort()
    return FilterHit(bool(hit_terms or hit_entities), hit_terms, hit_entities)


def find_entities(text: str, registry: Registry, types: tuple[str, ...] = ("platform",)) -> list[str]:
    """Entities named in a text, dropping an entity whose every matched alias sits inside another entity's match
    ("Loihi" inside "Loihi 2")."""
    spaced, compact = _ngrams(text)
    matched: dict[str, set[str]] = {}
    for alias, eid in registry.aliases(types).items():
        if alias in spaced or alias.replace(" ", "") in compact:
            matched.setdefault(eid, set()).add(alias)

    def inside(a: str, b: str) -> bool:
        return a != b and f" {a} " in f" {b} "

    keep = []
    for eid, aliases in matched.items():
        others = [x for oid, xs in matched.items() if oid != eid for x in xs]
        if all(any(inside(a, o) for o in others) for a in aliases):
            continue
        keep.append(eid)
    return sorted(keep)
