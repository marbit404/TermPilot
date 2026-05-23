"""Parser module tests."""
from __future__ import annotations

from src.models.context import PilotContext
from src.models.schemas import ParsedQuery


def _run(parser, query: str) -> PilotContext:
    ctx = PilotContext(query=query)
    parser.process(ctx)
    return ctx


def test_parser_sets_parsed(parser):
    ctx = _run(parser, "find python files")
    assert isinstance(ctx.parsed, ParsedQuery)


def test_parser_extracts_verb_find(parser):
    ctx = _run(parser, "find python files in src")
    assert "find" in ctx.parsed.verbs


def test_parser_extracts_python_extension(parser):
    ctx = _run(parser, "find files with .py extension")
    exts = ctx.parsed.flags.get("extensions") or []
    assert "py" in exts or any("py" in e for e in exts)


def test_parser_time_window_last_week(parser):
    ctx = _run(parser, "find files modified last week")
    assert "time_window" in ctx.parsed.flags


def test_parser_extracts_port(parser):
    ctx = _run(parser, "kill process on port 8080")
    assert ctx.parsed.flags.get("port") == 8080


def test_parser_extracts_quoted_pattern(parser):
    ctx = _run(parser, 'extract "hello world" from logs.txt')
    assert "hello world" in ctx.parsed.quoted


def test_parser_extracts_top_n_limit(parser):
    ctx = _run(parser, "show top 10 files by size")
    assert ctx.parsed.flags.get("limit") == 10


def test_parser_handles_empty_query(parser):
    ctx = _run(parser, "")
    assert ctx.parsed is not None
    assert ctx.parsed.tokens == []
