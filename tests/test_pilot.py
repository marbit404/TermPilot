"""End-to-end tests for the TermPilot facade."""
from __future__ import annotations

from src.models.schemas import CommandSuggestion, ExplainBlock


def test_termpilot_instantiates(pilot):
    assert pilot is not None
    assert pilot.parser is not None
    assert pilot.intent_classifier is not None


def test_ask_returns_command_suggestion(pilot):
    suggestion = pilot.ask("show 10 biggest files in current directory")
    assert isinstance(suggestion, CommandSuggestion)


def test_ask_command_non_empty(pilot):
    suggestion = pilot.ask("show 10 biggest files in current directory")
    assert isinstance(suggestion.command, str)
    assert suggestion.command.strip() != ""


def test_ask_picks_size_ranking_intent(pilot):
    suggestion = pilot.ask("show 10 biggest files in current directory")
    assert suggestion.intent == "file_size_ranking"


def test_ask_safety_has_valid_risk_level(pilot):
    suggestion = pilot.ask("show 10 biggest files in current directory")
    assert suggestion.safety.risk_level in {"low", "medium", "high", "critical"}


def test_ask_kill_port_intent(pilot):
    suggestion = pilot.ask("kill process listening on port 8080")
    assert "kill" in suggestion.intent or "port" in suggestion.intent


def test_ask_dangerous_query_flagged(pilot):
    # The composer for the rm intent maps "delete everything in this directory"
    # via a fairly destructive template. We just need risk to be elevated.
    suggestion = pilot.ask("force remove the entire / directory recursively")
    # Whatever command comes out, the auditor should at minimum flag medium+.
    assert suggestion.safety.risk_level in {"medium", "high", "critical"} or \
        suggestion.command == ""


def test_ask_with_explain_populates_explanation(pilot):
    suggestion = pilot.ask("show 10 biggest files in current directory", explain=True)
    # explanation may be empty if nothing matched, but the field must exist.
    assert isinstance(suggestion.explanation, str)


def test_ask_with_history_does_not_crash(pilot):
    suggestion = pilot.ask("show running processes", history=True)
    assert isinstance(suggestion, CommandSuggestion)
    assert isinstance(suggestion.history_matches, list)


def test_explain_returns_explain_block(pilot):
    block = pilot.explain("tar -czf x.tar.gz src/")
    assert isinstance(block, ExplainBlock)
    assert block.command == "tar -czf x.tar.gz src/"
    assert block.summary != ""


def test_trace_returns_pilot_context(pilot):
    ctx = pilot.trace("list running processes")
    assert ctx.parsed is not None
    assert ctx.intent is not None
    assert ctx.env is not None
