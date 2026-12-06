"""Shared pieces of the Phase 0 measurements."""

from __future__ import annotations

import json
from pathlib import Path

from pipeline.config import REPO_ROOT

RESULTS = REPO_ROOT / "eval" / "results"
ARXIV_CATEGORIES = ["cs.LG", "cs.AR", "cs.NE", "cs.CV", "eess.SP", "eess.AS", "cs.ET"]
# The deployment query used against OpenAlex (its search accepts OR between quoted phrases).
DEPLOYMENT_QUERY = ('(microcontroller OR mcu OR tinyml OR neuromorphic OR "edge device" OR "edge AI" OR "on-device" '
                    'OR "spiking neural network" OR "neural processing unit" OR fpga OR "embedded system") AND '
                    '("neural network" OR "deep learning" OR "machine learning" OR CNN OR SNN OR DNN OR inference)')


def write(name: str, data: dict, out_dir: Path = RESULTS) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"measure-{name}.json"
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False, default=str))
    return path
