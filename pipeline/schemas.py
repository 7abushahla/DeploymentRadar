"""Load the JSON Schemas and validate objects against them."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Literal

from jsonschema import Draft202012Validator
from jsonschema.exceptions import best_match
from referencing import Registry, Resource

SCHEMA_DIR = Path(__file__).resolve().parent / "schemas"
Kind = Literal["item", "tagger_output", "entity"]
KINDS: tuple[Kind, ...] = ("item", "tagger_output", "entity")


class SchemaError(ValueError):
    """An object does not conform to its schema."""


def load_schema(kind: Kind) -> dict:
    if kind not in KINDS:
        raise ValueError(f"unknown schema kind {kind!r}")
    return json.loads((SCHEMA_DIR / f"{kind}.schema.json").read_text())


@lru_cache(maxsize=None)
def _validator(kind: Kind) -> Draft202012Validator:
    registry = Registry().with_resources(
        (k, Resource.from_contents(load_schema(k))) for k in KINDS
    )
    return Draft202012Validator(load_schema(kind), registry=registry)


def validate(kind: Kind, obj: dict) -> None:
    error = best_match(_validator(kind).iter_errors(obj))
    if error is not None:
        path = "/".join(str(p) for p in error.absolute_path) or "<root>"
        raise SchemaError(f"{path}: {error.message}")
