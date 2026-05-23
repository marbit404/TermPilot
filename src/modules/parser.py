"""Parser — natural-language query -> tokens + syntactic slots.

The Parser is intentionally regex-heavy. We do not pull in spaCy or any
ML toolkit. Instead we run a small grammar of hand-tuned word lists to
tag verbs, objects, qualifiers, and to extract numbers, paths, and
quoted spans. The output (:class:`ParsedQuery`) feeds the
IntentClassifier.
"""

from __future__ import annotations

import re

from src.models.context import PilotContext
from src.models.schemas import ParsedQuery
from src.modules.base import Module
from src.utils.text import (
    extract_numbers,
    extract_paths,
    extract_quoted,
    normalize,
    tokenize,
)

# ----------------------------------------------------------------------
# Lexicons
# ----------------------------------------------------------------------
_VERBS: frozenset[str] = frozenset({
    "show", "list", "find", "search", "grep", "locate", "look",
    "kill", "stop", "start", "restart", "run", "exec", "execute",
    "remove", "delete", "rm", "drop", "purge", "clean", "clear",
    "create", "make", "mkdir", "touch", "init", "build",
    "copy", "cp", "duplicate", "clone",
    "move", "mv", "rename",
    "extract", "unpack", "decompress", "untar", "unzip",
    "compress", "archive", "zip", "tar",
    "download", "fetch", "wget", "curl", "pull",
    "upload", "push", "send",
    "open", "view", "print", "cat", "head", "tail",
    "edit", "modify", "change", "update", "patch",
    "diff", "compare",
    "count", "wc", "measure",
    "sort", "uniq", "dedup", "deduplicate",
    "filter", "select", "match",
    "rank", "top", "biggest", "smallest", "largest",
    "monitor", "watch", "tail-f", "follow",
    "scan", "audit", "inspect",
    "install", "uninstall", "upgrade",
    "test", "lint", "format", "check",
    "commit", "stash", "branch", "merge", "rebase", "checkout",
    "ssh", "scp", "rsync",
    "ping", "traceroute", "dig", "nslookup",
    "mount", "unmount", "umount",
    "encrypt", "decrypt", "hash",
    "kill-port", "free", "release",
    "show-me", "give-me", "tell-me",
})

_QUALIFIERS: frozenset[str] = frozenset({
    "biggest", "largest", "smallest", "top", "first", "last", "newest",
    "oldest", "recent", "modified", "changed", "created", "today",
    "yesterday", "week", "month", "year", "hour", "minute",
    "running", "listening", "active", "idle", "zombie",
    "recursive", "recursively", "verbose", "quiet", "force",
    "compressed", "encrypted", "hidden",
    "case-insensitive", "case-sensitive", "regex", "literal",
    "json", "yaml", "xml", "csv", "tsv", "binary",
    "executable", "readable", "writable",
    "remote", "local",
    "all", "every", "any",
    "duplicate", "duplicated", "unique",
})

_OBJECT_WORDS: frozenset[str] = frozenset({
    "file", "files", "directory", "directories", "dir", "folder",
    "folders", "path", "paths", "pattern", "patterns",
    "process", "processes", "service", "services", "daemon",
    "port", "ports", "socket", "connection", "connections",
    "package", "packages", "dep", "deps", "dependency",
    "branch", "branches", "commit", "commits", "tag", "tags",
    "log", "logs", "line", "lines", "row", "rows",
    "user", "users", "group", "groups", "permission", "permissions",
    "image", "images", "container", "containers",
    "url", "urls", "host", "hosts", "domain", "domains",
    "email", "emails", "ip", "ips",
    "disk", "memory", "cpu", "ram", "swap",
    "env", "environment", "variable", "variables",
    "archive", "archives", "tarball",
    "repo", "repository", "repos", "repositories",
    "secret", "secrets", "key", "keys", "token", "tokens",
})

_TIME_RE = re.compile(
    r"\b(?:last|past|previous)\s+(\d+)?\s*(second|minute|hour|day|week|month|year)s?\b"
    r"|\b(today|yesterday|now|tonight)\b",
    re.IGNORECASE,
)

_PORT_RE = re.compile(r"\bport\s+(\d{1,5})\b", re.IGNORECASE)
_PID_RE = re.compile(r"\bpid\s+(\d+)\b", re.IGNORECASE)
_EXT_RE = re.compile(r"\.(?:py|js|ts|md|txt|log|json|yaml|yml|sh|conf|toml|ini|csv|tsv|html|css|java|go|rs|cpp|c|h|hpp|rb|php|sql)\b")


class Parser(Module):
    """Tokenize the NL query and tag rough syntactic roles."""

    name = "parser"

    def process(self, ctx: PilotContext) -> None:
        raw = ctx.query or ""
        clean = normalize(raw)
        tokens = tokenize(clean)

        verbs = [t for t in tokens if t in _VERBS]
        qualifiers = [t for t in tokens if t in _QUALIFIERS]
        objects = [t for t in tokens if t in _OBJECT_WORDS]

        numbers = extract_numbers(raw)
        quoted = extract_quoted(raw)
        paths = extract_paths(raw)

        flags: dict[str, object] = {}

        time_match = _TIME_RE.search(raw)
        if time_match:
            if time_match.group(3):
                flags["time_window"] = time_match.group(3).lower()
            else:
                amount = time_match.group(1) or "1"
                unit = (time_match.group(2) or "").lower()
                if unit:
                    flags["time_window"] = f"{amount}{unit[0]}"
                    flags["time_amount"] = int(amount)
                    flags["time_unit"] = unit

        port_match = _PORT_RE.search(raw)
        if port_match:
            flags["port"] = int(port_match.group(1))

        pid_match = _PID_RE.search(raw)
        if pid_match:
            flags["pid"] = int(pid_match.group(1))

        ext_matches = _EXT_RE.findall(raw.lower())
        if ext_matches:
            flags["extensions"] = sorted(set(ext_matches))

        # Light heuristic: bare *.ext glob in the query.
        glob_match = re.findall(r"\*\.[A-Za-z0-9]+", raw)
        if glob_match:
            flags["globs"] = glob_match

        # Negation flag — flips composer behavior for "exclude" cases.
        if any(w in tokens for w in {"exclude", "without", "not", "ignore", "except"}):
            flags["negate"] = True

        if any(w in tokens for w in {"recursive", "recursively"}):
            flags["recursive"] = True
        if any(w in tokens for w in {"force", "forcefully"}):
            flags["force"] = True
        if any(w in tokens for w in {"verbose"}):
            flags["verbose"] = True

        # Top-N detection: "top 10", "10 biggest".
        if numbers:
            for tok_idx, tok in enumerate(tokens):
                if tok in {"top", "first", "last", "head", "tail"} and tok_idx + 1 < len(tokens):
                    nxt = tokens[tok_idx + 1]
                    if nxt.isdigit():
                        flags["limit"] = int(nxt)
                        break
            if "limit" not in flags:
                # Fall back to the first integer present.
                flags["limit"] = numbers[0]

        ctx.parsed = ParsedQuery(
            raw=raw,
            tokens=tokens,
            verbs=verbs,
            objects=objects,
            qualifiers=qualifiers,
            numbers=numbers,
            paths=paths,
            quoted=quoted,
            flags=flags,
        )
        ctx.note(
            f"parser: {len(tokens)} tokens, "
            f"{len(verbs)} verbs, {len(objects)} objects"
        )
