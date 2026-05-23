"""EnvSniffer tests."""
from __future__ import annotations

from src.models.context import PilotContext
from src.models.schemas import EnvSnapshot
from src.modules.env_sniffer import EnvSniffer


def test_env_sniffer_sets_env():
    ctx = PilotContext(query="x")
    EnvSniffer().process(ctx)
    assert isinstance(ctx.env, EnvSnapshot)


def test_env_os_family_linux():
    ctx = PilotContext(query="x")
    EnvSniffer().process(ctx)
    # Test runner is Linux per the host description.
    assert ctx.env.os_family == "linux"


def test_env_shell_is_string():
    ctx = PilotContext(query="x")
    EnvSniffer().process(ctx)
    assert isinstance(ctx.env.shell, str)
    assert ctx.env.shell != ""


def test_env_tools_is_list():
    ctx = PilotContext(query="x")
    EnvSniffer().process(ctx)
    assert isinstance(ctx.env.available_tools, list)


def test_env_has_tool_finds_grep_or_find():
    ctx = PilotContext(query="x")
    EnvSniffer().process(ctx)
    # grep and find ship on virtually every Linux test runner.
    assert ctx.env.has_tool("grep") or ctx.env.has_tool("find")


def test_env_has_tool_false_for_bogus_name():
    ctx = PilotContext(query="x")
    EnvSniffer().process(ctx)
    assert ctx.env.has_tool("definitely_not_installed_tool_xyz_12345") is False
