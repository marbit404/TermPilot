"""Utility helpers shared across modules."""

from src.utils.config import load_config, ConfigError
from src.utils.logger import get_logger
from src.utils.shell import detect_shell, shell_quote, escape_arg
from src.utils.text import (
    tokenize,
    normalize,
    fuzzy_ratio,
    extract_numbers,
    extract_quoted,
    extract_paths,
)
from src.utils.colors import severity_color

__all__ = [
    "load_config",
    "ConfigError",
    "get_logger",
    "detect_shell",
    "shell_quote",
    "escape_arg",
    "tokenize",
    "normalize",
    "fuzzy_ratio",
    "extract_numbers",
    "extract_quoted",
    "extract_paths",
    "severity_color",
]
