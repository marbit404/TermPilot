"""HistoryReplay — find similar past commands in shell history.

The module reads a shell history file (bash/zsh/fish formats are all
supported), normalizes each entry, and scores its similarity against the
freshly-composed command using a token-overlap + sequence-ratio blend.
It is purely informational — the user can copy a known-working
incantation back from their own history.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from src.models.context import PilotContext
from src.models.schemas import HistoryMatch
from src.modules.base import Module
from src.templates.dialect import history_path_for
from src.utils.text import fuzzy_ratio, tokenize


_FISH_CMD_RE = re.compile(r"^- cmd:\s*(.+)$")
_BASH_TIMESTAMP_RE = re.compile(r"^#\d+$")
_ZSH_EXTENDED_RE = re.compile(r"^: \d+:\d+;(.+)$")


@dataclass(frozen=True)
class HistoryEntry:
    line_no: int
    command: str
    tokens: tuple[str, ...]


class HistoryReplay(Module):
    """Surface up to N similar past commands."""

    name = "history_replay"
    optional = True

    def __init__(self, config=None) -> None:
        super().__init__(config)
        self.path: str = str(self.cfg("path", "~/.bash_history"))
        self.load_last: int = int(self.cfg("load_last", 2000))
        self.similarity_min: float = float(self.cfg("similarity_min", 0.35))
        self.top_k: int = int(self.cfg("top_k", 5))

    def process(self, ctx: PilotContext) -> None:
        if not ctx.want_history:
            ctx.note("history_replay: skipped (history flag not set)")
            return

        path = self._resolve_path(ctx)
        entries = self._load_history(path)
        if not entries:
            ctx.note(f"history_replay: no entries found at {path}")
            return

        target = ctx.composed_command or ctx.query
        target_tokens = set(tokenize(target))

        scored: list[tuple[float, HistoryEntry]] = []
        for entry in entries:
            jaccard = self._jaccard(target_tokens, set(entry.tokens))
            seq = fuzzy_ratio(target, entry.command)
            score = 0.6 * jaccard + 0.4 * seq
            if score >= self.similarity_min:
                scored.append((score, entry))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        top = scored[: self.top_k]
        ctx.history_matches = [
            HistoryMatch(
                command=entry.command,
                similarity=round(score, 3),
                line_no=entry.line_no,
            )
            for score, entry in top
        ]
        ctx.note(f"history_replay: {len(top)} matches above {self.similarity_min}")

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    def _resolve_path(self, ctx: PilotContext) -> Path:
        configured = os.path.expanduser(self.path)
        if Path(configured).exists():
            return Path(configured)
        # Fall back to a dialect-specific default if the configured path
        # does not exist on this system.
        dialect = ctx.composed_dialect or (ctx.env.shell if ctx.env else "bash")
        return Path(os.path.expanduser(history_path_for(dialect)))

    def _load_history(self, path: Path) -> list[HistoryEntry]:
        if not path.exists() or not path.is_file():
            return []
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return []

        lines = text.splitlines()
        # Take only the tail to keep similarity scoring quick.
        if len(lines) > self.load_last:
            lines = lines[-self.load_last:]

        commands: list[tuple[int, str]] = []
        for idx, raw in enumerate(lines):
            cmd = self._normalize_history_line(raw)
            if cmd:
                commands.append((idx, cmd))

        return [
            HistoryEntry(line_no=idx, command=cmd, tokens=tuple(tokenize(cmd)))
            for idx, cmd in commands
        ]

    @staticmethod
    def _normalize_history_line(raw: str) -> str:
        line = raw.strip()
        if not line:
            return ""
        if _BASH_TIMESTAMP_RE.match(line):
            return ""
        zsh_match = _ZSH_EXTENDED_RE.match(line)
        if zsh_match:
            return zsh_match.group(1).strip()
        fish_match = _FISH_CMD_RE.match(line)
        if fish_match:
            return fish_match.group(1).strip()
        if line.startswith("#"):
            return ""
        return line

    @staticmethod
    def _jaccard(a: set[str], b: set[str]) -> float:
        if not a or not b:
            return 0.0
        inter = len(a & b)
        union = len(a | b)
        return inter / union if union else 0.0
