"""Project-wide settings: models, gate thresholds, paths and environment lookups."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

REPO_ROOT = Path(__file__).resolve().parent.parent

TAG_MODEL = "claude-sonnet-5-5"
COMPARE_MODEL = "claude-haiku-5-5"

# Gate before the backfill (design, Section 8.6). The author may adjust.
GATE = {"platform_role_f1": 0.85, "application_f1": 0.80}

# Execution levels that count in the shares (design, Section 10, item 1).
SHARE_LEVELS = ("measured-on-device", "ran-on-device-unmeasured")

USER_AGENT = "DeploymentRadar/0.1"


def contact_email() -> str | None:
    """Contact address for polite API pools, from the environment only."""
    value = os.environ.get("RADAR_CONTACT_EMAIL", "").strip()
    return value or None


def model_backend() -> Literal["cli", "api"]:
    """Model backend: the Claude Code CLI (subscription) or the API (key)."""
    value = os.environ.get("RADAR_MODEL_BACKEND", "cli").strip() or "cli"
    if value not in ("cli", "api"):
        raise ValueError(f"RADAR_MODEL_BACKEND must be 'cli' or 'api', got {value!r}")
    return value  # type: ignore[return-value]
