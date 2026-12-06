"""Why platform-role tags miss or overshoot: a breakdown of false negatives and false positives by cause.

python -m pipeline.eval.errors <result file> [--set gold|stream]
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from pipeline.entities import Registry
from pipeline.eval.score import SCORED_ROLES, _ancestors, _key
from pipeline.filter import find_entities
from pipeline.text import compact, normalize


def _in_text(entry: dict, text: str, registry: Registry) -> bool:
    if entry.get("entity_id"):
        return entry["entity_id"] in find_entities(text, registry) or any(
            entry["entity_id"] in registry.ancestors(e) for e in find_entities(text, registry))
    return compact(entry["name"]) in compact(text) or normalize(entry["name"]) in normalize(text)


def platform_errors(preds: list[dict], golds: list[dict], registry: Registry) -> dict:
    by_id = {p["item_id"]: p for p in preds}
    fn_causes, fp_causes = Counter(), Counter()
    examples: dict[str, list] = {}
    for g in golds:
        pred = by_id.get(g["item"]["id"])
        if pred is None:
            continue
        tags = pred.get("tags") or {}
        gold = [e for e in g["expected"]["platforms"] if e["role"] in SCORED_ROLES]
        got = [e for e in tags.get("platforms", []) if e["role"] in SCORED_ROLES]
        gkeys = {(_key(e), e["role"]) for e in gold}
        pkeys = {(_key(e), e["role"]) for e in got}

        def covered(key, role, pool):
            return (key, role) in pool or any(r == role and k in _ancestors(registry, key) for k, r in pool)

        text = f"{g['item'].get('title') or ''} {g['item'].get('abstract') or ''}"
        for e in gold:
            k = _key(e)
            if covered(k, e["role"], pkeys) or any(r == e["role"] and k in _ancestors(registry, pk) for pk, r in pkeys):
                continue
            if any(pk == k for pk, _ in pkeys):
                cause = "role-mismatch"
            elif not g["item"].get("abstract"):
                cause = "no-abstract"
            elif not _in_text(e, text, registry):
                cause = "name-not-in-text"
            else:
                cause = "missed-in-text"
            fn_causes[cause] += 1
            examples.setdefault(f"fn:{cause}", []).append((g["item"]["id"], e["name"], e["role"]))
        for e in got:
            k = _key(e)
            if (k, e["role"]) in gkeys or any(r == e["role"] and gk in _ancestors(registry, k) for gk, r in gkeys):
                continue
            if any(gk == k for gk, _ in gkeys):
                cause = "role-mismatch"
            elif not g["expected"]["in_scope"]:
                cause = "out-of-scope-item"
            elif e.get("entity_id") is None:
                cause = "unresolved-name"
            else:
                cause = "extra-platform"
            fp_causes[cause] += 1
            examples.setdefault(f"fp:{cause}", []).append((g["item"]["id"], e["name"], e["role"]))
    return {"fn_causes": dict(fn_causes), "fp_causes": dict(fp_causes), "examples": examples}


def main() -> None:
    from pipeline.config import REPO_ROOT
    from pipeline.eval.run import SETS

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("result", type=Path)
    ap.add_argument("--examples", type=int, default=8)
    args = ap.parse_args()
    data = json.loads(args.result.read_text())
    golds = [json.loads(l) for l in (REPO_ROOT / SETS[data["set"]]).read_text().splitlines() if l.strip()]
    out = platform_errors(data["predictions"], golds, Registry.load(REPO_ROOT / "data" / "entities"))
    print(json.dumps({"fn_causes": out["fn_causes"], "fp_causes": out["fp_causes"]}, indent=1))
    for key, rows in sorted(out["examples"].items()):
        print(f"\n{key} ({len(rows)})")
        for row in rows[: args.examples]:
            print("  ", row)


if __name__ == "__main__":
    main()
