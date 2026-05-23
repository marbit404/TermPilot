"""Shared pytest fixtures for the TermPilot test suite."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Make the project importable when pytest is invoked from the repo root.
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.models.context import PilotContext
from src.modules.env_sniffer import EnvSniffer
from src.modules.intent_classifier import IntentClassifier
from src.modules.parser import Parser
from src.pilot import TermPilot


@pytest.fixture
def pilot() -> TermPilot:
    """Fresh TermPilot instance with default config."""
    return TermPilot()


@pytest.fixture
def parser() -> Parser:
    """Bare Parser module."""
    return Parser()


@pytest.fixture
def make_ctx():
    """Factory: build a PilotContext that has Parser+IntentClassifier+EnvSniffer applied."""
    parser_mod = Parser()
    intent_mod = IntentClassifier()
    env_mod = EnvSniffer()

    def _build(query: str, **overrides) -> PilotContext:
        ctx = PilotContext(query=query.strip(), options=overrides.get("options", {}))
        parser_mod.process(ctx)
        intent_mod.process(ctx)
        env_mod.process(ctx)
        return ctx

    return _build


@pytest.fixture
def tmp_history(tmp_path: Path) -> Path:
    """Write a small fake bash-style history file and return its path."""
    history = tmp_path / "fake_bash_history"
    history.write_text(
        "\n".join(
            [
                "ls -la",
                "git status",
                "find . -name '*.py'",
                "du -ah . | sort -hr | head -n 10",
                "grep -RIn TODO src/",
                "tar -czf backup.tar.gz src/",
                "kill -9 1234",
                "lsof -i :8080",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return history
