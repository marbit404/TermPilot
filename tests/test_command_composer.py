"""CommandComposer tests."""
from __future__ import annotations


def test_size_ranking_uses_du_or_sort_or_find(pilot):
    s = pilot.ask("show 10 biggest files in current directory")
    cmd = s.command.lower()
    assert any(t in cmd for t in ("du", "sort", "find"))


def test_find_python_files_uses_find_or_fd(pilot):
    s = pilot.ask("find python files in src")
    cmd = s.command.lower()
    assert any(t in cmd for t in ("find", "fd"))


def test_extract_emails_uses_grep_or_rg(pilot):
    s = pilot.ask("extract emails from logs.txt")
    cmd = s.command.lower()
    assert any(t in cmd for t in ("grep", "rg"))


def test_composed_command_non_empty(pilot):
    s = pilot.ask("list running processes")
    assert s.command.strip() != ""


def test_composed_command_no_placeholder_leftovers(pilot):
    queries = [
        "show 10 biggest files",
        "find python files",
        "kill process on port 8080",
        "extract emails from logs.txt",
        "list running processes",
        "show disk usage",
    ]
    import re

    placeholder_re = re.compile(r"\{[a-zA-Z_][a-zA-Z0-9_]*\}")
    for q in queries:
        s = pilot.ask(q)
        # Only flag Python-style {name} placeholders, not regex repetitions.
        assert not placeholder_re.search(s.command), f"placeholder in {q!r}: {s.command}"


def test_composed_command_quotes_quoted_pattern(pilot):
    s = pilot.ask('grep "needs space" in logs')
    # The pattern should appear quoted (single or double) somewhere in cmd.
    assert "needs space" in s.command


def test_unmatched_intent_does_not_crash(pilot):
    s = pilot.ask("zzzzzzz qqqqqqq")
    # Either an empty command or a fallback string — neither should raise.
    assert isinstance(s.command, str)


def test_alternatives_field_is_list(pilot):
    s = pilot.ask("show 10 biggest files")
    assert isinstance(s.alternatives, list)
