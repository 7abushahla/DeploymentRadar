"""Evaluation runs: tag a labeled set, write predictions, usage and scores to one resumable JSON file.

python -m pipeline.eval.run --set gold|stream --input abstract|fulltext --model <id> [--limit N]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from pipeline import config
from pipeline.entities import Registry
from pipeline.eval.score import score
from pipeline.tagger.client import ModelClient, ModelError, UsageLimitReached, get_client
from pipeline.tagger.tag import PROMPT_VERSION, tag_item

EXIT_LIMIT = 3
MAX_FULLTEXT_CHARS = 60_000
SETS = {"gold": "eval/gold/gold.jsonl", "stream": "eval/gold/stream_sample.jsonl"}


def result_path(out_dir: Path, set_name: str, input_mode: str, model: str) -> Path:
    return Path(out_dir) / f"{set_name}-{input_mode}-{model}-p{PROMPT_VERSION}.json"


def _load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _save(path: Path, data: dict, golds: list[dict], registry: Registry) -> None:
    preds = data["predictions"]
    data["scores"] = score(preds, golds, registry)
    data["totals"] = {
        "input_tokens": sum((p["usage"][0] or 0) for p in preds),
        "output_tokens": sum((p["usage"][1] or 0) for p in preds),
        "tagged": sum(p["status"] == "tagged" for p in preds),
        "untagged": sum(p["status"] != "tagged" for p in preds),
    }
    unresolved: dict[str, Counter] = {"platforms": Counter(), "toolchains": Counter(), "applications": Counter()}
    for p in preds:
        for field in unresolved:
            for entry in (p.get("tags") or {}).get(field, []):
                if entry.get("entity_id") is None:
                    unresolved[field][entry["name"]] += 1
    data["unresolved"] = {f: dict(c.most_common()) for f, c in unresolved.items()}
    data["updated"] = _now()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False))
    tmp.replace(path)


def run(gold_path: Path, input_mode: str, model: str, out_dir: Path, client: ModelClient, registry: Registry,
        set_name: str, limit: int | None = None, fetch_fulltext: Callable[[str], str | None] | None = None) -> int:
    golds = _load_jsonl(gold_path)
    path = result_path(out_dir, set_name, input_mode, model)
    data = json.loads(path.read_text()) if path.exists() else {
        "set": set_name, "input": input_mode, "model": model, "prompt_version": PROMPT_VERSION, "started": _now(),
        "predictions": [], "skipped": []}
    done = {p["item_id"] for p in data["predictions"]} | set(data["skipped"])
    tagged_now = 0
    for g in golds:
        item = g["item"]
        if item["id"] in done:
            continue
        if limit is not None and tagged_now >= limit:
            break
        if input_mode == "fulltext":
            aid = item["ids"].get("arxiv")
            text = fetch_fulltext(aid) if (aid and fetch_fulltext) else None
            if not text:
                data["skipped"].append(item["id"])
                _save(path, data, golds, registry)
                continue
            text, mode = text[:MAX_FULLTEXT_CHARS], "fulltext"
        elif item.get("abstract"):
            text, mode = item["abstract"], "abstract"
        else:
            text, mode = item["title"], "title"
        try:
            r = tag_item(item, text, mode, client, registry, model, record_candidates=False)
        except UsageLimitReached as exc:
            _save(path, data, golds, registry)
            print(f"usage limit reached after {tagged_now} items: {exc}", file=sys.stderr)
            return EXIT_LIMIT
        except ModelError as exc:
            data["predictions"].append({"item_id": item["id"], "status": "untagged", "tags": None, "error": str(exc),
                                        "usage": [None, None], "input_mode": mode})
        else:
            data["predictions"].append({"item_id": r.item_id, "status": r.status, "tags": r.tags, "error": r.error,
                                        "usage": list(r.usage), "input_mode": mode})
        tagged_now += 1
        _save(path, data, golds, registry)
    _save(path, data, golds, registry)
    return 0


def _fulltext_fetcher(cache_dir: Path) -> Callable[[str], str | None]:
    from pipeline.http import make_client
    from pipeline.sources import arxiv

    client = make_client()

    def fetch(aid: str) -> str | None:
        cached = cache_dir / f"{aid.replace('/', '_')}.txt"
        if cached.exists():
            return cached.read_text() or None
        text = arxiv.fulltext(client, aid) or ""
        cache_dir.mkdir(parents=True, exist_ok=True)
        cached.write_text(text)
        return text or None

    return fetch


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--set", choices=sorted(SETS), required=True)
    ap.add_argument("--input", choices=["abstract", "fulltext"], required=True)
    ap.add_argument("--model", default=config.TAG_MODEL)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--out-dir", type=Path, default=config.REPO_ROOT / "eval" / "results")
    args = ap.parse_args()
    registry = Registry.load(config.REPO_ROOT / "data" / "entities")
    fetch = _fulltext_fetcher(config.REPO_ROOT / "eval" / "cache" / "fulltext") if args.input == "fulltext" else None
    code = run(config.REPO_ROOT / SETS[args.set], args.input, args.model, args.out_dir, get_client(), registry,
               args.set, args.limit, fetch)
    path = result_path(args.out_dir, args.set, args.input, args.model)
    s = json.loads(path.read_text())["scores"]
    print(json.dumps({k: s[k] for k in ("items", "untagged", "platform_role", "application", "in_scope")}, indent=1))
    sys.exit(code)


if __name__ == "__main__":
    main()


def rescore(path: Path, gold_path: Path, registry: Registry) -> None:
    """Re-resolve names in saved predictions against the current registry and recompute scores (no model calls)."""
    path = Path(path)
    data = json.loads(path.read_text())
    types = {"platforms": "platform", "toolchains": "toolchain", "applications": "application"}
    for pred in data["predictions"]:
        for field, etype in types.items():
            for entry in (pred.get("tags") or {}).get(field, []):
                entry["entity_id"] = registry.resolve(entry["name"], type=etype)
    _save(path, data, _load_jsonl(gold_path), registry)
