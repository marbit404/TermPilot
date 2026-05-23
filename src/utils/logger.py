"""Rich-formatted logger shared by the pipeline."""

from __future__ import annotations

import logging
from typing import Any

try:
    from rich.logging import RichHandler  # type: ignore
    _HAS_RICH = True
except Exception:  # pragma: no cover - rich is a hard dep but stay safe
    _HAS_RICH = False


def get_logger(name: str = "termpilot", level: int | str = logging.INFO) -> logging.Logger:
    """Return a configured logger; safe to call repeatedly."""
    logger = logging.getLogger(name)
    if getattr(logger, "_termpilot_init", False):
        return logger
    logger.setLevel(level)
    handler: Any
    if _HAS_RICH:
        handler = RichHandler(rich_tracebacks=False, show_path=False, show_time=False)
        handler.setFormatter(logging.Formatter("%(message)s"))
    else:  # pragma: no cover - fallback path
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))
    logger.addHandler(handler)
    logger.propagate = False
    logger._termpilot_init = True  # type: ignore[attr-defined]
    return logger
