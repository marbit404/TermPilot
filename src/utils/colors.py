"""Severity -> rich color mapping."""

from __future__ import annotations

_COLORS: dict[str, str] = {
    "low": "green",
    "medium": "yellow",
    "high": "red",
    "critical": "bright_red",
}


def severity_color(level: str) -> str:
    """Return a rich-compatible color tag for the given severity level."""
    return _COLORS.get((level or "low").lower(), "white")


def severity_emoji(level: str) -> str:
    """Optional emoji decoration; safe for terminals without ANSI styling."""
    return {
        "low": "🟢",
        "medium": "🟡",
        "high": "🔴",
        "critical": "💥",
    }.get((level or "low").lower(), "•")
