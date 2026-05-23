"""SafetyAuditor pattern + helper tests."""
from __future__ import annotations

import re

import pytest

from src.modules.safety_auditor import RiskPattern, SafetyAuditor, _re


def test_risk_pattern_is_frozen():
    rp = RiskPattern(label="x", pattern=re.compile("a"), severity="low", message="m")
    with pytest.raises(Exception):
        rp.label = "y"  # type: ignore[misc]


def test_re_compiles_pattern():
    pat = _re(r"\bfoo\b")
    assert isinstance(pat, re.Pattern)
    assert pat.search("FOO bar") is not None  # case-insensitive flag is set.


def test_severity_rank_orders_levels():
    rank = SafetyAuditor._severity_rank
    assert rank("low") < rank("medium") < rank("high") < rank("critical")


def test_score_to_level_returns_valid_level():
    auditor = SafetyAuditor()
    out = auditor._score_to_level(0, "low")
    assert out in {"low", "medium", "high", "critical"}
    out = auditor._score_to_level(100, "low")
    assert out in {"high", "critical"}


def test_max_picks_higher_severity():
    assert SafetyAuditor._max("low", "high") == "high"
    assert SafetyAuditor._max("critical", "medium") == "critical"
    assert SafetyAuditor._max("medium", "medium") == "medium"
