"""Templates package — command catalog + dialect adaptation."""

from src.templates.catalog import CATALOG, render
from src.templates.dialect import adapt, profile_for, history_path_for

__all__ = ["CATALOG", "render", "adapt", "profile_for", "history_path_for"]
