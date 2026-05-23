"""Modules package — the seven pipeline stages."""

from src.modules.base import Module, Pipeline
from src.modules.parser import Parser
from src.modules.intent_classifier import IntentClassifier
from src.modules.env_sniffer import EnvSniffer
from src.modules.command_composer import CommandComposer
from src.modules.safety_auditor import SafetyAuditor
from src.modules.history_replay import HistoryReplay
from src.modules.explain_mode import ExplainMode

__all__ = [
    "Module",
    "Pipeline",
    "Parser",
    "IntentClassifier",
    "EnvSniffer",
    "CommandComposer",
    "SafetyAuditor",
    "HistoryReplay",
    "ExplainMode",
]
