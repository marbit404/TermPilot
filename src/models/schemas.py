"""Schemas — typed result objects for each module of the pipeline.

Every dataclass here is plain Python (no external runtime deps). Modules
write into a single PilotContext while the TermPilot facade collects
the final CommandSuggestion at the end of the pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ParsedQuery:
    """Output of the Parser module.

    Holds the tokenized query plus simple syntactic slots derived from
    regex/heuristic part-of-speech tagging.
    """

    raw: str
    tokens: list[str] = field(default_factory=list)
    verbs: list[str] = field(default_factory=list)
    objects: list[str] = field(default_factory=list)
    qualifiers: list[str] = field(default_factory=list)
    numbers: list[int] = field(default_factory=list)
    paths: list[str] = field(default_factory=list)
    quoted: list[str] = field(default_factory=list)
    flags: dict[str, Any] = field(default_factory=dict)

    def has(self, token: str) -> bool:
        """Cheap presence check used by downstream modules."""
        return token.lower() in self.tokens


@dataclass
class IntentResult:
    """Output of the IntentClassifier module."""

    name: str
    score: float
    runner_up: str = ""
    runner_up_score: float = 0.0
    matched_keywords: list[str] = field(default_factory=list)
    confidence: str = "low"  # low | medium | high
    notes: str = ""


@dataclass
class EnvSnapshot:
    """Output of the EnvSniffer module — the user's terminal environment."""

    os_family: str = "linux"
    os_release: str = ""
    shell: str = "bash"
    shell_version: str = ""
    cwd: str = ""
    user: str = ""
    available_tools: list[str] = field(default_factory=list)
    package_manager: str = ""
    is_root: bool = False
    home: str = ""

    def has_tool(self, name: str) -> bool:
        return name in self.available_tools


@dataclass
class SafetyVerdict:
    """Output of the SafetyAuditor module."""

    risk_level: str = "low"  # low | medium | high | critical
    score: int = 0
    matched_patterns: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    requires_confirm: bool = False
    advice: str = ""


@dataclass
class HistoryMatch:
    """A single match returned by HistoryReplay."""

    command: str
    similarity: float
    line_no: int = 0


@dataclass
class ExplainBlock:
    """Plain-English breakdown of a command — produced by ExplainMode."""

    command: str
    summary: str = ""
    parts: list[dict[str, str]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


@dataclass
class CommandSuggestion:
    """Final result returned to the caller of TermPilot.ask()."""

    query: str
    command: str
    intent: str
    safety: SafetyVerdict = field(default_factory=SafetyVerdict)
    explanation: str = ""
    history_matches: list[HistoryMatch] = field(default_factory=list)
    dialect: str = "bash"
    confidence: str = "low"
    alternatives: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "command": self.command,
            "intent": self.intent,
            "dialect": self.dialect,
            "confidence": self.confidence,
            "explanation": self.explanation,
            "alternatives": list(self.alternatives),
            "safety": {
                "risk_level": self.safety.risk_level,
                "score": self.safety.score,
                "warnings": list(self.safety.warnings),
                "requires_confirm": self.safety.requires_confirm,
            },
            "history_matches": [
                {"command": m.command, "similarity": m.similarity}
                for m in self.history_matches
            ],
        }
