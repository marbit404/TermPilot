"""PilotContext + schema tests."""
from __future__ import annotations

from src.models.context import PilotContext
from src.models.schemas import ParsedQuery


def test_note_appends_to_notes():
    ctx = PilotContext(query="x")
    ctx.note("hello")
    assert "hello" in ctx.notes


def test_error_appends_to_errors():
    ctx = PilotContext(query="x")
    ctx.error("boom")
    assert "boom" in ctx.errors


def test_snapshot_returns_dict():
    ctx = PilotContext(query="x")
    snap = ctx.snapshot()
    assert isinstance(snap, dict)
    assert snap["query"] == "x"


def test_want_history_respects_options():
    ctx = PilotContext(query="x", options={"history": True})
    assert ctx.want_history is True
    ctx2 = PilotContext(query="x")
    assert ctx2.want_history is False


def test_want_explain_respects_options():
    ctx = PilotContext(query="x", options={"explain": False})
    assert ctx.want_explain is False
    ctx2 = PilotContext(query="x", options={"explain": True})
    assert ctx2.want_explain is True


def test_parsed_query_has_returns_bool():
    pq = ParsedQuery(raw="hello world", tokens=["hello", "world"])
    assert pq.has("hello") is True
    assert pq.has("missing") is False
