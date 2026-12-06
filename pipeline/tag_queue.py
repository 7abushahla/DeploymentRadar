"""Tag stored items that have no tags yet, newest first, within a per-run cap. A usage limit ends the run cleanly.

python -m pipeline.tag_queue [--cap N] [--input abstract|fulltext] [--retag]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from pipeline import config
from pipeline.entities import Registry
from pipeline.store import load_all, save
from pipeline.tagger.client import ModelClient, ModelError, UsageLimitReached, get_client
from pipeline.tagger.tag import PROMPT_VERSION, tag_item


MAX_CONSECUTIVE_ERRORS = 5


def check_credentials() -> None:
    """In CI, refuse to start without the credential the backend needs (an empty token would fail every call)."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    need = "CLAUDE_CODE_OAUTH_TOKEN" if config.model_backend() == "cli" else "ANTHROPIC_API_KEY"
    if not os.environ.get(need, "").strip():
        sys.exit(f"{need} is not set: see docs/operations.md (one-time setup)")


def exit_code(report: dict) -> int:
    return 1 if report.get("stopped") == "errors" else 0


def _queue(items: dict[str, dict], retag: bool) -> list[dict]:
    todo = [it for it in items.values()
            if not it.get("tags") or (retag and (it.get("provenance") or {}).get("prompt_version") != PROMPT_VERSION)]
    return sorted(todo, key=lambda it: (it["date"], it["id"]), reverse=True)


def run_queue(items_root: Path, client: ModelClient, registry: Registry, model: str, cap: int,
              input_mode: str = "abstract", retag: bool = False,
              fetch_fulltext: Callable[[str], str | None] | None = None, time_budget_s: float | None = None,
              clock: Callable[[], float] = time.monotonic) -> dict:
    queue = _queue(load_all(items_root), retag)
    start = clock()
    consecutive = 0
    report = {"queued": len(queue), "tagged": 0, "untagged": 0, "remaining": 0, "stopped": "done",
              "input_tokens": 0, "output_tokens": 0, "errors": []}
    done = 0
    for it in queue:
        if done >= cap:
            report["stopped"] = "cap"
            break
        if time_budget_s is not None and clock() - start > time_budget_s:
            report["stopped"] = "time"
            break
        text, mode = None, "abstract"
        if input_mode == "fulltext" and fetch_fulltext and (it.get("ids") or {}).get("arxiv"):
            text = fetch_fulltext(it["ids"]["arxiv"])
            mode = "fulltext" if text else mode
        if not text:
            text, mode = (it["abstract"], "abstract") if it.get("abstract") else (it["title"], "title")
        try:
            r = tag_item(it, text, mode, client, registry, model)
        except UsageLimitReached:
            report["stopped"] = "usage-limit"
            break
        except ModelError as exc:
            report["untagged"] += 1
            report["errors"].append(f"{it['id']}: {exc}")
            done += 1
            consecutive += 1
            if consecutive >= MAX_CONSECUTIVE_ERRORS:  # a broken token or CLI, not a bad item
                report["stopped"] = "errors"
                break
            continue
        consecutive = 0
        done += 1
        report["input_tokens"] += r.usage[0] or 0
        report["output_tokens"] += r.usage[1] or 0
        if r.status != "tagged":
            report["untagged"] += 1
            report["errors"].append(f"{it['id']}: {r.error}")
            continue
        it = dict(it, tags=r.tags, provenance=r.provenance)
        if mode == "title":
            it["low_confidence"] = True
        save(items_root, it)
        report["tagged"] += 1
    report["remaining"] = len(queue) - report["tagged"]
    return report


def main() -> None:
    from pipeline.eval.run import _fulltext_fetcher
    from pipeline.store import ITEMS_ROOT

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cap", type=int, default=config.TAG_CAP_PER_RUN)
    ap.add_argument("--input", choices=["abstract", "fulltext"], default="abstract")
    ap.add_argument("--model", default=config.TAG_MODEL)
    ap.add_argument("--retag", action="store_true")
    ap.add_argument("--time-budget-min", type=float, default=150.0)
    args = ap.parse_args()
    check_credentials()
    fetch = _fulltext_fetcher(config.REPO_ROOT / "eval" / "cache" / "fulltext") if args.input == "fulltext" else None
    report = run_queue(ITEMS_ROOT, get_client(), Registry.load(config.REPO_ROOT / "data" / "entities"), args.model,
                       args.cap, args.input, args.retag, fetch, time_budget_s=args.time_budget_min * 60)
    now = datetime.now(timezone.utc)
    out = config.REPO_ROOT / "data" / "runs" / f"{now.date().isoformat()}-tag.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1))
    print(json.dumps({k: v for k, v in report.items() if k != "errors"}, indent=1), file=sys.stderr)
    sys.exit(exit_code(report))


if __name__ == "__main__":
    main()
