"""Shell-related helpers — detection + safe quoting."""

from __future__ import annotations

import os
import re
import shlex
from pathlib import Path

_SHELL_PATTERNS: tuple[tuple[str, str], ...] = (
    ("fish", "fish"),
    ("zsh", "zsh"),
    ("bash", "bash"),
    ("dash", "dash"),
    ("sh", "sh"),
    ("ksh", "ksh"),
    ("powershell", "powershell"),
    ("pwsh", "pwsh"),
)

_SAFE_RE = re.compile(r"^[A-Za-z0-9_./:=@%+,-]+$")


def detect_shell(env: dict[str, str] | None = None) -> str:
    """Best-effort detection of the user's shell.

    Reads ``SHELL`` env var first, falls back to ``/etc/passwd`` parsing.
    Defaults to ``bash`` when nothing else is available.
    """
    env = env if env is not None else dict(os.environ)
    shell_env = env.get("SHELL", "")
    name = Path(shell_env).name.lower() if shell_env else ""
    for needle, canonical in _SHELL_PATTERNS:
        if needle in name:
            return canonical

    # Some containers leave SHELL unset; check /etc/passwd if possible.
    try:
        passwd = Path("/etc/passwd").read_text(encoding="utf-8")
        user = env.get("USER", "")
        if user:
            for line in passwd.splitlines():
                if line.startswith(f"{user}:"):
                    parts = line.split(":")
                    if len(parts) >= 7:
                        candidate = Path(parts[6]).name.lower()
                        for needle, canonical in _SHELL_PATTERNS:
                            if needle in candidate:
                                return canonical
                    break
    except OSError:
        pass

    return "bash"


def shell_quote(value: str) -> str:
    """POSIX-safe shell quoting; uses :pyfunc:`shlex.quote` underneath."""
    if value == "":
        return "''"
    if _SAFE_RE.match(value):
        return value
    return shlex.quote(value)


def escape_arg(value: str, dialect: str = "bash") -> str:
    """Quote *value* for the given shell dialect.

    Fish handles single quotes the same way bash/zsh do, but does not
    perform brace expansion in single-quoted strings. PowerShell uses
    backtick escapes — out of scope here.
    """
    dialect = (dialect or "bash").lower()
    if dialect == "powershell":
        return "'" + value.replace("'", "''") + "'"
    return shell_quote(value)
