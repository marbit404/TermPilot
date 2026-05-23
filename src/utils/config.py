"""YAML config loader with env-variable overrides."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml


class ConfigError(RuntimeError):
    """Raised when the config file is malformed."""


_DEFAULT_PATH = Path(__file__).resolve().parents[2] / "config" / "default.yaml"


def load_config(path: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    """Load YAML config and apply ``TERMPILOT_*`` env overrides.

    Lookup order:
      1. explicit *path* argument
      2. ``TERMPILOT_CONFIG`` env var
      3. packaged ``config/default.yaml``
    """
    target = Path(path) if path else None
    if target is None:
        env_path = os.environ.get("TERMPILOT_CONFIG")
        target = Path(env_path) if env_path else _DEFAULT_PATH

    if not target.exists():
        raise ConfigError(f"config file not found: {target}")

    try:
        data = yaml.safe_load(target.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:  # pragma: no cover - defensive
        raise ConfigError(f"invalid YAML in {target}: {exc}") from exc

    if not isinstance(data, dict):
        raise ConfigError(f"config root must be a mapping, got {type(data).__name__}")

    _apply_env_overrides(data)
    return data


def _apply_env_overrides(data: dict[str, Any]) -> None:
    """``TERMPILOT_DIALECT_DEFAULT=fish`` -> data['dialect']['default']='fish'."""
    prefix = "TERMPILOT_"
    for key, value in os.environ.items():
        if not key.startswith(prefix) or key == "TERMPILOT_CONFIG":
            continue
        path = key[len(prefix):].lower().split("_")
        if not path:
            continue
        cursor: Any = data
        for part in path[:-1]:
            if not isinstance(cursor, dict):
                break
            cursor = cursor.setdefault(part, {})
        if isinstance(cursor, dict):
            cursor[path[-1]] = _coerce(value)


def _coerce(value: str) -> Any:
    low = value.lower()
    if low in {"true", "yes", "on"}:
        return True
    if low in {"false", "no", "off"}:
        return False
    try:
        if "." in value:
            return float(value)
        return int(value)
    except ValueError:
        return value
