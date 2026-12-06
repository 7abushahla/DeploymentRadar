"""Text utilities: name normalization."""

from __future__ import annotations

import re

_SEPARATORS = re.compile(r"[-_/.]+")
_SPACES = re.compile(r"\s+")
_BOARD_WORDS = ("ev kit", "eval board", "dev kit", "evkit", "devkit", "board", "kit")


def normalize(name: str) -> str:
    """Casefold, map separators to spaces, collapse spaces, drop a trailing board word."""
    s = _SEPARATORS.sub(" ", name.casefold())
    s = _SPACES.sub(" ", s).strip()
    for word in _BOARD_WORDS:
        if s.endswith(" " + word):
            s = s[: -len(word) - 1].rstrip()
            break
    return s


def compact(name: str) -> str:
    """Normalized name with spaces removed, for a second matching pass."""
    return normalize(name).replace(" ", "")
