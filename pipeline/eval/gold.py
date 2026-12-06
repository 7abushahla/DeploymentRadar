"""Gold set from the two surveys, and a random sample of the filtered stream.

Labels are drafted by rules from each survey record's own fields (label_status "draft"); the author checks them
before any score counts. Fields the survey does not record are left null (unlabeled) and are not scored.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

import httpx

from pipeline.entities import Registry
from pipeline.filter import find_entities, load_terms, passes
from pipeline.sources import abstracts, arxiv, crossref, openalex

QUANT_APPS = {"keyword spotting": "kws", "har": "har", "speech": "speech", "image classification": "image-classification",
              "object detection": "object-detection", "anomaly detection": "anomaly-detection"}
DATASET_APPS = [("speech commands", "kws"), ("gsc", "kws"), ("keyword", "kws"), ("shd", "speech"), ("ssc", "speech"),
                ("spoken", "speech"), ("timit", "speech"), ("gesture", "gesture-dvs"), ("dvs", "gesture-dvs"),
                ("cifar", "image-classification"), ("imagenet", "image-classification"),
                ("mnist", "image-classification"), ("coco", "object-detection"), ("ecg", "ecg-biomedical"),
                ("eeg", "ecg-biomedical"), ("radar", "radar")]
DEVICE_KINDS = {"neuromorphic", "MCU", "NPU", "FPGA", "RISC-V"}
_COMPARATOR = re.compile(r"^\s*comparators?\s*:?\s*", re.IGNORECASE)


def _split(value: str | None, seps: str = r";|,") -> list[str]:
    return [p.strip() for p in re.split(seps, value or "") if p.strip()]


def _named(reg: Registry, eid: str) -> dict:
    return {"name": reg.get(eid)["name"], "entity_id": eid}


def _precision(bit_widths: list[str]) -> list[str]:
    out = []
    for b in bit_widths:
        low = b.lower()
        bucket = ("int8" if "int8" in low else "fp16-or-higher" if "fp" in low else
                  "binary-ternary" if ("binary" in low or "ternary" in low or low in ("int1", "1-bit")) else
                  "int4-or-mixed" if (re.search(r"int[2-4]", low) or "mixed" in low) else None)
        if bucket and bucket not in out:
            out.append(bucket)
    return out


# ---------- quantization survey ----------

def quant_papers(review_dir: Path, refs: dict[str, dict]) -> list[dict]:
    with (Path(review_dir) / "extraction_D.csv").open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    papers: dict[str, dict] = {}
    for row in rows:
        key = row["bibkey"]
        p = papers.setdefault(key, {"bibkey": key, "devices": [], "categories": [], "bit_widths": [], "frameworks": [],
                                    "measured": False, "notes": [], **{k: refs.get(key, {}).get(k, "")
                                                                       for k in ("title", "doi", "arxiv", "year")}})
        for field, col, seps in (("devices", "devices", r";"), ("categories", "category", r";"),
                                 ("bit_widths", "bit_width", r";"), ("frameworks", "framework", r";|,")):
            for v in _split(row.get(col), seps):
                if v not in p[field]:
                    p[field].append(v)
        if any((row.get(c) or "").strip() for c in ("power_mw", "energy_mj", "latency_ms")):
            p["measured"] = True
        if row.get("source_loc"):
            p["notes"].append(row["source_loc"])
    return list(papers.values())


def draft_quant(paper: dict, reg: Registry) -> dict:
    platforms, seen = [], set()
    for name in paper["devices"]:
        ids = [reg.resolve(name, "platform")] if reg.resolve(name, "platform") else find_entities(name, reg)
        if not ids:
            platforms.append({"name": name, "entity_id": None, "role": "deployed-on"})
        for eid in ids:
            if eid not in seen:
                seen.add(eid)
                platforms.append({**_named(reg, eid), "role": "deployed-on"})
    apps = [QUANT_APPS[c.lower()] for c in paper["categories"] if c.lower() in QUANT_APPS]
    tools = sorted({t for t in (reg.resolve(f, "toolchain") for f in paper["frameworks"]) if t})
    return {
        "in_scope": True,
        "execution_level": "measured-on-device" if paper["measured"] else "ran-on-device-unmeasured",
        "platforms": platforms,
        "applications": [_named(reg, a) for a in dict.fromkeys(apps)] or None,
        "precision": _precision(paper["bit_widths"]) or None,
        "toolchains": [_named(reg, t) for t in tools] or None,
    }


# ---------- neuromorphic survey ----------

def neuro_papers(neuro_data: Path) -> list[dict]:
    return json.loads((Path(neuro_data) / "evidence-papers.json").read_text())["papers"]


def draft_neuro(paper: dict, reg: Registry) -> dict:
    kind = paper.get("target_kind") or "none"
    hw = paper.get("target_hardware") or ""
    out_of_scope = kind in ("GPU", "CPU") or (kind == "none") or hw.strip().lower().startswith("none")
    if out_of_scope:
        return {"in_scope": False, "execution_level": "none", "platforms": [], "applications": None,
                "precision": None, "toolchains": None}
    platforms, seen = [], set()
    for segment in _split(hw, r";"):
        role = "compared-against" if _COMPARATOR.match(segment) else "deployed-on"
        segment = _COMPARATOR.sub("", segment)
        ids = find_entities(segment, reg)
        if not ids:
            name = re.sub(r"\(.*?\)", "", segment).strip(" ,") or segment
            platforms.append({"name": name, "entity_id": None, "role": role})
        for eid in ids:
            if (eid, role) not in seen:
                seen.add((eid, role))
                platforms.append({**_named(reg, eid), "role": role})
    text = f"{hw} {paper.get('target_qualifier') or ''}".lower()
    measured = bool((paper.get("what_was_measured") or "").strip())
    if kind == "simulator":
        level = "vendor-simulator"
    elif "synthesis" in text and "physical" not in text and "deployment" not in text:
        level = "synthesis-only"
    elif kind in DEVICE_KINDS:
        level = "measured-on-device" if measured else "ran-on-device-unmeasured"
    else:
        level = "estimated"
    apps = []
    for ds in paper.get("datasets") or []:
        for needle, app in DATASET_APPS:
            if needle in ds.lower() and app not in apps:
                apps.append(app)
                break
    tools = sorted({t for t in (reg.resolve(x, "toolchain") for x in _split(paper.get("toolchain"), r"\+|,|;|->|/"))
                    if t})
    return {
        "in_scope": True,
        "execution_level": level,
        "platforms": platforms,
        "applications": [_named(reg, a) for a in apps] or None,
        "precision": None,
        "toolchains": [_named(reg, t) for t in tools] or None,
    }


# ---------- locating the papers ----------

def _arxiv_from_url(url: str | None) -> str | None:
    m = re.search(r"arxiv\.org/(?:abs|pdf)/([0-9]{4}\.[0-9]{4,5})", url or "")
    return m.group(1) if m else None


def _doi_from_url(url: str | None) -> str | None:
    m = re.search(r"doi\.org/(10\.[^\s?#]+)", url or "")
    return m.group(1) if m else None


def locate(client: httpx.Client, title: str, doi: str | None, arxiv_id: str | None, year: str | int | None,
           source_id: str) -> dict:
    """An item for a survey paper: arXiv by id, else Crossref by DOI or title, else arXiv by title, else bare."""
    item = None
    if arxiv_id:
        item = arxiv.by_id(client, arxiv_id)
    if item is None:
        meta = crossref.lookup(client, doi=doi or None, title=None if doi else title)
        if meta and meta.get("doi"):
            item = {"id": openalex.item_id(meta["doi"], None, None), "kind": "paper", "title": meta["title"] or title,
                    "authors": meta["authors"], "date": meta["date"], "url": f"https://doi.org/{meta['doi']}",
                    "venue": meta["venue"], "ids": {"doi": meta["doi"], "arxiv": None, "openalex": None},
                    "institutions": [], "abstract": meta["abstract"],
                    "abstract_source": "crossref" if meta["abstract"] else "none", "low_confidence": False}
    if item is None and not arxiv_id:
        item = arxiv.find_by_title(client, title)
    if item is None:
        item = {"id": f"survey-{source_id}", "kind": "paper", "title": title, "authors": [],
                "date": f"{int(year) if str(year or '').isdigit() else 1900}-01-01", "url": None, "venue": None,
                "ids": {"doi": doi or None, "arxiv": arxiv_id, "openalex": None}, "institutions": [],
                "abstract": None, "abstract_source": "none", "low_confidence": True}
    return abstracts.fill(item, client)


def build_gold(quant_review: Path, quant_refs: Path, neuro_data: Path, client: httpx.Client, reg: Registry,
               log=print) -> list[dict]:
    refs = {r["key"]: r for r in json.loads(Path(quant_refs).read_text())["refs"]}
    records = []
    for p in quant_papers(quant_review, refs):
        item = locate(client, p["title"], p["doi"] or None, p["arxiv"] or None, p["year"], p["bibkey"])
        records.append({"item": item, "expected": draft_quant(p, reg), "label_status": "draft",
                        "label_source": "quant-survey", "source_ref": p["bibkey"]})
        log(f"quant {p['bibkey']}: {item['id']} abstract={item['abstract_source']}")
    for p in neuro_papers(neuro_data):
        url = p.get("url")
        item = locate(client, p["title"], _doi_from_url(url), _arxiv_from_url(url), p.get("year"), p["id"])
        records.append({"item": item, "expected": draft_neuro(p, reg), "label_status": "draft",
                        "label_source": "neuro-survey", "source_ref": p["id"]})
        log(f"neuro {p['id']}: {item['id']} abstract={item['abstract_source']}")
    return records


STREAM_QUERY = ('microcontroller OR neuromorphic OR "edge device" OR tinyml OR "on-device" OR "spiking neural network" '
                'OR "edge AI" OR FPGA OR NPU')


def sample_stream(client: httpx.Client, reg: Registry, terms: list[str], n: int = 100, seed: int = 42,
                  pool: int = 1600) -> list[dict]:
    """A seeded random sample of 2024 to 2026 OpenAlex works that pass the filter, labels to be drafted."""
    from pipeline.http import get_json

    params = openalex._params(search=STREAM_QUERY, filter="from_publication_date:2024-01-01,"
                              "to_publication_date:2026-12-31,type:article|preprint|conference-paper",
                              sample=pool, seed=seed, per_page=200)
    works = []
    for page in range(1, pool // 200 + 1):
        data = get_json(client, f"{openalex.BASE}/works", {**params, "page": page}, min_interval=openalex.MIN_INTERVAL)
        works.extend(data.get("results", []))
    records = []
    for work in works:
        item = openalex.to_item(work)
        if not passes(f"{item['title']} {item['abstract'] or ''}", reg, terms).passed:
            continue
        records.append({"item": abstracts.fill(item, client), "expected": None, "label_status": "draft",
                        "label_source": "stream", "source_ref": item["ids"]["openalex"]})
        if len(records) >= n:
            break
    return records


def main() -> None:
    from pipeline.config import REPO_ROOT
    from pipeline.http import make_client

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("what", choices=["gold", "stream"])
    ap.add_argument("--quant-review", type=Path, default=Path.home() / "Documents/GitHub/QuantizationSurveyResponse/review")
    ap.add_argument("--quant-refs", type=Path, default=Path.home() / "Documents/GitHub/QuantizationSurvey/data/references.json")
    ap.add_argument("--neuro-data", type=Path, default=Path.home() / "Documents/GitHub/NeuromorphicSurvey/data")
    args = ap.parse_args()
    reg = Registry.load(REPO_ROOT / "data" / "entities")
    client = make_client()
    if args.what == "gold":
        records, out = build_gold(args.quant_review, args.quant_refs, args.neuro_data, client, reg), "gold.jsonl"
    else:
        records = sample_stream(client, reg, load_terms(REPO_ROOT / "data" / "filter_terms.txt"))
        out = "stream_sample.jsonl"
    path = REPO_ROOT / "eval" / "gold" / out
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records))
    print(f"{len(records)} records -> {path}")


if __name__ == "__main__":
    main()
