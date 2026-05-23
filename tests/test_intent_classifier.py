"""IntentClassifier tests via the full pipeline."""
from __future__ import annotations

from src.models.schemas import IntentResult


def test_size_ranking_intent(pilot):
    s = pilot.ask("show 10 biggest files")
    assert s.intent == "file_size_ranking"


def test_recent_files_intent(pilot):
    s = pilot.ask("find python files modified last week")
    assert s.intent in {"file_recent", "file_search"}


def test_kill_port_intent(pilot):
    s = pilot.ask("kill process listening on port 8080")
    assert s.intent == "kill_port"


def test_extract_emails_intent(pilot):
    s = pilot.ask("extract emails from logs.txt")
    assert s.intent == "extract_emails"


def test_process_list_intent(pilot):
    s = pilot.ask("list running processes")
    assert s.intent == "process_list"


def test_disk_usage_intent(pilot):
    s = pilot.ask("show disk usage")
    assert "disk" in s.intent


def test_git_intent(pilot):
    s = pilot.ask("git status")
    assert "git" in s.intent


def test_intent_score_is_float(make_ctx):
    ctx = make_ctx("show 10 biggest files")
    assert isinstance(ctx.intent, IntentResult)
    assert isinstance(ctx.intent.score, float)
    assert ctx.intent.score >= 0.0


def test_low_confidence_query_still_returns_intent(pilot):
    s = pilot.ask("xyzzy plugh frobnicate")
    # Should fall back gracefully rather than crash.
    assert s.intent != ""
    assert s.intent is not None


def test_intent_matched_keywords_for_clear_query(make_ctx):
    ctx = make_ctx("show 10 biggest files")
    assert isinstance(ctx.intent.matched_keywords, list)
    assert len(ctx.intent.matched_keywords) > 0
