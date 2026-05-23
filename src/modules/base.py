"""Module — abstract base class for the 7 pipeline stages.

All TermPilot modules are *synchronous*. Each implementation overrides
:py:meth:`process` which receives a mutable :class:`PilotContext` and
returns the same context after writing its slice of state.

This deliberately avoids any async/await machinery — TermPilot is a
single-process CLI tool, not a server, and a synchronous pipeline keeps
debugging straightforward.
"""

from __future__ import annotations

import abc
import time
from typing import Any

from src.models.context import PilotContext
from src.utils.logger import get_logger


class Module(abc.ABC):
    """Base class for every pipeline stage."""

    #: Short identifier — used in logs and Pipeline diagnostics.
    name: str = "module"

    #: Whether the stage is allowed to fail silently. When ``False`` a
    #: raised exception aborts the pipeline; when ``True`` the error is
    #: recorded on the context and execution continues.
    optional: bool = False

    def __init__(self, config: dict[str, Any] | None = None) -> None:
        self.config: dict[str, Any] = dict(config or {})
        self.log = get_logger(f"termpilot.{self.name}")

    # ------------------------------------------------------------------
    # public API
    # ------------------------------------------------------------------
    def run(self, ctx: PilotContext) -> PilotContext:
        """Wrapper around :py:meth:`process` with timing + error capture."""
        started = time.perf_counter()
        try:
            self.process(ctx)
        except Exception as exc:  # pragma: no cover - safety net
            msg = f"{self.name}: {type(exc).__name__}: {exc}"
            ctx.error(msg)
            if not self.optional:
                raise
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        ctx.note(f"{self.name} took {elapsed_ms:.1f}ms")
        return ctx

    @abc.abstractmethod
    def process(self, ctx: PilotContext) -> None:
        """Mutate *ctx* in-place. Subclasses must implement."""

    # ------------------------------------------------------------------
    # convenience accessors
    # ------------------------------------------------------------------
    def cfg(self, key: str, default: Any = None) -> Any:
        """Read a value from this module's config slice."""
        return self.config.get(key, default)

    def __repr__(self) -> str:  # pragma: no cover - cosmetic
        return f"<Module {self.name!r}>"


class Pipeline:
    """Helper that chains a sequence of Modules.

    The TermPilot facade builds one of these per ask() call. Pipeline
    is intentionally tiny — its only job is to call each module's
    :py:meth:`Module.run` against a shared context.
    """

    def __init__(self, modules: list[Module] | None = None) -> None:
        self.modules: list[Module] = list(modules or [])

    def add(self, module: Module) -> "Pipeline":
        self.modules.append(module)
        return self

    def execute(self, ctx: PilotContext) -> PilotContext:
        for module in self.modules:
            module.run(ctx)
        return ctx

    def __len__(self) -> int:
        return len(self.modules)

    def __iter__(self):
        return iter(self.modules)
