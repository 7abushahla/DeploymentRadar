"""Per-field precision, recall and F1 of tagger output against gold labels."""

from __future__ import annotations

from pipeline.entities import Registry
from pipeline.text import compact

SCORED_ROLES = ("deployed-on", "compared-against")


def _key(entry: dict) -> str:
    return entry.get("entity_id") or "name:" + compact(entry.get("name", ""))


def _app_key(entry: dict) -> str:
    """Applications outside the registry compare as one "other" bucket: free-text task names vary between runs."""
    return entry.get("entity_id") or "other"


def _prf(tp: int, fp: int, fn: int, n: int) -> dict:
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f1 = 2 * p * r / (p + r) if p is not None and r is not None and p + r else (0.0 if (p == 0 or r == 0) else None)
    return {"tp": tp, "fp": fp, "fn": fn, "p": p, "r": r, "f1": f1, "n": n}


def _ancestors(registry: Registry, key: str) -> list[str]:
    if key.startswith("name:"):
        return []
    try:
        return registry.ancestors(key)
    except KeyError:
        return []


def _match_platforms(pred: list[dict], gold: list[dict], registry: Registry,
                     roles: tuple[str, ...] = SCORED_ROLES) -> tuple[int, int, int]:
    gold_pairs = [(_key(g), g["role"]) for g in gold if g["role"] in roles]
    pred_pairs = [(_key(p), p["role"]) for p in pred if p["role"] in roles]
    gold_pairs, pred_pairs = list(dict.fromkeys(gold_pairs)), list(dict.fromkeys(pred_pairs))
    unmatched = list(gold_pairs)
    tp = 0
    # exact matches first, then a part against a family-only gold entry
    remaining = []
    for pair in pred_pairs:
        if pair in unmatched:
            unmatched.remove(pair)
            tp += 1
        else:
            remaining.append(pair)
    fp = 0
    for key, role in remaining:
        hit = None
        for gkey, grole in unmatched:
            if grole != role or gkey not in _ancestors(registry, key):
                continue
            has_part = any(r == role and gkey in _ancestors(registry, k) for k, r in gold_pairs)
            if not has_part:
                hit = (gkey, grole)
                break
        if hit:
            unmatched.remove(hit)
            tp += 1
        else:
            fp += 1
    return tp, fp, len(unmatched)


def _match_set(pred: set[str], gold: set[str]) -> tuple[int, int, int]:
    return len(pred & gold), len(pred - gold), len(gold - pred)


def score(preds: list[dict], golds: list[dict], registry: Registry) -> dict:
    by_id = {p["item_id"]: p for p in preds}
    totals = {f: [0, 0, 0, 0] for f in ("platform_role", "deployed_on", "application", "precision", "toolchain")}
    scope = [0, 0, 0]
    level_hits = level_n = 0
    items = untagged = 0
    for g in golds:
        pred = by_id.get(g["item"]["id"])
        if pred is None:
            continue
        items += 1
        tags = pred.get("tags") if pred.get("status") == "tagged" else None
        if tags is None:
            untagged += 1
        exp = g["expected"]
        t = tags or {}
        fields = {
            "platform_role": (exp.get("platforms"), None),
            "deployed_on": (exp.get("platforms"), None),
            "application": (exp.get("applications"), {_app_key(a) for a in t.get("applications", [])}),
            "precision": (exp.get("precision"), set(t.get("precision", []))),
            "toolchain": (exp.get("toolchains"), {_key(a) for a in t.get("toolchains", [])}),
        }
        for field, (gold_value, pred_set) in fields.items():
            if gold_value is None:
                continue
            if field == "platform_role":
                tp, fp, fn = _match_platforms(t.get("platforms", []), gold_value, registry)
            elif field == "deployed_on":
                tp, fp, fn = _match_platforms(t.get("platforms", []), gold_value, registry, ("deployed-on",))
            elif field == "precision":
                tp, fp, fn = _match_set(pred_set, set(gold_value))
            elif field == "application":
                tp, fp, fn = _match_set(pred_set, {_app_key(a) for a in gold_value})
            else:
                tp, fp, fn = _match_set(pred_set, {_key(a) for a in gold_value})
            acc = totals[field]
            acc[0] += tp; acc[1] += fp; acc[2] += fn; acc[3] += 1
        pred_scope = bool(t.get("in_scope")) if tags else False
        if exp["in_scope"] and pred_scope:
            scope[0] += 1
        elif not exp["in_scope"] and pred_scope:
            scope[1] += 1
        elif exp["in_scope"] and not pred_scope:
            scope[2] += 1
        if exp["in_scope"]:
            level_n += 1
            level_hits += int(bool(tags) and t.get("execution_level") == exp.get("execution_level"))
    out = {"items": items, "untagged": untagged}
    for field, (tp, fp, fn, n) in totals.items():
        out[field] = _prf(tp, fp, fn, n)
    out["in_scope"] = _prf(*scope, items)
    out["execution_level_accuracy"] = level_hits / level_n if level_n else None
    return out
