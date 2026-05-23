"""Utility module tests — text, shell, colors, config."""
from __future__ import annotations

from pathlib import Path

from src.utils import colors, config, shell, text


def test_tokenize_splits_words_and_strips_stopwords():
    toks = text.tokenize("Find the python files in src")
    # 'the' and 'in' are stopwords and should be filtered.
    assert "find" in toks
    assert "python" in toks
    assert "the" not in toks
    assert "in" not in toks


def test_normalize_lowercases_and_collapses_whitespace():
    assert text.normalize("  Hello   WORLD  ") == "hello world"


def test_shell_quote_handles_spaces():
    quoted = shell.shell_quote("a b c")
    # shlex.quote uses single quotes around the whole string.
    assert quoted.startswith("'") and quoted.endswith("'")
    assert "a b c" in quoted


def test_detect_shell_returns_string():
    assert isinstance(shell.detect_shell({"SHELL": "/bin/bash"}), str)
    assert shell.detect_shell({"SHELL": "/bin/zsh"}) == "zsh"
    assert shell.detect_shell({"SHELL": "/usr/bin/fish"}) == "fish"


def test_severity_color_maps_known_levels():
    assert colors.severity_color("low") == "green"
    assert colors.severity_color("critical") == "bright_red"
    # Unknown severity falls back to white.
    assert colors.severity_color("???") == "white"


def test_config_loader_reads_yaml(tmp_path: Path, monkeypatch):
    cfg_file = tmp_path / "cfg.yaml"
    cfg_file.write_text("dialect:\n  default: fish\n", encoding="utf-8")
    # Ensure no env override leaks in.
    for key in list(__import__("os").environ):
        if key.startswith("TERMPILOT_"):
            monkeypatch.delenv(key, raising=False)
    data = config.load_config(cfg_file)
    assert data["dialect"]["default"] == "fish"
