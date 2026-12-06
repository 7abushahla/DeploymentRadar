"""Text utilities: name normalization."""

from __future__ import annotations

import html
import re

_SEPARATORS = re.compile(r"[-_/.]+")
_SPACES = re.compile(r"\s+")
_BOARD_WORDS = ("ev kit", "eval board", "dev kit", "evkit", "devkit", "evk", "board", "kit")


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


def from_inverted_index(idx: dict[str, list[int]] | None) -> str:
    """Rebuild an abstract from OpenAlex's inverted index (word -> positions)."""
    if not idx:
        return ""
    positions = {pos: word for word, places in idx.items() for pos in places}
    return " ".join(positions[i] for i in sorted(positions))


_JATS_TITLE = re.compile(r"<jats:title>.*?</jats:title>", re.DOTALL)
_TAGS = re.compile(r"<[^>]+>")


def strip_jats(s: str | None) -> str:
    """Plain text from a Crossref JATS abstract."""
    if not s:
        return ""
    s = _JATS_TITLE.sub(" ", s)
    s = _TAGS.sub(" ", s)
    s = html.unescape(s)
    s = _SPACES.sub(" ", s).strip()
    return re.sub(r"\s+([.,;:!?])", r"\1", s)
