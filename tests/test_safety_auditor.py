"""SafetyAuditor tests."""
from __future__ import annotations

from src.models.context import PilotContext
from src.models.schemas import SafetyVerdict
from src.modules.base import Module
from src.modules.safety_auditor import SafetyAuditor


def _audit(command: str) -> SafetyVerdict:
    ctx = PilotContext(query="x")
    ctx.composed_command = command
    SafetyAuditor().process(ctx)
    assert ctx.safety is not None
    return ctx.safety


def test_benign_list_files_is_low():
    v = _audit("ls -la")
    assert v.risk_level == "low"


def test_destructive_query_via_pilot_is_elevated(pilot):
    s = pilot.ask("force remove the entire / directory recursively")
    assert s.safety.risk_level in {"medium", "high", "critical"} or s.command == ""


def test_dd_to_disk_is_critical():
    v = _audit("dd if=/dev/zero of=/dev/sda bs=1M")
    assert v.risk_level == "critical"


def test_risk_level_value_is_in_known_set():
    v = _audit("rm -rf /tmp/something")
    assert v.risk_level in {"low", "medium", "high", "critical"}


def test_score_is_non_negative():
    v = _audit("echo hello")
    assert v.score >= 0


def test_empty_command_yields_low():
    v = _audit("")
    assert v.risk_level == "low"
    assert v.score == 0


def test_sudo_rm_rf_root_catches_multiple_flags():
    v = _audit("sudo rm -rf / ")
    assert len(v.matched_patterns) >= 2
    assert v.risk_level in {"high", "critical"}


def test_safety_auditor_is_module_subclass():
    assert issubclass(SafetyAuditor, Module)


def test_warnings_is_list():
    v = _audit("chmod 777 /etc/passwd")
    assert isinstance(v.warnings, list)


def test_long_benign_command_score_bounded():
    v = _audit("echo " + "abc " * 200)
    assert v.risk_level == "low"
    assert v.score < 5
