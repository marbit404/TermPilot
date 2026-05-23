"""Shell-dialect tweaks — small per-shell adjustments applied last.

Most generated commands are POSIX-style and run unchanged on bash, zsh
and fish. A few syntax differences (env-var assignment, command
substitution preferences, `find -print0` portability) are normalized
here so callers do not have to special-case dialects.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class DialectProfile:
    """Per-shell metadata used by the composer."""

    name: str
    var_assign: str  # e.g. ``"VAR=value"`` vs ``"set -x VAR value"``
    cmdsub_open: str
    cmdsub_close: str
    supports_pipefail: bool
    glob_negation: str  # bash: ``!()`` (extglob); zsh: ``^``; fish: ``!``
    history_path: str


PROFILES: dict[str, DialectProfile] = {
    "bash": DialectProfile(
        name="bash",
        var_assign="{name}={value}",
        cmdsub_open="$(",
        cmdsub_close=")",
        supports_pipefail=True,
        glob_negation="!()",
        history_path="~/.bash_history",
    ),
    "zsh": DialectProfile(
        name="zsh",
        var_assign="{name}={value}",
        cmdsub_open="$(",
        cmdsub_close=")",
        supports_pipefail=True,
        glob_negation="^",
        history_path="~/.zsh_history",
    ),
    "fish": DialectProfile(
        name="fish",
        var_assign="set -x {name} {value}",
        cmdsub_open="(",
        cmdsub_close=")",
        supports_pipefail=False,
        glob_negation="!",
        history_path="~/.local/share/fish/fish_history",
    ),
    "sh": DialectProfile(
        name="sh",
        var_assign="{name}={value}",
        cmdsub_open="$(",
        cmdsub_close=")",
        supports_pipefail=False,
        glob_negation="!()",
        history_path="~/.sh_history",
    ),
}


_DEFAULT = PROFILES["bash"]


def profile_for(dialect: str) -> DialectProfile:
    """Return the profile for *dialect*, defaulting to bash."""
    return PROFILES.get((dialect or "").lower(), _DEFAULT)


_VAR_ASSIGN_RE = re.compile(r"\b([A-Z_][A-Z0-9_]*)=([^\s|;&]+)\s+(?=\S)")


def adapt(command: str, dialect: str) -> str:
    """Adapt a POSIX-style command line to *dialect*-specific syntax."""
    if not command:
        return command
    profile = profile_for(dialect)

    if profile.name == "fish":
        # Convert leading inline VAR=value assignments to `set -x VAR value;`.
        def _replace(match: re.Match[str]) -> str:
            name, value = match.group(1), match.group(2)
            return f"set -x {name} {value}; "

        adapted = _VAR_ASSIGN_RE.sub(_replace, command)
        adapted = adapted.replace(" && ", "; and ").replace(" || ", "; or ")
        adapted = adapted.replace("$(", "(")  # fish prefers bare ()
        return adapted

    if profile.name == "sh":
        # Strip pipefail since plain sh does not support it.
        return command.replace("set -o pipefail; ", "")

    # bash/zsh — leave as-is.
    return command


def history_path_for(dialect: str) -> str:
    return profile_for(dialect).history_path
