"""Where the tagger and the labels disagree, as a table for a person to decide, and a file to apply the verdicts.

python -m pipeline.eval.disputes <result file> [<result file> ...]   (writes eval/gold/DISPUTES.md and disputes.json)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from pipeline.entities import Registry
from pipeline.eval.score import _ancestors, _key


def disputes(results: list[dict], golds: dict[str, dict], registry: Registry) -> list[dict]:
    rows, seen = [], set()
    for res in results:
        for pred in res["predictions"]:
            g = golds.get(pred["item_id"])
            t = pred.get("tags") or {}
            if not g or not t:
                continue
            exp = g["expected"]
            gold_dep = {_key(p): p for p in exp["platforms"] if p["role"] == "deployed-on"}
            pred_dep = {_key(p): p for p in t.get("platforms", []) if p["role"] == "deployed-on"}

            def covered(k, pool):
                return k in pool or any(k in _ancestors(registry, pk) or pk in _ancestors(registry, k) for pk in pool)

            cand = [("model added", "deployed-on platform", p["name"], k, p.get("evidence", ""))
                    for k, p in pred_dep.items() if not covered(k, gold_dep)]
            cand += [("label only", "deployed-on platform", p["name"], k, "")
                     for k, p in gold_dep.items() if not covered(k, pred_dep) and res["input"] == "fulltext"]
            if exp.get("applications") is not None:
                gapp = {_key(a): a for a in exp["applications"]}
                papp = {_key(a): a for a in t.get("applications", [])}
                cand += [("model added", "application", a["name"], k, a.get("evidence", ""))
                         for k, a in papp.items() if k not in gapp]
                cand += [("label only", "application", a["name"], k, "")
                         for k, a in gapp.items() if k not in papp and res["input"] == "fulltext"]
            for kind, field, name, key, evidence in cand:
                uid = (pred["item_id"], field, key)
                if uid in seen:
                    continue
                seen.add(uid)
                rows.append({"n": len(rows) + 1, "item_id": pred["item_id"], "title": g["item"]["title"],
                             "url": g["item"].get("url"), "kind": kind, "field": field, "name": name, "key": key,
                             "evidence": evidence, "input": res["input"]})
    return rows


def render(rows: list[dict]) -> str:
    out = ["# Disputed labels", "",
           "Each row is a disagreement between the tagger (Sonnet 5.5, prompt version 2) and the drafted labels.",
           "\"model added\" means the tagger found it and the label lacks it; \"label only\" means the label has it and the",
           "tagger, reading the full text, did not. Answer each row Y (the row's claim is correct) or N, for example",
           "\"1 Y, 2 N, 3 Y\". Unanswered rows stay as they are.", "",
           "| # | Paper | Disagreement | Field | Value | Quote the tagger gave |", "|---|---|---|---|---|---|"]
    for r in rows:
        title = r["title"].replace("|", "/")[:90]
        paper = f"[{title}]({r['url']})" if r.get("url") else title
        quote = (r["evidence"] or "").replace("|", "/")[:160]
        out.append(f"| {r['n']} | {paper} | {r['kind']} | {r['field']} | {r['name']} | {quote} |")
    return "\n".join(out) + "\n"


def main() -> None:
    from pipeline.config import REPO_ROOT

    reg = Registry.load(REPO_ROOT / "data" / "entities")
    golds = {}
    for line in (REPO_ROOT / "eval" / "gold" / "gold.jsonl").read_text().splitlines():
        r = json.loads(line)
        golds[r["item"]["id"]] = r
    results = [json.loads(Path(p).read_text()) for p in sys.argv[1:]]
    rows = disputes(results, golds, reg)
    (REPO_ROOT / "eval" / "gold" / "DISPUTES.md").write_text(render(rows))
    (REPO_ROOT / "eval" / "gold" / "disputes.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    print(len(rows), "disputes")


if __name__ == "__main__":
    main()
