"""Precomputed numbers for the home page panels and the feed.

Shares use as denominator the in-scope papers that ran on a physical device (config.SHARE_LEVELS) in the same window.
Only deployed-on platforms count, and a part also counts toward each of its families.

python -m pipeline.aggregate
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from pipeline import config
from pipeline.entities import Registry
from pipeline.overrides import effective

AGG_ROOT = config.REPO_ROOT / "data" / "aggregates"
GROUPS = {"all": None, "conventional": {"mcu", "mcu-npu", "edge-npu", "fpga", "other-edge"},
          "neuromorphic": {"neuromorphic"}}
WINDOWS = {"12m": 365, "3y": 3 * 365, "all": None}


def _d(s: str) -> date:
    return date.fromisoformat(s[:10])


def _in_population(item: dict) -> bool:
    t = item.get("tags") or {}
    return bool(t.get("in_scope")) and t.get("execution_level") in config.SHARE_LEVELS


def _platforms(item: dict, registry: Registry, classes: set[str] | None = None) -> set[str]:
    out: set[str] = set()
    known = registry._entities  # noqa: SLF001
    for p in (item.get("tags") or {}).get("platforms", []):
        eid = p.get("entity_id")
        if p.get("role") != "deployed-on" or not eid:
            continue
        if classes is not None and (eid not in known or known[eid].get("class") not in classes):
            continue
        out.add(eid)
        if eid in known:
            out.update(registry.ancestors(eid))
    return out


def _classes(item: dict, registry: Registry, classes: set[str] | None = None) -> set[str]:
    out = set()
    known = registry._entities  # noqa: SLF001 - membership test without rebuilding the id list
    for p in (item.get("tags") or {}).get("platforms", []):
        eid = p.get("entity_id")
        if p.get("role") == "deployed-on" and eid and eid in known:
            cls = registry.get(eid).get("class")
            if cls and (classes is None or cls in classes):
                out.add(cls)
    return out


def _share(n: int, pop: int) -> float | None:
    return n / pop if pop else None


def aggregate(items: dict[str, dict], overrides: dict[str, dict], registry: Registry, today: date,
              group: str = "all", window_days: int | None = 365, coverage_start: date | None = None) -> dict[str, dict]:
    """Panels for one filter combination: a platform group (all, conventional, neuromorphic) and a time window
    (days, or None for all time) used by the leaderboard, heatmap and toolchains."""
    gc = GROUPS[group]
    eff, warnings = {}, []
    for iid, it in items.items():
        e, w = effective(it, overrides.get(iid), registry)
        eff[iid] = e
        warnings += w
    tagged = [e for e in eff.values() if e.get("tags")]
    pop = [e for e in tagged if _in_population(e) and (gc is None or _classes(e, registry, gc))]
    ids = set(registry.ids())
    parents = {registry.get(c).get("parent") for c in ids} - {None}

    # papers per year by platform class
    per_year: dict[str, Counter] = defaultdict(Counter)
    population: Counter = Counter()
    for e in pop:
        y = e["date"][:4]
        population[y] += 1
        for cls in _classes(e, registry, gc):
            per_year[y][cls] += 1
    per_year_class = {"population": dict(population), "counts": {y: dict(c) for y, c in per_year.items()},
                      "shares": {y: {k: _share(v, population[y]) for k, v in c.items()} for y, c in per_year.items()},
                      "year_to_date": str(today.year)}

    # leaderboard: last 12 months against the 12 before
    if window_days is None:
        cur, prev = [e for e in pop if _d(e["date"]) <= today], []
    else:
        cur_start, prev_start = today - timedelta(days=window_days), today - timedelta(days=2 * window_days)
        cur = [e for e in pop if cur_start < _d(e["date"]) <= today]
        prev = [e for e in pop if prev_start < _d(e["date"]) <= cur_start]
    cur_c = Counter(p for e in cur for p in _platforms(e, registry, gc))
    prev_c = Counter(p for e in prev for p in _platforms(e, registry, gc))
    rows = []
    for eid, n in cur_c.most_common():
        share = _share(n, len(cur))
        prev_share = _share(prev_c.get(eid, 0), len(prev)) if window_days is not None else None
        ent = registry.get(eid) if eid in ids else {"name": eid, "class": None}
        rows.append({"entity_id": eid, "name": ent["name"], "class": ent.get("class"), "count": n, "share": share,
                     "prev_share": prev_share,
                     "delta_pts": None if share is None or prev_share is None else 100 * (share - prev_share),
                     "family": eid in parents})
    rows.sort(key=lambda r: (-r["count"], r["name"]))
    leaderboard = {"population": len(cur), "prev_population": len(prev), "rows": rows[:15]}

    # application by class
    heat: dict[str, Counter] = defaultdict(Counter)
    for e in cur:
        for a in (e["tags"].get("applications") or []):
            key = a.get("entity_id") or a.get("name")
            for cls in _classes(e, registry, gc):
                heat[key][cls] += 1
    heatmap = {"counts": {k: dict(v) for k, v in heat.items()}}

    # precision per year
    prec: dict[str, Counter] = defaultdict(Counter)
    for e in pop:
        for b in e["tags"].get("precision") or []:
            prec[e["date"][:4]][b] += 1
    precision_by_year = {"counts": {y: dict(c) for y, c in prec.items()},
                         "shares": {y: {b: _share(n, population[y]) for b, n in c.items()} for y, c in prec.items()}}

    # toolchains over the last 12 months
    tc = Counter(t.get("entity_id") or t.get("name") for e in cur for t in e["tags"].get("toolchains") or [])
    toolchains = {"population": len(cur), "rows": [
        {"id": k, "name": registry.get(k)["name"] if k in ids else k, "count": n, "share": _share(n, len(cur))}
        for k, n in tc.most_common(15)]}

    # headline numbers
    week = [e for e in tagged if e["tags"].get("in_scope") and today - timedelta(days=7) < _d(e["date"]) <= today]
    month = [e for e in tagged if e["tags"].get("in_scope") and today - timedelta(days=28) < _d(e["date"]) <= today]
    first_seen: dict[str, date] = {}
    for e in sorted((x for x in tagged if x["tags"].get("in_scope")), key=lambda x: x["date"]):
        for p in (e["tags"].get("platforms") or []):
            if p.get("role") == "deployed-on" and p.get("entity_id"):
                first_seen.setdefault(p["entity_id"], _d(e["date"]))
    covered = lambda days: coverage_start is None or coverage_start <= today - timedelta(days=days)  # noqa: E731
    new_platforms = sorted(k for k, d0 in first_seen.items() if d0 > today - timedelta(days=90)) if covered(90) else []
    kpi = {"papers_this_week": len(week), "four_week_mean": len(month) / 4 if covered(28) else None,
           "new_platforms_90d": len(new_platforms) if covered(90) else None, "new_platforms": new_platforms,
           "active_groups_12m": None, "coverage_start": coverage_start.isoformat() if coverage_start else None}

    def brief(e: dict) -> dict:
        t = e.get("tags") or {}
        return {"id": e["id"], "title": e["title"], "date": e["date"], "venue": e.get("venue"),
                "in_scope": t.get("in_scope"), "level": t.get("execution_level"),
                "platforms": [{"name": p["name"], "entity_id": p.get("entity_id"), "role": p["role"]}
                              for p in t.get("platforms", [])],
                "applications": [a.get("entity_id") or a["name"] for a in t.get("applications", [])],
                "precision": t.get("precision", []), "review": e["review"], "low_confidence": e.get("low_confidence"),
                "tagged": bool(t)}

    newest = sorted(eff.values(), key=lambda x: (x["date"], x["id"]), reverse=True)
    new_papers = {"items": [brief(e) for e in newest if (e.get("tags") or {}).get("in_scope")][:50]}
    feed_index = {"items": [brief(e) for e in newest if (e.get("tags") or {}).get("in_scope")]}
    feed_all = {"items": [brief(e) for e in newest]}
    entities = {eid: {"name": registry.get(eid)["name"], "class": registry.get(eid).get("class"),
                      "parent": registry.get(eid).get("parent"), "type": registry.get(eid)["type"]}
                for eid in ids if registry.get(eid)["type"] in ("platform", "toolchain", "application")}
    meta = {"group": group, "window_days": window_days, "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "today": today.isoformat(),
            "items": len(items), "tagged": len(tagged), "in_scope": sum(1 for e in tagged if e["tags"].get("in_scope")),
            "population": len(pop), "checked": sum(1 for e in eff.values() if e["review"] == "checked"),
            "prompt_versions": dict(Counter((e.get("provenance") or {}).get("prompt_version") for e in tagged)),
            "publish_trends": config.PUBLISH_TRENDS, "override_warnings": warnings}
    return {"kpi": kpi, "per_year_class": per_year_class, "leaderboard": leaderboard, "heatmap": heatmap,
            "precision_by_year": precision_by_year, "toolchains": toolchains, "new_papers": new_papers,
            "feed_index": feed_index, "feed_all": feed_all, "entities": entities, "meta": meta}


def variants(items, overrides, registry, today, coverage_start: date | None = None) -> dict[str, dict[str, dict]]:
    """Every filter combination of the home page, keyed "<group>-<window>"."""
    return {f"{g}-{w}": aggregate(items, overrides, registry, today, g, days, coverage_start)
            for g in GROUPS for w, days in WINDOWS.items()}


def write(aggregates: dict[str, dict], root: Path = AGG_ROOT) -> None:
    root.mkdir(parents=True, exist_ok=True)
    for name, data in aggregates.items():
        (root / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))


def main() -> None:
    from pipeline.overrides import load_overrides
    from pipeline.store import load_all

    reg = Registry.load(config.REPO_ROOT / "data" / "entities")
    today = datetime.now(timezone.utc).date()
    items, overrides = load_all(), load_overrides()
    cov = config.REPO_ROOT / "data" / "coverage.json"
    coverage_start = date.fromisoformat(json.loads(cov.read_text())["start"]) if cov.exists() else today
    for key, agg in variants(items, overrides, reg, today, coverage_start).items():
        shared = {k: agg.pop(k) for k in ("feed_index", "feed_all", "entities")}
        write(agg, AGG_ROOT / key)
    write(shared, AGG_ROOT)
    print(json.dumps(agg["meta"], indent=1))


if __name__ == "__main__":
    main()
