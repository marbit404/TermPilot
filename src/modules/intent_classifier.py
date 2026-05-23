"""IntentClassifier — score 25+ intent categories via keyword + heuristic rules.

This is rule-based on purpose: TermPilot ships no model weights. Each
intent is defined as a :class:`IntentRule` containing keyword sets and
optional bonus predicates. Rules accumulate a real-valued score; the
highest scorer wins.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from src.models.context import PilotContext
from src.models.schemas import IntentResult, ParsedQuery
from src.modules.base import Module


@dataclass
class IntentRule:
    """A single intent definition."""

    name: str
    primary: tuple[str, ...] = ()
    secondary: tuple[str, ...] = ()
    objects: tuple[str, ...] = ()
    qualifiers: tuple[str, ...] = ()
    bonus: Callable[[ParsedQuery], float] | None = None
    base_weight: float = 0.0
    matched: list[str] = field(default_factory=list)

    def score(self, parsed: ParsedQuery) -> tuple[float, list[str]]:
        """Return (score, matched_keywords) for the parsed query."""
        score = self.base_weight
        matched: list[str] = []

        token_set = set(parsed.tokens)
        for kw in self.primary:
            if kw in token_set:
                score += 2.0
                matched.append(kw)
        for kw in self.secondary:
            if kw in token_set:
                score += 1.0
                matched.append(kw)
        for kw in self.objects:
            if kw in token_set:
                score += 1.5
                matched.append(kw)
        for kw in self.qualifiers:
            if kw in token_set:
                score += 0.75
                matched.append(kw)
        if self.bonus is not None:
            score += self.bonus(parsed)
        return score, matched


# ----------------------------------------------------------------------
# Bonus predicates
# ----------------------------------------------------------------------
def _has_port(p: ParsedQuery) -> float:
    return 2.0 if "port" in p.flags else 0.0


def _has_pid(p: ParsedQuery) -> float:
    return 2.0 if "pid" in p.flags else 0.0


def _has_time_window(p: ParsedQuery) -> float:
    return 1.5 if "time_window" in p.flags else 0.0


def _has_extension(p: ParsedQuery) -> float:
    return 1.5 if p.flags.get("extensions") or p.flags.get("globs") else 0.0


def _has_limit(p: ParsedQuery) -> float:
    return 0.75 if "limit" in p.flags else 0.0


def _looks_size_query(p: ParsedQuery) -> float:
    triggers = {"big", "biggest", "large", "largest", "size", "huge", "heaviest"}
    return 1.5 if any(t in p.tokens for t in triggers) else 0.0


# ----------------------------------------------------------------------
# Rule catalog — 25+ intents
# ----------------------------------------------------------------------
RULES: tuple[IntentRule, ...] = (
    IntentRule(
        "file_search",
        primary=("find", "locate", "search"),
        secondary=("show", "list"),
        objects=("file", "files"),
        bonus=_has_extension,
    ),
    IntentRule(
        "file_size_ranking",
        primary=("biggest", "largest", "heaviest"),
        secondary=("top", "show", "list", "rank"),
        objects=("file", "files", "directory", "directories", "folder", "folders"),
        qualifiers=("size",),
        bonus=lambda p: _has_limit(p) + _looks_size_query(p),
    ),
    IntentRule(
        "file_recent",
        primary=("recent", "modified", "changed", "newest"),
        secondary=("find", "show", "list"),
        objects=("file", "files"),
        bonus=lambda p: _has_time_window(p) + _has_extension(p),
    ),
    IntentRule(
        "grep_text",
        primary=("grep", "search", "match"),
        secondary=("find", "look", "show"),
        objects=("pattern", "text", "string", "line", "lines"),
        bonus=lambda p: 1.5 if p.quoted else 0.0,
    ),
    IntentRule(
        "extract_emails",
        primary=("extract",),
        secondary=("find", "list", "show"),
        objects=("email", "emails"),
        bonus=lambda p: 2.0 if "email" in p.tokens or "emails" in p.tokens else 0.0,
    ),
    IntentRule(
        "extract_urls",
        primary=("extract",),
        secondary=("find", "list", "show"),
        objects=("url", "urls"),
    ),
    IntentRule(
        "extract_ips",
        primary=("extract",),
        secondary=("find", "list", "show"),
        objects=("ip", "ips"),
    ),
    IntentRule(
        "process_list",
        primary=("show", "list"),
        secondary=("running",),
        objects=("process", "processes", "service", "services"),
    ),
    IntentRule(
        "process_kill",
        primary=("kill", "stop", "terminate"),
        secondary=("force",),
        objects=("process", "processes", "service", "daemon"),
        bonus=_has_pid,
    ),
    IntentRule(
        "kill_port",
        primary=("kill",),
        secondary=("free", "release", "stop"),
        objects=("port", "ports"),
        bonus=_has_port,
    ),
    IntentRule(
        "port_listen",
        primary=("show", "list"),
        secondary=("listening", "open"),
        objects=("port", "ports", "socket", "connection", "connections"),
        bonus=_has_port,
    ),
    IntentRule(
        "git_status",
        primary=("git",),
        secondary=("status", "show"),
        objects=("branch", "commit", "commits", "repo"),
        bonus=lambda p: 2.0 if "status" in p.tokens else 0.0,
    ),
    IntentRule(
        "git_log",
        primary=("git",),
        secondary=("log", "history", "show"),
        objects=("commit", "commits", "log", "logs"),
        bonus=lambda p: 2.0 if "log" in p.tokens or "log" in p.objects else 0.0,
    ),
    IntentRule(
        "git_diff",
        primary=("diff",),
        secondary=("git", "compare"),
        objects=("commit", "branch", "branches"),
    ),
    IntentRule(
        "git_branch",
        primary=("branch",),
        secondary=("git", "show", "list"),
        objects=("branch", "branches"),
    ),
    IntentRule(
        "archive_create",
        primary=("compress", "archive", "tar", "zip"),
        secondary=("create", "make", "build"),
        objects=("archive", "tarball", "directory", "folder", "file", "files"),
    ),
    IntentRule(
        "archive_extract",
        primary=("extract", "unpack", "untar", "unzip", "decompress"),
        secondary=("open",),
        objects=("archive", "tarball", "file"),
    ),
    IntentRule(
        "network_ping",
        primary=("ping",),
        secondary=("test", "check"),
        objects=("host", "hosts", "domain", "domains"),
    ),
    IntentRule(
        "network_download",
        primary=("download", "fetch", "wget", "curl", "pull"),
        secondary=("save",),
        objects=("file", "url", "archive"),
    ),
    IntentRule(
        "system_info",
        primary=("show",),
        secondary=("info", "version", "release"),
        objects=("os", "system", "kernel", "version"),
        bonus=lambda p: 1.5 if {"os", "system", "kernel"} & set(p.tokens) else 0.0,
    ),
    IntentRule(
        "disk_usage",
        primary=("show", "check"),
        secondary=("usage", "free", "available"),
        objects=("disk", "memory", "swap"),
        bonus=lambda p: 1.5 if {"disk", "memory", "swap", "ram"} & set(p.tokens) else 0.0,
    ),
    IntentRule(
        "memory_usage",
        primary=("show", "check"),
        secondary=("usage", "free"),
        objects=("memory", "ram", "swap"),
        bonus=lambda p: 2.0 if {"memory", "ram"} & set(p.tokens) else 0.0,
    ),
    IntentRule(
        "package_install",
        primary=("install",),
        secondary=("add",),
        objects=("package", "packages", "dep", "deps", "dependency"),
    ),
    IntentRule(
        "package_uninstall",
        primary=("uninstall", "remove"),
        secondary=("delete",),
        objects=("package", "packages", "dep", "dependency"),
    ),
    IntentRule(
        "permissions",
        primary=("change", "set", "fix"),
        secondary=("chmod", "chown"),
        objects=("permission", "permissions", "owner", "group"),
    ),
    IntentRule(
        "ssh_connect",
        primary=("ssh", "connect"),
        secondary=("login",),
        objects=("host", "server", "remote"),
    ),
    IntentRule(
        "rsync_copy",
        primary=("rsync", "sync"),
        secondary=("copy", "mirror"),
        objects=("file", "files", "directory", "remote"),
    ),
    IntentRule(
        "count_lines",
        primary=("count",),
        secondary=("how", "many", "wc"),
        objects=("line", "lines", "file", "files"),
    ),
    IntentRule(
        "sort_unique",
        primary=("dedup", "deduplicate", "uniq", "unique"),
        secondary=("sort", "filter"),
        objects=("line", "lines", "file"),
    ),
    IntentRule(
        "tail_log",
        primary=("tail", "follow", "watch", "monitor"),
        secondary=("show",),
        objects=("log", "logs", "file"),
    ),
    IntentRule(
        "docker_ps",
        primary=("docker",),
        secondary=("show", "list", "running"),
        objects=("container", "containers", "image", "images"),
    ),
    IntentRule(
        "kubectl_pods",
        primary=("kubectl", "k8s", "kubernetes"),
        secondary=("show", "list"),
        objects=("pod", "pods", "deployment"),
    ),
)


class IntentClassifier(Module):
    """Score every rule, pick the winner, attach confidence."""

    name = "intent_classifier"

    def __init__(self, config=None) -> None:
        super().__init__(config)
        self.min_score: float = float(self.cfg("min_score", 1.0))
        self.fallback: str = str(self.cfg("fallback", "generic_shell"))

    def process(self, ctx: PilotContext) -> None:
        if ctx.parsed is None:
            ctx.error("intent_classifier: parser output missing")
            ctx.intent = IntentResult(name=self.fallback, score=0.0, confidence="low")
            return

        scored: list[tuple[float, IntentRule, list[str]]] = []
        for rule in RULES:
            score, matched = rule.score(ctx.parsed)
            if score > 0:
                scored.append((score, rule, matched))

        scored.sort(key=lambda triple: triple[0], reverse=True)

        if not scored or scored[0][0] < self.min_score:
            ctx.intent = IntentResult(
                name=self.fallback,
                score=scored[0][0] if scored else 0.0,
                confidence="low",
                notes="no rule passed min_score",
            )
            ctx.note("intent_classifier: fell back to generic_shell")
            return

        best_score, best_rule, best_matched = scored[0]
        runner_up = ("", 0.0)
        if len(scored) >= 2:
            runner_up = (scored[1][1].name, scored[1][0])

        gap = best_score - runner_up[1]
        if best_score >= 4.5 and gap >= 1.5:
            confidence = "high"
        elif best_score >= 2.5:
            confidence = "medium"
        else:
            confidence = "low"

        ctx.intent = IntentResult(
            name=best_rule.name,
            score=round(best_score, 2),
            runner_up=runner_up[0],
            runner_up_score=round(runner_up[1], 2),
            matched_keywords=best_matched,
            confidence=confidence,
        )
        ctx.note(
            f"intent_classifier: {best_rule.name} ({best_score:.2f}) "
            f"runner_up={runner_up[0]} ({runner_up[1]:.2f})"
        )
