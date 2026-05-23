"""TermPilot facade — entry point for the seven-module pipeline.

Use it like::

    pilot = TermPilot()
    suggestion = pilot.ask("show 10 biggest files in current directory")
    print(suggestion.command)

The facade builds a :class:`Pipeline` of modules, runs it
synchronously, and collapses the resulting :class:`PilotContext` into a
:class:`CommandSuggestion`.
"""

from __future__ import annotations

from typing import Any

from src.models.context import PilotContext
from src.models.schemas import CommandSuggestion, ExplainBlock
from src.modules.base import Pipeline
from src.modules.command_composer import CommandComposer
from src.modules.env_sniffer import EnvSniffer
from src.modules.explain_mode import ExplainMode
from src.modules.history_replay import HistoryReplay
from src.modules.intent_classifier import IntentClassifier
from src.modules.parser import Parser
from src.modules.safety_auditor import SafetyAuditor
from src.utils.config import load_config
from src.utils.logger import get_logger


class TermPilot:
    """Synchronous orchestrator over the seven modules."""

    def __init__(self, config: dict[str, Any] | str | None = None) -> None:
        if isinstance(config, dict):
            self.config: dict[str, Any] = config
        else:
            self.config = load_config(config)

        self.log = get_logger("termpilot.facade")

        # Instantiate each module with its slice of the config.
        self.parser = Parser()
        self.intent_classifier = IntentClassifier(self.config.get("intent"))
        self.env_sniffer = EnvSniffer(self.config.get("env"))
        self.command_composer = CommandComposer(self.config.get("dialect"))
        self.safety_auditor = SafetyAuditor(self.config.get("safety"))
        self.history_replay = HistoryReplay(self.config.get("history"))
        self.explain_mode = ExplainMode(self.config.get("explain"))

        # Default pipeline order. The history & explain stages are
        # opt-in via ctx.options but they always sit at the tail.
        self._base_pipeline: list = [
            self.parser,
            self.intent_classifier,
            self.env_sniffer,
            self.command_composer,
            self.safety_auditor,
        ]

    # ------------------------------------------------------------------
    # public API
    # ------------------------------------------------------------------
    def ask(
        self,
        query: str,
        *,
        history: bool = False,
        explain: bool = True,
        dialect: str | None = None,
    ) -> CommandSuggestion:
        """Run the full pipeline against *query* and return a suggestion."""
        ctx = PilotContext(
            query=query.strip(),
            options={
                "history": history,
                "explain": explain,
                "dialect": dialect or "",
            },
        )

        pipeline = Pipeline(list(self._base_pipeline))
        if history:
            pipeline.add(self.history_replay)
        if explain:
            pipeline.add(self.explain_mode)

        pipeline.execute(ctx)
        return self._collapse(ctx)

    def explain(self, command: str) -> ExplainBlock:
        """Standalone command explainer (no other modules touched)."""
        return self.explain_mode.explain_command(command)

    def replay(self, query: str) -> list:
        """Return the top-N history matches for *query* without composing."""
        ctx = PilotContext(query=query.strip(), options={"history": True})
        # Only need parser + history_replay here, but env_sniffer is cheap
        # and lets the history module use the right default path.
        Pipeline([self.parser, self.env_sniffer, self.history_replay]).execute(ctx)
        return list(ctx.history_matches)

    # ------------------------------------------------------------------
    # internals
    # ------------------------------------------------------------------
    @staticmethod
    def _collapse(ctx: PilotContext) -> CommandSuggestion:
        intent_name = ctx.intent.name if ctx.intent else "generic_shell"
        confidence = ctx.intent.confidence if ctx.intent else "low"
        explanation = ctx.explain.summary if ctx.explain else ""
        suggestion = CommandSuggestion(
            query=ctx.query,
            command=ctx.composed_command,
            intent=intent_name,
            safety=ctx.safety or _empty_safety(),
            explanation=explanation,
            history_matches=list(ctx.history_matches),
            dialect=ctx.composed_dialect,
            confidence=confidence,
            alternatives=list(ctx.composed_alternatives),
        )
        return suggestion

    # Convenience: callers occasionally want the raw context for debugging.
    def trace(self, query: str, **kwargs) -> PilotContext:
        ctx = PilotContext(query=query.strip(), options=kwargs or {"explain": True})
        pipeline = Pipeline(list(self._base_pipeline))
        if kwargs.get("history"):
            pipeline.add(self.history_replay)
        if kwargs.get("explain", True):
            pipeline.add(self.explain_mode)
        pipeline.execute(ctx)
        return ctx


def _empty_safety():
    from src.models.schemas import SafetyVerdict
    return SafetyVerdict()
