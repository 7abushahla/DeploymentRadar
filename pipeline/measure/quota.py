"""Tokens per tagged item, items per night within a token budget, and nights for the weekly flow and the backfill.

python -m pipeline.measure.quota [--nightly-tokens N]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def estimate(result_files: list[Path], weekly_post: int, backfill_items: int, nightly_tokens: int = 2_000_000) -> dict:
    by_run = {}
    for path in result_files:
        data = json.loads(Path(path).read_text())
        usage = [p["usage"] for p in data.get("predictions", []) if p.get("usage") and p["usage"][0] is not None]
        if not usage:
            continue
        mean_in = sum(u[0] for u in usage) / len(usage)
        mean_out = sum(u[1] or 0 for u in usage) / len(usage)
        per_night = int(nightly_tokens // (mean_in + mean_out))
        key = f"{data['model']}/{data['input']}"
        by_run[key] = {"items": len(usage), "mean_input": mean_in, "mean_output": mean_out,
                       "items_per_night": per_night,
                       "nights_weekly": -(-weekly_post // per_night) if per_night else None,
                       "nights_backfill": -(-backfill_items // per_night) if per_night else None}
    return {"nightly_tokens": nightly_tokens, "weekly_post": weekly_post, "backfill_items": backfill_items,
            "by_run": by_run}


def main() -> None:
    from pipeline.measure.common import RESULTS, write

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--nightly-tokens", type=int, default=2_000_000)
    args = ap.parse_args()
    vol = json.loads((RESULTS / "measure-volume.json").read_text())
    files = sorted(p for p in RESULTS.glob("*-p*.json") if not p.name.startswith("measure-"))
    print(write("quota", estimate(files, vol["arxiv_weekly_post"], vol["backfill_items"], args.nightly_tokens)))


if __name__ == "__main__":
    main()
