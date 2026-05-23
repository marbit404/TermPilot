"""CommandComposer — turn (intent + parsed query + env) into a shell command.

The composer pulls one or more candidate commands from
:pyfunc:`src.templates.catalog.render`, picks the first one that the
detected env can support, and runs it through dialect adaptation so the
final string respects bash/zsh/fish syntax differences.
"""

from __future__ import annotations

import re

from src.models.context import PilotContext
from src.modules.base import Module
from src.templates.catalog import render as render_template
from src.templates.dialect import adapt, profile_for


_TOOL_TOKEN_RE = re.compile(r"^([A-Za-z0-9_.-]+)")


def _leading_tool(command: str) -> str:
    cmd = command.strip()
    # Skip env-style ``VAR=value`` prefixes, ``sudo``, and ``time``.
    while True:
        match = _TOOL_TOKEN_RE.match(cmd)
        if not match:
            return ""
        tool = match.group(1)
        if "=" in tool and not tool.startswith("--"):
            cmd = cmd[len(tool):].lstrip()
            continue
        if tool in {"sudo", "time", "nice", "ionice", "env"}:
            cmd = cmd[len(tool):].lstrip()
            continue
        return tool


class CommandComposer(Module):
    """Render templates for the chosen intent and pick the best candidate."""

    name = "command_composer"

    def __init__(self, config=None) -> None:
        super().__init__(config)
        self.default_dialect = str(self.cfg("default", "bash"))
        self.supported = tuple(self.cfg("supported", ("bash", "zsh", "fish")))

    def process(self, ctx: PilotContext) -> None:
        if ctx.intent is None or ctx.parsed is None or ctx.env is None:
            ctx.error("command_composer: missing prerequisite stage output")
            ctx.composed_command = ""
            return

        intent = ctx.intent.name
        candidates = render_template(intent, ctx.parsed, ctx.env)
        if not candidates:
            ctx.error(f"command_composer: no template produced output for {intent}")
            ctx.composed_command = ""
            return

        dialect = self._pick_dialect(ctx)
        ctx.composed_dialect = dialect

        ranked = self._rank_by_tool_availability(candidates, ctx.env)

        primary = adapt(ranked[0], dialect)
        alternatives = [adapt(cmd, dialect) for cmd in ranked[1:]]

        ctx.composed_command = primary
        ctx.composed_alternatives = alternatives
        ctx.note(
            f"command_composer: dialect={dialect} primary={primary[:60]} "
            f"alternatives={len(alternatives)}"
        )

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    def _pick_dialect(self, ctx: PilotContext) -> str:
        hint = (ctx.dialect_hint or "").lower()
        if hint in self.supported:
            return hint
        env_shell = (ctx.env.shell if ctx.env else "") or ""
        if env_shell.lower() in self.supported:
            return env_shell.lower()
        return self.default_dialect

    @staticmethod
    def _rank_by_tool_availability(candidates: list[str], env) -> list[str]:
        """Reorder so commands whose lead tool exists in env come first."""
        if not env or not env.available_tools:
            return list(candidates)

        available = set(env.available_tools)
        scored: list[tuple[int, int, str]] = []
        for idx, cmd in enumerate(candidates):
            tool = _leading_tool(cmd)
            score = 1 if (tool and tool in available) else 0
            # Stable secondary key on original index so deterministic output.
            scored.append((-score, idx, cmd))
        scored.sort()
        return [cmd for _, _, cmd in scored]
