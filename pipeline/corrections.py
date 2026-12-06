"""Turn a correction issue (from the issue form) into an override file.

python -m pipeline.corrections   (reads the GitHub event at $GITHUB_EVENT_PATH; prints the override path or REJECTED)
"""

from __future__ import annotations

import json
import os
import re
import sys
from datetime import date
from pathlib import Path

import yaml

from pipeline.entities import Registry
from pipeline.overrides import OVERRIDES_ROOT, _same

ROLES = ("deployed-on", "compared-against", "mentioned")
LEVELS = ("measured-on-device", "ran-on-device-unmeasured", "vendor-simulator", "synthesis-only", "estimated", "none")
SAFE_ID = re.compile(r"^[a-z0-9][a-z0-9.\-]*$")
_EMPTY = {"", "_no response_", "none"}


def _sections(body: str) -> dict[str, str]:
    out, current = {}, None
    for line in body.splitlines():
        m = re.match(r"^###\s+(.*)$", line)
        if m:
            current = m.group(1).strip().lower()
            out[current] = ""
        elif current is not None:
            out[current] += line + "\n"
    return {k: v.strip() for k, v in out.items()}


def _platform_lines(text: str, registry: Registry) -> list[dict]:
    entries = []
    for line in text.splitlines():
        line = line.strip().strip("-* ").strip()
        if line.lower() in _EMPTY:
            continue
        name, _, role = line.rpartition(",")
        name, role = name.strip(), role.strip().lower()
        if not name or role not in ROLES:
            name, role = line, "deployed-on"
        eid = name if name in set(registry.ids()) else registry.resolve(name, "platform")
        entries.append({"name": registry.get(eid)["name"] if eid and eid == name else name, "entity_id": eid, "role": role})
    return entries


def parse_issue(body: str, registry: Registry) -> dict:
    s = _sections(body)
    note = s.get("note", "")
    checked = s.get("mark as checked", "").lower()
    scope = s.get("scope", "").lower()
    level = s.get("execution level", "").strip()
    return {
        "item_id": s.get("item id", "").strip(),
        "checked": True if checked == "yes" else False if checked == "no" else None,
        "scope": "in" if scope == "in scope" else "out" if scope == "out of scope" else None,
        "execution_level": level if level in LEVELS else None,
        "remove_platforms": _platform_lines(s.get("remove platforms", ""), registry),
        "add_platforms": _platform_lines(s.get("add platforms", ""), registry),
        "note": "" if note.lower() in _EMPTY else note,
    }


def apply_issue(event: dict, reviewers: list[str], root: Path, registry: Registry,
                known_ids: set[str] | None = None) -> Path | None:
    issue = event["issue"]
    login = issue["user"]["login"]
    if login not in reviewers:
        return None
    new = parse_issue(issue.get("body") or "", registry)
    iid = new["item_id"]
    if not SAFE_ID.match(iid) or (known_ids is not None and iid not in known_ids):
        return None
    path = Path(root) / f"{iid}.yaml"
    old = yaml.safe_load(path.read_text()) if path.exists() else {}
    merged = dict(old or {})
    merged.update(item_id=iid, reviewer=login, date=date.today().isoformat(), issue=issue["number"])
    if new["checked"] is not None:
        merged["checked"] = new["checked"]
    merged.setdefault("checked", False)
    sets = dict(merged.get("set") or {})
    if new["scope"] == "in":
        sets["in_scope"] = True
        merged["out_of_scope"] = False
    elif new["scope"] == "out":
        sets.pop("in_scope", None)
        merged["out_of_scope"] = True
    if new["execution_level"]:
        sets["execution_level"] = new["execution_level"]
    if sets:
        merged["set"] = sets
    adds, removes = list(merged.get("add_platforms") or []), list(merged.get("remove_platforms") or [])
    for a in new["add_platforms"]:  # the newer action wins
        removes = [r for r in removes if not _same(r, a, registry)]
        if not any(_same(x, a, registry) for x in adds):
            adds.append(a)
    for r in new["remove_platforms"]:
        adds = [a for a in adds if not _same(a, r, registry)]
        if not any(_same(x, r, registry) for x in removes):
            removes.append(r)
    merged["add_platforms"], merged["remove_platforms"] = adds, removes
    merged["note"] = "\n".join(filter(None, [old.get("note") if old else None, new["note"]]))
    Path(root).mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(merged, sort_keys=False, allow_unicode=True))
    return path


def main() -> None:
    from pipeline.config import REPO_ROOT
    from pipeline.store import load_all

    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    reviewers = yaml.safe_load((REPO_ROOT / "data" / "reviewers.yaml").read_text()) or []
    path = apply_issue(event, reviewers, OVERRIDES_ROOT, Registry.load(REPO_ROOT / "data" / "entities"),
                       known_ids=set(load_all()))
    print(path.relative_to(REPO_ROOT) if path else "REJECTED")
    sys.exit(0)


if __name__ == "__main__":
    main()
