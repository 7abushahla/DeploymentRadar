"""Build the prompt, call the model, parse and validate its JSON, resolve names to registry entities."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pipeline.entities import Registry
from pipeline.schemas import SchemaError, load_schema, validate
from pipeline.tagger.client import ModelClient

TAGGER_VERSION = "0.1.0"
PROMPT_PATH = Path(__file__).resolve().parent / "prompt.md"
InputMode = Literal["abstract", "fulltext", "title"]


def _prompt_version() -> str:
    first = PROMPT_PATH.read_text().splitlines()[0]
    m = re.match(r"<!--\s*prompt-version:\s*(\S+)\s*-->", first)
    if not m:
        raise ValueError("prompt.md must start with <!-- prompt-version: N -->")
    return m.group(1)


PROMPT_VERSION = _prompt_version()


@lru_cache(maxsize=1)
def system_prompt() -> str:
    schema = load_schema("tagger_output")
    body = PROMPT_PATH.read_text().split("\n", 1)[1]
    return body.replace("{{SCHEMA}}", json.dumps(schema, indent=1))


def build_prompt(item: dict, text: str) -> str:
    """The user message: item metadata and its text inside delimiters the text cannot close."""
    safe = text.replace("<", "&lt;")
    title = (item.get("title") or "").replace("<", "&lt;")
    venue = (item.get("venue") or "").replace("<", "&lt;")
    return (f"Item kind: {item.get('kind', 'paper')}\nTitle: {title}\nVenue: {venue}\nDate: {item.get('date', '')}\n\n"
            f"<item_text>\n{safe}\n</item_text>")


@dataclass
class TagResult:
    item_id: str
    status: Literal["tagged", "untagged"]
    tags: dict | None
    error: str | None
    provenance: dict
    usage: tuple[int | None, int | None]


def _parse(text: str) -> dict:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise SchemaError("<root>: reply contains no JSON object")
    try:
        obj = json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        raise SchemaError(f"<root>: invalid JSON ({exc.msg})") from exc
    validate("tagger_output", obj)
    return obj


def _resolve(tags: dict, item_id: str, registry: Registry, record_candidates: bool) -> dict:
    for field, etype, candidates in (("platforms", "platform", True), ("toolchains", "toolchain", True),
                                     ("applications", "application", False)):
        for entry in tags[field]:
            eid = registry.resolve(entry["name"], type=etype)
            entry["entity_id"] = eid
            if eid is None and candidates and record_candidates:
                registry.add_candidate(entry["name"], item_id)
    return tags


def _add(a: int | None, b: int | None) -> int | None:
    return b if a is None else (a if b is None else a + b)


def tag_item(item: dict, text: str, input_mode: InputMode, client: ModelClient, registry: Registry, model: str,
             record_candidates: bool = True) -> TagResult:
    provenance = {"tagger_version": TAGGER_VERSION, "prompt_version": PROMPT_VERSION, "model": model,
                  "input_mode": input_mode, "tagged_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    user = build_prompt(item, text)
    usage: tuple[int | None, int | None] = (None, None)
    error = None
    for attempt in range(2):
        reply = client.complete(system_prompt(), user, model)
        usage = (_add(usage[0], reply.input_tokens), _add(usage[1], reply.output_tokens))
        try:
            tags = _parse(reply.text)
        except SchemaError as exc:
            error = str(exc)
            user = (build_prompt(item, text) + f"\n\nYour previous reply was invalid: {error}\n"
                    "Reply again with the JSON object only.")
            continue
        return TagResult(item["id"], "tagged", _resolve(tags, item["id"], registry, record_candidates), None,
                         provenance, usage)
    return TagResult(item["id"], "untagged", None, error, provenance, usage)
