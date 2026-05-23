"""Models package — dataclasses describing pipeline state and outputs."""

from src.models.context import PilotContext
from src.models.schemas import (
    CommandSuggestion,
    EnvSnapshot,
    IntentResult,
    ParsedQuery,
    SafetyVerdict,
    HistoryMatch,
    ExplainBlock,
)

__all__ = [
    "PilotContext",
    "CommandSuggestion",
    "EnvSnapshot",
    "IntentResult",
    "ParsedQuery",
    "SafetyVerdict",
    "HistoryMatch",
    "ExplainBlock",
]
