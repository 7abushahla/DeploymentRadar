"""A review table of drafted labels for the author to check.

python -m pipeline.eval.review   (writes eval/gold/REVIEW.md)
"""

from __future__ import annotations

import json
from pathlib import Path


def _cell(value) -> str:
    return "unlabeled" if value is None else (", ".join(value) if value else "none")


def _names(entries) -> list[str] | None:
    return None if entries is None else [e["name"] for e in entries]


def render_review(records: list[dict], heading: str) -> str:
    lines = [f"## {heading}", "",
             "| # | Source | Paper | Abstract | In scope | Execution level | Platforms (role) | Applications | "
             "Precision | Toolchains | Correction |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(records, 1):
        item, exp = r["item"], r["expected"] or {}
        title = item["title"].replace("|", "/")[:110]
        paper = f"[{title}]({item['url']})" if item.get("url") else title
        plats = "; ".join(f"{p['name']} ({p['role']})" for p in exp.get("platforms") or []) or "none"
        lines.append(f"| {i} | {r['label_source']} {r.get('source_ref') or ''} | {paper} | {item.get('abstract_source')} | "
                     f"{exp.get('in_scope')} | {exp.get('execution_level')} | {plats} | "
                     f"{_cell(_names(exp.get('applications')))} | {_cell(exp.get('precision'))} | "
                     f"{_cell(_names(exp.get('toolchains')))} |  |")
    return "\n".join(lines) + "\n"


def main() -> None:
    from pipeline.config import REPO_ROOT

    gold_dir = REPO_ROOT / "eval" / "gold"
    parts = ["# Labels to check", "",
             "Drafted labels for the tagger's evaluation. Mark corrections in the last column (or list them by row "
             "number). 'unlabeled' fields are not scored. Rows marked out of scope are negatives.", ""]
    for name, heading in (("gold.jsonl", "Gold set (from the two surveys)"),
                          ("stream_sample.jsonl", "Stream sample (random filtered works, 2024 to 2026)")):
        path = gold_dir / name
        if path.exists():
            records = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
            parts.append(render_review(records, heading))
    (gold_dir / "REVIEW.md").write_text("\n".join(parts))
    print(gold_dir / "REVIEW.md")


if __name__ == "__main__":
    main()
