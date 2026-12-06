"""Assemble the Phase 0 report from the measurement and evaluation results.

python -m pipeline.measure.report > docs/phase0-report.md
"""

from __future__ import annotations

import json
from pathlib import Path

from pipeline.config import GATE

GATE_FIELDS = (("deployed_on", "deployed_on_f1", "deployed-on"), ("application", "application_f1", "application"))


def _f(x, digits=2) -> str:
    return "n/a" if x is None else f"{x:.{digits}f}"


def gate_line(scores: dict) -> str:
    missing, failed = [], []
    for field, key, label in GATE_FIELDS:
        f1 = (scores.get(field) or {}).get("f1")
        if f1 is None:
            missing.append(label)
        elif f1 < GATE[key]:
            failed.append(f"{label} {f1:.2f} < {GATE[key]:.2f}")
    if missing:
        return "not measured (" + ", ".join(missing) + ")"
    return "failed (" + "; ".join(failed) + ")" if failed else "passed"


def _load(path: Path) -> dict | None:
    return json.loads(path.read_text()) if path.exists() else None


def _volume(v: dict | None) -> list[str]:
    out = ["## 1. Volume", ""]
    if not v:
        return out + ["Not measured yet.", ""]
    out += [f"OpenAlex query: `{v['query']}`", "", "| Year | Works |", "|---|---|"]
    out += [f"| {y} | {n} |" for y, n in sorted(v["openalex_by_year"].items(), key=lambda kv: int(kv[0]))]
    if v.get("arxiv_by_year"):
        out += ["", f"arXiv query: `{v['arxiv_query']}`", "", "| Year | arXiv submissions |", "|---|---|"]
        out += [f"| {y} | {n} |" for y, n in sorted(v["arxiv_by_year"].items(), key=lambda kv: int(kv[0]))]
        out += ["", f"- arXiv backfill candidates, 2015 to 2026: {v['arxiv_backfill_items']}"]
    if v.get("s2_by_year"):
        out += ["", f"Semantic Scholar query: `{v['s2_query']}`", "", "| Year | Semantic Scholar papers |", "|---|---|"]
        out += [f"| {y} | {n} |" for y, n in sorted(v["s2_by_year"].items(), key=lambda kv: int(kv[0]))]
        out += ["", f"- Semantic Scholar backfill candidates, 2015 to 2026: {v['s2_backfill_items']}"]
    out += ["", f"- All-venue backfill candidates (OpenAlex titles and abstracts), 2015 to 2026: {v['backfill_items']}",
            f"- OpenAlex works in the last 7 days: {v['openalex_last_7_days']}",
            f"- arXiv submissions in the last 7 days ({', '.join(v['arxiv_categories'])}): {v['arxiv_weekly_pre']}, "
            f"of which {v['arxiv_weekly_post']} pass the keyword filter", ""]
    return out


def _quality(runs: list[dict]) -> list[str]:
    out = ["## 2. Tagger quality", "",
           "| Set | Input | Model | Prompt | Items | Untagged | Deployed-on F1 | Platform-role F1 | Application F1 | "
           "Precision F1 | Toolchain F1 | In-scope P / R | Execution level acc. | Gate |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    if not runs:
        return out + ["", "No evaluation runs yet.", ""]
    for r in sorted(runs, key=lambda r: (r["set"], r["input"], r["model"])):
        s = r["scores"]
        out.append(f"| {r['set']} | {r['input']} | {r['model']} | {r.get('prompt_version')} | {s['items']} | "
                   f"{s['untagged']} | {_f((s.get('deployed_on') or {}).get('f1'))} | "
                   f"{_f(s['platform_role']['f1'])} | {_f(s['application']['f1'])} | {_f(s['precision']['f1'])} | "
                   f"{_f(s['toolchain']['f1'])} | {_f(s['in_scope']['p'])} / {_f(s['in_scope']['r'])} | "
                   f"{_f(s['execution_level_accuracy'])} | {gate_line(s)} |")
    out += ["", f"Gate: deployed-on F1 >= {GATE['deployed_on_f1']:.2f} and application F1 >= "
                f"{GATE['application_f1']:.2f}. Full text is scored only on items with an arXiv version.", ""]
    return out


def _abstract_vs_fulltext(runs: list[dict]) -> list[str]:
    out = ["## 3. What abstracts miss", ""]
    pairs = {}
    for r in runs:
        if r["set"] == "gold":
            pairs.setdefault(r["model"], {})[r["input"]] = r
    rows = []
    for model, by_input in sorted(pairs.items()):
        if {"abstract", "fulltext"} <= set(by_input):
            a, f = by_input["abstract"]["scores"]["platform_role"], by_input["fulltext"]["scores"]["platform_role"]
            rows.append(f"| {model} | {_f(a['r'])} | {_f(f['r'])} |")
    if not rows:
        return out + ["Needs both an abstract and a full-text run on the gold set.", ""]
    return out + ["Platform-role recall (share of gold platform roles found).", "",
                  "| Model | Abstract | Full text |", "|---|---|---|"] + rows + [""]


def _affiliations(a: dict | None) -> list[str]:
    out = ["## 4. Affiliation coverage of fresh arXiv-only preprints", ""]
    if not a:
        return out + ["Not measured yet.", ""]
    return out + [f"Over {a['arxiv_only_works']} arXiv-only deployment works of the last {a['days']} days, "
                  f"{_f(a['with_institution'])} have at least one institution, {_f(a['with_ror'])} a ROR id and "
                  f"{_f(a['with_country'])} a country.", ""]


def _feeds(fd: dict | None) -> list[str]:
    out = ["## 5. Vendor feeds", ""]
    if not fd:
        return out + ["Not measured yet.", ""]
    out += [f"{fd['with_feed']} of {fd['total']} vendors expose a feed.", "",
            "| Vendor | Page | Feed | Found by | Entries | Newest |", "|---|---|---|---|---|---|"]
    for v in fd["vendors"]:
        out.append(f"| {v['name']} | {v['page_status']} | {v['feed_url'] or 'none'} | {v['method'] or ''} | "
                   f"{v['entries'] or ''} | {v['newest_entry'] or ''} |")
    return out + [""]


def _quota(q: dict | None) -> list[str]:
    out = ["## 6. Usage", ""]
    if not q or not q.get("by_run"):
        return out + ["Not measured yet.", ""]
    out += [f"At a nightly budget of {q['nightly_tokens']:,} tokens, a weekly flow of {q['weekly_post']} items and "
            f"{q['backfill_items']} backfill candidates:", "",
            "| Model / input | Mean input tokens | Mean output tokens | Items per night | Nights per week of flow | "
            "Nights for the backfill |", "|---|---|---|---|---|---|"]
    for key, r in sorted(q["by_run"].items()):
        out.append(f"| {key} | {r['mean_input']:.0f} | {r['mean_output']:.0f} | {r['items_per_night']} | "
                   f"{r['nights_weekly']} | {r['nights_backfill']} |")
    return out + [""]


def _recommendations(runs: list[dict]) -> list[str]:
    out = ["## 7. Recommendations", ""]
    gold = [r for r in runs if r["set"] == "gold"]
    passing = [r for r in gold if gate_line(r["scores"]) == "passed"]
    if not gold:
        return out + ["Pending the evaluation runs.", ""]
    if passing:
        best = min(passing, key=lambda r: r["totals"]["input_tokens"] / max(1, r["totals"]["tagged"]))
        out.append(f"- Cheapest configuration that passes the gate: {best['model']} on {best['input']} input.")
    else:
        out.append("- No configuration passes the gate yet. Before the backfill, revise the prompt, use full text, "
                   "or use the stronger model, then rerun the gold set.")
    out += ["- Go or no-go for the backfill is the author's decision on this report.", ""]
    return out


def render(results_dir: Path) -> str:
    results_dir = Path(results_dir)
    runs = [json.loads(p.read_text()) for p in sorted(results_dir.glob("*-p*.json"))
            if not p.name.startswith("measure-")]
    parts = ["# Phase 0 report", ""]
    parts += _volume(_load(results_dir / "measure-volume.json"))
    parts += _quality(runs)
    parts += _abstract_vs_fulltext(runs)
    parts += _affiliations(_load(results_dir / "measure-affiliations.json"))
    parts += _feeds(_load(results_dir / "measure-feeds.json"))
    parts += _quota(_load(results_dir / "measure-quota.json"))
    parts += _recommendations(runs)
    return "\n".join(parts)


def main() -> None:
    from pipeline.measure.common import RESULTS

    print(render(RESULTS))


if __name__ == "__main__":
    main()
