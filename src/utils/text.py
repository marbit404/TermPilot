"""Lightweight text helpers — tokenization, normalization, fuzzy match."""

from __future__ import annotations

import re
from difflib import SequenceMatcher

_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9_-]*")
_NUM_RE = re.compile(r"\b\d+(?:\.\d+)?\b")
_QUOTED_RE = re.compile(r"\"([^\"]+)\"|'([^']+)'")
_PATH_RE = re.compile(r"(?:[~./]|[A-Za-z]:\\)?(?:[\w.\-]+/)+[\w.\-]+|\*\.[A-Za-z0-9]+|/[\w./\-]+|[\w.\-]+\.(?:py|js|ts|md|txt|log|json|yaml|yml|sh|conf|toml|ini|csv|tsv|html|css|java|go|rs|cpp|c|h|hpp)")

_STOPWORDS: frozenset[str] = frozenset({
    "a", "an", "the", "of", "in", "on", "at", "to", "for", "with", "by",
    "from", "into", "and", "or", "but", "is", "are", "was", "were", "be",
    "been", "being", "this", "that", "these", "those", "it", "its", "as",
    "than", "then", "so", "if", "i", "me", "my", "you", "your", "we",
    "our", "please", "kindly",
})


def tokenize(text: str) -> list[str]:
    """Lowercase word tokenization with stopword removal."""
    if not text:
        return []
    raw = _WORD_RE.findall(text.lower())
    return [tok for tok in raw if tok not in _STOPWORDS]


def normalize(text: str) -> str:
    """Trim, collapse whitespace, lowercase."""
    return re.sub(r"\s+", " ", (text or "").strip()).lower()


def fuzzy_ratio(a: str, b: str) -> float:
    """0..1 similarity using difflib's SequenceMatcher."""
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def extract_numbers(text: str) -> list[int]:
    """Pull integer-valued numbers out of *text*."""
    out: list[int] = []
    for raw in _NUM_RE.findall(text or ""):
        try:
            out.append(int(float(raw)))
        except ValueError:
            continue
    return out


def extract_quoted(text: str) -> list[str]:
    """Return content of single/double quoted spans."""
    return [d or s for d, s in _QUOTED_RE.findall(text or "")]


def extract_paths(text: str) -> list[str]:
    """Heuristic path/glob extraction. Conservative — false positives over misses."""
    return _PATH_RE.findall(text or "")


def keyword_overlap(needle_tokens: list[str], haystack_tokens: list[str]) -> int:
    """Count how many *needle_tokens* appear in *haystack_tokens*."""
    haystack = set(haystack_tokens)
    return sum(1 for tok in needle_tokens if tok in haystack)
