"""PilotContext — shared mutable state passed between Modules.

Each Module reads what it needs and writes its own slice. The facade
(TermPilot) creates one context per ask() call, runs the pipeline, then
collapses the context into a CommandSuggestion.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.models.schemas import (
    EnvSnapshot,
    ExplainBlock,
    HistoryMatch,
    IntentResult,
    ParsedQuery,
    SafetyVerdict,
)


@dataclass
class PilotContext:
    """Carries query + intermediate outputs through the 7-module pipeline."""

    query: str
    options: dict[str, Any] = field(default_factory=dict)

    parsed: ParsedQuery | None = None
    intent: IntentResult | None = None
    env: EnvSnapshot | None = None
    composed_command: str = ""
    composed_alternatives: list[str] = field(default_factory=list)
    composed_dialect: str = "bash"
    safety: SafetyVerdict | None = None
    history_matches: list[HistoryMatch] = field(default_factory=list)
    explain: ExplainBlock | None = None

    notes: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def note(self, msg: str) -> None:
        """Append an informational breadcrumb (visible via verbose mode)."""
        self.notes.append(msg)

    def error(self, msg: str) -> None:
        """Record a recoverable error from a module."""
        self.errors.append(msg)

    @property
    def want_history(self) -> bool:
        return bool(self.options.get("history", False))

    @property
    def want_explain(self) -> bool:
        return bool(self.options.get("explain", True))

    @property
    def dialect_hint(self) -> str:
        return str(self.options.get("dialect", "")) or ""

    def snapshot(self) -> dict[str, Any]:
        """Lightweight diagnostic dump — handy for --verbose output."""
        return {
            "query": self.query,
            "tokens": self.parsed.tokens if self.parsed else [],
            "intent": self.intent.name if self.intent else None,
            "intent_score": self.intent.score if self.intent else 0.0,
            "shell": self.env.shell if self.env else None,
            "command": self.composed_command,
            "risk": self.safety.risk_level if self.safety else None,
            "history_matches": len(self.history_matches),
            "notes": list(self.notes),
            "errors": list(self.errors),
        }
