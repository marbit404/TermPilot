"""ExplainMode — plain-English breakdown of a shell command.

The explainer tokenizes the command, recognizes the leading binary, and
walks the remaining arguments to map well-known flags onto human
descriptions. Anything it cannot identify is surfaced as a literal
argument so the user still sees the full reasoning trail.
"""

from __future__ import annotations

import shlex
from dataclasses import dataclass

from src.models.context import PilotContext
from src.models.schemas import ExplainBlock
from src.modules.base import Module


@dataclass(frozen=True)
class ToolDoc:
    """Per-tool description plus a flag dictionary."""

    summary: str
    flags: dict[str, str]


# A purposely small, hand-curated reference. The goal is to cover the
# tools our templates emit, not to be exhaustive.
TOOLS: dict[str, ToolDoc] = {
    "find": ToolDoc(
        "Walk a directory tree and act on matching entries.",
        {
            "-type": "filter by entry type (f=file, d=directory, l=symlink)",
            "-name": "match basename against a glob pattern",
            "-iname": "case-insensitive name match",
            "-mmin": "modified-time window in minutes",
            "-mtime": "modified-time window in days",
            "-size": "size filter (e.g. +10M for over 10MB)",
            "-printf": "custom output format",
            "-exec": "run a command on each match",
        },
    ),
    "grep": ToolDoc(
        "Search files for regex matches.",
        {
            "-r": "recurse into subdirectories",
            "-R": "recurse into subdirectories (follow symlinks)",
            "-n": "prefix matches with the line number",
            "-I": "skip binary files",
            "-i": "case-insensitive search",
            "-E": "use extended regex (POSIX ERE)",
            "-h": "suppress filename prefixes",
            "-o": "print only the match, not the full line",
        },
    ),
    "rg": ToolDoc(
        "ripgrep: fast recursive regex search.",
        {
            "-n": "prefix matches with the line number",
            "-i": "case-insensitive search",
            "-S": "smart-case: case-sensitive only when pattern has uppercase",
            "--type": "restrict by file type",
        },
    ),
    "du": ToolDoc(
        "Estimate disk usage.",
        {
            "-a": "include files in addition to directories",
            "-h": "human-readable sizes (KB/MB/GB)",
            "-s": "summary mode — single total per argument",
        },
    ),
    "sort": ToolDoc(
        "Sort lines of text.",
        {
            "-r": "reverse order",
            "-h": "compare human-readable numbers (1K, 1M, 1G)",
            "-n": "compare numerically",
            "-u": "drop duplicates after sorting",
        },
    ),
    "head": ToolDoc(
        "Print the first N lines of input.",
        {
            "-n": "number of lines to keep",
        },
    ),
    "tail": ToolDoc(
        "Print the last N lines of input.",
        {
            "-n": "number of lines to keep",
            "-f": "follow the file as it grows",
        },
    ),
    "ps": ToolDoc(
        "Snapshot of running processes.",
        {
            "-e": "list every process",
            "-o": "custom output format string",
            "--sort": "sort by the given column",
        },
    ),
    "kill": ToolDoc(
        "Send a signal to a process.",
        {
            "-9": "SIGKILL: forcefully terminate (cannot be trapped)",
            "-15": "SIGTERM: polite termination",
        },
    ),
    "pkill": ToolDoc(
        "Send a signal to processes by name pattern.",
        {
            "-f": "match against the full command line, not just the binary",
            "-9": "SIGKILL: forcefully terminate",
        },
    ),
    "lsof": ToolDoc(
        "List open files (and the network sockets that own them).",
        {
            "-i": "filter by network address / port",
            "-t": "terse output — PIDs only",
            "-P": "show numeric ports instead of service names",
            "-n": "skip DNS resolution for hostnames",
        },
    ),
    "ss": ToolDoc(
        "Show socket statistics (modern netstat replacement).",
        {
            "-t": "TCP sockets",
            "-u": "UDP sockets",
            "-l": "listening sockets only",
            "-p": "show owning processes",
            "-n": "numeric output, no name resolution",
        },
    ),
    "tar": ToolDoc(
        "Read and write tape archives.",
        {
            "-c": "create a new archive",
            "-x": "extract from an archive",
            "-z": "compress/decompress with gzip",
            "-j": "compress/decompress with bzip2",
            "-f": "archive filename (must come last among grouped flags)",
            "-v": "verbose listing",
        },
    ),
    "zip": ToolDoc(
        "Create a ZIP archive.",
        {
            "-r": "recurse into directories",
        },
    ),
    "unzip": ToolDoc("Extract a ZIP archive.", {}),
    "git": ToolDoc(
        "Distributed version control.",
        {
            "status": "show working-tree state",
            "log": "commit history",
            "diff": "changes between trees / commits",
            "branch": "list, create, delete branches",
        },
    ),
    "curl": ToolDoc(
        "HTTP client.",
        {
            "-f": "fail silently on HTTP errors",
            "-L": "follow redirects",
            "-O": "save with the remote filename",
            "-o": "save with a chosen filename",
        },
    ),
    "wget": ToolDoc("Non-interactive HTTP downloader.", {}),
    "ssh": ToolDoc("OpenSSH remote login client.", {}),
    "rsync": ToolDoc(
        "Fast incremental file copy (local or remote).",
        {
            "-a": "archive mode (preserve perms, links, times, ...)",
            "-v": "verbose progress",
            "-z": "compress during transfer",
            "--progress": "show per-file transfer progress",
        },
    ),
    "wc": ToolDoc(
        "Count lines/words/bytes.",
        {
            "-l": "count lines only",
        },
    ),
    "df": ToolDoc(
        "Filesystem disk usage.",
        {
            "-h": "human-readable sizes",
        },
    ),
    "free": ToolDoc(
        "Memory usage summary.",
        {
            "-h": "human-readable sizes",
        },
    ),
    "uname": ToolDoc(
        "System identification.",
        {
            "-a": "all available info (kernel, host, arch, ...)",
        },
    ),
    "ping": ToolDoc(
        "ICMP echo to a host.",
        {
            "-c": "stop after N packets",
        },
    ),
    "chmod": ToolDoc(
        "Change file mode bits.",
        {
            "-R": "recurse into directories",
        },
    ),
}


class ExplainMode(Module):
    """Generate a plain-English explanation of the composed command."""

    name = "explain_mode"
    optional = True

    def __init__(self, config=None) -> None:
        super().__init__(config)
        self.max_flags: int = int(self.cfg("max_flags", 12))

    def process(self, ctx: PilotContext) -> None:
        cmd = ctx.composed_command or ""
        if not cmd:
            ctx.explain = ExplainBlock(command="", summary="No command to explain.")
            return

        block = self.explain_command(cmd)
        ctx.explain = block
        ctx.note(f"explain_mode: parts={len(block.parts)}")

    # ------------------------------------------------------------------
    # public helper — also used by the `termpilot explain` CLI entry
    # ------------------------------------------------------------------
    def explain_command(self, command: str) -> ExplainBlock:
        block = ExplainBlock(command=command)
        try:
            tokens = shlex.split(command, posix=True)
        except ValueError:
            tokens = command.split()

        if not tokens:
            block.summary = "Empty command."
            return block

        # Walk pipe segments individually so each tool gets its own block.
        segments = self._split_pipe(tokens)
        summary_pieces: list[str] = []
        for segment in segments:
            tool, doc = self._lookup_tool(segment)
            if tool and doc is not None:
                summary_pieces.append(doc.summary)
                block.parts.append(
                    {
                        "tool": tool,
                        "summary": doc.summary,
                        "args": " ".join(segment),
                    }
                )
                self._explain_flags(segment, doc, block)
            else:
                summary_pieces.append(f"Run `{segment[0]}`")
                block.parts.append(
                    {
                        "tool": segment[0],
                        "summary": "Custom or less common tool.",
                        "args": " ".join(segment),
                    }
                )

        block.summary = " | ".join(summary_pieces)
        return block

    # ------------------------------------------------------------------
    # internals
    # ------------------------------------------------------------------
    @staticmethod
    def _split_pipe(tokens: list[str]) -> list[list[str]]:
        segments: list[list[str]] = []
        current: list[str] = []
        for tok in tokens:
            if tok == "|":
                if current:
                    segments.append(current)
                    current = []
            else:
                current.append(tok)
        if current:
            segments.append(current)
        return segments

    @staticmethod
    def _lookup_tool(segment: list[str]) -> tuple[str, ToolDoc] | tuple[str, None]:
        i = 0
        while i < len(segment):
            tok = segment[i]
            if "=" in tok and not tok.startswith("-"):
                i += 1
                continue
            if tok in {"sudo", "time", "nice", "ionice", "env"}:
                i += 1
                continue
            doc = TOOLS.get(tok)
            return tok, doc
        return "", None

    def _explain_flags(self, segment: list[str], doc: ToolDoc, block: ExplainBlock) -> None:
        seen = 0
        for tok in segment[1:]:
            if seen >= self.max_flags:
                block.notes.append("flag list truncated to keep output readable")
                break
            if not tok.startswith("-"):
                continue
            # Decompose grouped short flags like "-rIn" into "-r","-I","-n".
            if tok.startswith("--") or len(tok) <= 2:
                desc = doc.flags.get(tok)
                if desc:
                    block.parts.append({"tool": "flag", "summary": desc, "args": tok})
                    seen += 1
            else:
                for ch in tok[1:]:
                    flag = f"-{ch}"
                    desc = doc.flags.get(flag)
                    if desc:
                        block.parts.append({"tool": "flag", "summary": desc, "args": flag})
                        seen += 1
                        if seen >= self.max_flags:
                            break
