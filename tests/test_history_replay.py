"""HistoryReplay tests."""
from __future__ import annotations

from src.models.context import PilotContext
from src.modules.base import Module
from src.modules.history_replay import HistoryReplay


def test_history_replay_populates_matches(tmp_history):
    mod = HistoryReplay({"path": str(tmp_history), "similarity_min": 0.0})
    ctx = PilotContext(query="find python files", options={"history": True})
    ctx.composed_command = "find . -name '*.py'"
    mod.process(ctx)
    assert len(ctx.history_matches) >= 1


def test_history_replay_skipped_without_flag(tmp_history):
    mod = HistoryReplay({"path": str(tmp_history)})
    ctx = PilotContext(query="x")
    mod.process(ctx)
    assert ctx.history_matches == []


def test_history_replay_no_file_no_crash(tmp_path):
    missing = tmp_path / "does_not_exist"
    mod = HistoryReplay({"path": str(missing)})
    ctx = PilotContext(query="x", options={"history": True})
    mod.process(ctx)
    assert ctx.history_matches == []


def test_jaccard_identical_sets_is_one():
    assert HistoryReplay._jaccard({"a", "b", "c"}, {"a", "b", "c"}) == 1.0


def test_jaccard_disjoint_sets_is_zero():
    assert HistoryReplay._jaccard({"a"}, {"b"}) == 0.0


def test_history_replay_is_module_subclass():
    assert issubclass(HistoryReplay, Module)


def test_resolve_path_returns_path(tmp_history):
    mod = HistoryReplay({"path": str(tmp_history)})
    ctx = PilotContext(query="x")
    p = mod._resolve_path(ctx)
    from pathlib import Path
    assert isinstance(p, Path)
