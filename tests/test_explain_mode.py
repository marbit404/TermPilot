"""ExplainMode tests."""
from __future__ import annotations

from src.models.schemas import ExplainBlock
from src.modules.explain_mode import ExplainMode


def test_explain_command_returns_explain_block():
    block = ExplainMode().explain_command("ls -la")
    assert isinstance(block, ExplainBlock)
    assert block.command == "ls -la"


def test_explain_includes_known_tool_summary():
    block = ExplainMode().explain_command("find . -name '*.py'")
    summaries = [p.get("summary", "") for p in block.parts]
    assert any("directory" in s.lower() or "walk" in s.lower() for s in summaries)


def test_explain_grep_flags_are_described():
    block = ExplainMode().explain_command("grep -rIn TODO src/")
    flag_args = [p.get("args", "") for p in block.parts if p.get("tool") == "flag"]
    # At least one of -r/-I/-n should be picked up.
    assert any(f in flag_args for f in ("-r", "-I", "-n"))


def test_explain_tar_archive():
    block = ExplainMode().explain_command("tar -czf x.tar.gz src/")
    summary_blob = (block.summary + " " + " ".join(p.get("summary", "") for p in block.parts)).lower()
    assert "archive" in summary_blob or "tar" in summary_blob


def test_explain_empty_command_is_graceful():
    block = ExplainMode().explain_command("")
    assert isinstance(block, ExplainBlock)
    assert block.command == ""


def test_explain_pipe_captures_both_segments():
    block = ExplainMode().explain_command("cat x.txt | head -n 5")
    tools = [p.get("tool") for p in block.parts if p.get("tool") not in {"flag"}]
    assert "head" in tools
