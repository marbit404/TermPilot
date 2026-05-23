"""SafetyAuditor — risk scan for the composed command.

The auditor walks a list of compiled regex patterns, each tagged with a
severity weight. Matched patterns accumulate into a numeric score that
maps to a final ``risk_level`` (low/medium/high/critical). The auditor
also emits human-readable warnings the CLI surfaces before execution.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from src.models.context import PilotContext
from src.models.schemas import SafetyVerdict
from src.modules.base import Module


@dataclass(frozen=True)
class RiskPattern:
    """A single regex-based risk rule."""

    label: str
    pattern: re.Pattern[str]
    severity: str  # low | medium | high | critical
    message: str


def _re(p: str) -> re.Pattern[str]:
    return re.compile(p, re.IGNORECASE)


# Order matters only for matched_patterns reporting; scoring uses sums.
PATTERNS: tuple[RiskPattern, ...] = (
    # ---------- critical -----------------------------------------------
    RiskPattern(
        "rm_rf_root",
        _re(r"\brm\b\s+(?:-[a-zA-Z]*r[a-zA-Z]*\s+|-[a-zA-Z]*f[a-zA-Z]*\s+|--recursive\s+|--force\s+){1,3}\s*/\s*(?:$|\s|;|&|\|)"),
        "critical",
        "Recursive deletion at filesystem root.",
    ),
    RiskPattern(
        "rm_rf_home",
        _re(r"\brm\b\s+-[a-zA-Z]*[rf][a-zA-Z]*\s+~(?:/|$|\s)"),
        "critical",
        "Recursive deletion of $HOME.",
    ),
    RiskPattern(
        "dd_to_disk",
        _re(r"\bdd\b[^|;]*\bof=/dev/(?:sd[a-z]|nvme|disk|hd[a-z]|xvd)"),
        "critical",
        "dd writing directly to a block device — irreversible.",
    ),
    RiskPattern(
        "mkfs_disk",
        _re(r"\bmkfs(?:\.[a-z0-9]+)?\b\s+/dev/"),
        "critical",
        "Formatting a block device.",
    ),
    RiskPattern(
        "fork_bomb",
        _re(r":\(\)\s*\{\s*:\|:&\s*\}\s*;?\s*:"),
        "critical",
        "Classic fork-bomb pattern.",
    ),
    RiskPattern(
        "shred_disk",
        _re(r"\bshred\b.*\s/dev/"),
        "critical",
        "shred targeting a block device.",
    ),
    # ---------- high ---------------------------------------------------
    RiskPattern(
        "rm_rf_generic",
        _re(r"\brm\b\s+-[a-zA-Z]*r[a-zA-Z]*f?\b"),
        "high",
        "Recursive rm — verify the target path before running.",
    ),
    RiskPattern(
        "chmod_777",
        _re(r"\bchmod\b\s+(?:-R\s+)?0?777\b"),
        "high",
        "Granting world-writable permissions.",
    ),
    RiskPattern(
        "curl_pipe_sh",
        _re(r"\bcurl\b[^|]*\|\s*(?:sudo\s+)?(?:bash|sh|zsh)\b"),
        "high",
        "Piping a remote download straight into a shell.",
    ),
    RiskPattern(
        "wget_pipe_sh",
        _re(r"\bwget\b[^|]*\|\s*(?:sudo\s+)?(?:bash|sh|zsh)\b"),
        "high",
        "Piping a remote download straight into a shell.",
    ),
    RiskPattern(
        "eval_remote",
        _re(r"\beval\b\s+\"?\$\(curl"),
        "high",
        "eval-ing remote content.",
    ),
    RiskPattern(
        "git_force_push",
        _re(r"\bgit\s+push\b.*--force(?!-with-lease)"),
        "high",
        "Force push without --force-with-lease can clobber history.",
    ),
    # ---------- medium -------------------------------------------------
    RiskPattern(
        "sudo_anywhere",
        _re(r"\bsudo\b"),
        "medium",
        "Runs with elevated privileges.",
    ),
    RiskPattern(
        "kill_minus_9",
        _re(r"\bkill\b\s+-9\b"),
        "medium",
        "SIGKILL skips graceful shutdown.",
    ),
    RiskPattern(
        "rm_force",
        _re(r"\brm\b\s+-f\b"),
        "medium",
        "Force-deleting without prompts.",
    ),
    RiskPattern(
        "fuser_kill",
        _re(r"\bfuser\b\s+-k\b"),
        "medium",
        "fuser -k forcefully terminates processes.",
    ),
    RiskPattern(
        "wildcard_root",
        _re(r"\s/\*(?:\s|$)"),
        "medium",
        "Wildcard expansion at filesystem root.",
    ),
    # ---------- low ----------------------------------------------------
    RiskPattern(
        "redirect_overwrite",
        _re(r"(?<!>)>(?!>)\s*[^/\s]"),
        "low",
        "Single > overwrites the destination file.",
    ),
    RiskPattern(
        "background_run",
        _re(r"\s&\s*$"),
        "low",
        "Command will be backgrounded.",
    ),
)


_DEFAULT_WEIGHTS = {"low": 1, "medium": 3, "high": 6, "critical": 10}
_DEFAULT_CUTOFFS = {"medium": 3, "high": 6, "critical": 10}


class SafetyAuditor(Module):
    """Score the composed command and emit a SafetyVerdict."""

    name = "safety_auditor"
    optional = True

    def __init__(self, config=None) -> None:
        super().__init__(config)
        weights = self.cfg("weights") or {}
        cutoffs = self.cfg("cutoffs") or {}
        self.weights: dict[str, int] = {**_DEFAULT_WEIGHTS, **{k: int(v) for k, v in weights.items()}}
        self.cutoffs: dict[str, int] = {**_DEFAULT_CUTOFFS, **{k: int(v) for k, v in cutoffs.items()}}

    def process(self, ctx: PilotContext) -> None:
        cmd = ctx.composed_command or ""
        if not cmd:
            ctx.safety = SafetyVerdict(
                risk_level="low",
                score=0,
                advice="No command produced — nothing to audit.",
            )
            return

        score = 0
        matched: list[str] = []
        warnings: list[str] = []
        highest_severity = "low"

        for rule in PATTERNS:
            if rule.pattern.search(cmd):
                matched.append(rule.label)
                warnings.append(f"[{rule.severity}] {rule.message}")
                score += self.weights.get(rule.severity, 1)
                if self._severity_rank(rule.severity) > self._severity_rank(highest_severity):
                    highest_severity = rule.severity

        risk_level = self._score_to_level(score, highest_severity)
        requires_confirm = risk_level in {"high", "critical"}

        advice = ""
        if risk_level == "critical":
            advice = "Refuse to run without a manual review. Consider a dry-run alternative."
        elif risk_level == "high":
            advice = "Read the command carefully. Add --dry-run or a smaller scope first."
        elif risk_level == "medium":
            advice = "Double-check the target before pressing Enter."

        ctx.safety = SafetyVerdict(
            risk_level=risk_level,
            score=score,
            matched_patterns=matched,
            warnings=warnings,
            requires_confirm=requires_confirm,
            advice=advice,
        )
        ctx.note(
            f"safety_auditor: level={risk_level} score={score} "
            f"matches={len(matched)}"
        )

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _severity_rank(level: str) -> int:
        return {"low": 1, "medium": 2, "high": 3, "critical": 4}.get(level, 1)

    def _score_to_level(self, score: int, highest_severity: str) -> str:
        # Promote at least to highest individual severity matched.
        level = highest_severity
        if score >= self.cutoffs.get("critical", 10):
            level = self._max(level, "critical")
        elif score >= self.cutoffs.get("high", 6):
            level = self._max(level, "high")
        elif score >= self.cutoffs.get("medium", 3):
            level = self._max(level, "medium")
        return level

    @staticmethod
    def _max(a: str, b: str) -> str:
        order = ["low", "medium", "high", "critical"]
        return a if order.index(a) >= order.index(b) else b
