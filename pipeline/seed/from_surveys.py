"""Raw platform, toolchain and vendor names from the two surveys' extraction data."""

from __future__ import annotations

import argparse
import csv
import json
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

_SPLIT = re.compile(r"\s*(?:;|,|->)\s*")
_SKIP = ("none", "not found", "not stated", "--", "custom", "n/a")


@dataclass(frozen=True)
class SurveyPaths:
    quant_review: Path  # QuantizationSurveyResponse/review
    neuro_data: Path  # NeuromorphicSurvey/data


def _split(value: str | None) -> list[str]:
    if not value:
        return []
    parts = [p.strip().strip("\"'") for p in _SPLIT.split(value)]
    return [p for p in parts if p and not p.casefold().startswith(_SKIP)]


def _csv_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def extract_raw(paths: SurveyPaths) -> dict[str, list[str]]:
    found: dict[str, set[str]] = {"platform": set(), "toolchain": set(), "vendor": set()}
    for row in _csv_rows(paths.quant_review / "extraction_P.csv"):
        found["platform"].update(_split(row.get("name")))
    for row in _csv_rows(paths.quant_review / "extraction_D.csv"):
        found["platform"].update(_split(row.get("devices")))
        found["toolchain"].update(_split(row.get("framework")))
    papers_path = paths.neuro_data / "evidence-papers.json"
    if papers_path.exists():
        for paper in json.loads(papers_path.read_text()).get("papers", []):
            found["platform"].update(_split(paper.get("target_hardware")))
            found["toolchain"].update(_split(paper.get("toolchain")))
    caps_path = paths.neuro_data / "platform-capabilities.json"
    if caps_path.exists():
        for record in json.loads(caps_path.read_text()).get("records", []):
            found["vendor"].update(_split(record.get("manufacturer")))
            found["platform"].update(_split(record.get("platform_id")))
    return {k: sorted(v, key=str.casefold) for k, v in found.items()}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--quant-review", type=Path, required=True)
    ap.add_argument("--neuro-data", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    raw = extract_raw(SurveyPaths(args.quant_review, args.neuro_data))
    args.out.write_text(yaml.safe_dump(raw, sort_keys=False, allow_unicode=True))
    print({k: len(v) for k, v in raw.items()})


if __name__ == "__main__":
    main()
