"""EnvSniffer — detect OS, shell, available CLI tools, package manager.

The module probes the environment using only standard-library calls
(no subprocesses spawned for tools we already know about). It populates
:class:`EnvSnapshot` for the CommandComposer to consult.
"""

from __future__ import annotations

import os
import platform
import shutil
from pathlib import Path

from src.models.context import PilotContext
from src.models.schemas import EnvSnapshot
from src.modules.base import Module
from src.utils.shell import detect_shell


_PROBE_DEFAULT: tuple[str, ...] = (
    "git", "rg", "ag", "fd", "jq", "yq",
    "curl", "wget",
    "awk", "sed", "grep", "find", "xargs",
    "tar", "zip", "unzip", "gzip", "bzip2", "xz",
    "docker", "podman", "kubectl",
    "python3", "node", "npm", "pnpm", "yarn", "pip", "pipx",
    "apt", "apt-get", "dnf", "yum", "pacman", "apk", "brew",
    "ssh", "scp", "rsync",
    "ps", "top", "htop", "lsof", "netstat", "ss",
    "free", "df", "du",
    "systemctl",
    "openssl",
)

_PKG_PRIORITY: tuple[str, ...] = (
    "brew", "apt-get", "apt", "dnf", "yum", "pacman", "apk",
)


class EnvSniffer(Module):
    """Populate :class:`EnvSnapshot` on the context."""

    name = "env_sniffer"

    def __init__(self, config=None) -> None:
        super().__init__(config)
        configured = self.cfg("probe_tools")
        if isinstance(configured, list) and configured:
            self.probe_tools: tuple[str, ...] = tuple(str(t) for t in configured)
        else:
            self.probe_tools = _PROBE_DEFAULT

    def process(self, ctx: PilotContext) -> None:
        env = dict(os.environ)
        snap = EnvSnapshot(
            os_family=self._os_family(),
            os_release=self._os_release(),
            shell=ctx.dialect_hint or detect_shell(env),
            shell_version=env.get("BASH_VERSION") or env.get("ZSH_VERSION") or "",
            cwd=os.getcwd(),
            user=env.get("USER") or env.get("USERNAME") or "",
            home=env.get("HOME") or "",
            is_root=self._is_root(),
        )

        snap.available_tools = self._probe_tools()
        snap.package_manager = self._pick_package_manager(snap.available_tools)

        ctx.env = snap
        ctx.note(
            f"env_sniffer: os={snap.os_family} shell={snap.shell} "
            f"tools={len(snap.available_tools)} pkg={snap.package_manager or '-'}"
        )

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _os_family() -> str:
        sysname = platform.system().lower()
        if "linux" in sysname:
            return "linux"
        if "darwin" in sysname:
            return "macos"
        if "windows" in sysname:
            return "windows"
        if "bsd" in sysname:
            return "bsd"
        return sysname or "unknown"

    @staticmethod
    def _os_release() -> str:
        # /etc/os-release is the canonical source on Linux distros.
        path = Path("/etc/os-release")
        if path.exists():
            try:
                for line in path.read_text(encoding="utf-8").splitlines():
                    if line.startswith("PRETTY_NAME="):
                        return line.split("=", 1)[1].strip().strip('"')
            except OSError:
                pass
        return platform.platform()

    @staticmethod
    def _is_root() -> bool:
        try:
            return os.geteuid() == 0  # type: ignore[attr-defined]
        except AttributeError:  # pragma: no cover - non-POSIX
            return False

    def _probe_tools(self) -> list[str]:
        found: list[str] = []
        for tool in self.probe_tools:
            if shutil.which(tool):
                found.append(tool)
        return found

    @staticmethod
    def _pick_package_manager(tools: list[str]) -> str:
        for cand in _PKG_PRIORITY:
            if cand in tools:
                return cand
        return ""
