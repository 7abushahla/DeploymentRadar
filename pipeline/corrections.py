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
from pipeline.overrides import OVERRIDES_ROOT

ROLES = ("deployed-on", "compared-against", "mentioned")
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
    return {
        "item_id": s.get("item id", "").strip(),
        "checked": s.get("mark as checked", "").lower() == "yes",
        "out_of_scope": s.get("out of scope", "").lower() == "yes",
        "remove_platforms": _platform_lines(s.get("remove platforms", ""), registry),
        "add_platforms": _platform_lines(s.get("add platforms", ""), registry),
        "note": "" if note.lower() in _EMPTY else note,
    }


def apply_issue(event: dict, reviewers: list[str], root: Path, registry: Registry) -> Path | None:
    issue = event["issue"]
    login = issue["user"]["login"]
    if login not in reviewers:
        return None
    new = parse_issue(issue.get("body") or "", registry)
    if not new["item_id"]:
        return None
    path = Path(root) / f"{new['item_id']}.yaml"
    old = yaml.safe_load(path.read_text()) if path.exists() else {}
    merged = {
        "item_id": new["item_id"], "reviewer": login, "date": date.today().isoformat(), "issue": issue["number"],
        "checked": new["checked"], "out_of_scope": new["out_of_scope"] or bool(old.get("out_of_scope") and not new["checked"]),
        "remove_platforms": (old.get("remove_platforms") or []) + new["remove_platforms"],
        "add_platforms": (old.get("add_platforms") or []) + new["add_platforms"],
        "note": "\n".join(filter(None, [old.get("note"), new["note"]])),
    }
    Path(root).mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(merged, sort_keys=False, allow_unicode=True))
    return path


def main() -> None:
    from pipeline.config import REPO_ROOT

    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    reviewers = yaml.safe_load((REPO_ROOT / "data" / "reviewers.yaml").read_text()) or []
    path = apply_issue(event, reviewers, OVERRIDES_ROOT, Registry.load(REPO_ROOT / "data" / "entities"))
    print(path.relative_to(REPO_ROOT) if path else "REJECTED")
    sys.exit(0)


if __name__ == "__main__":
    main()
