"""Pipeline orchestration tests."""
from __future__ import annotations

from src.models.context import PilotContext
from src.modules.base import Module, Pipeline


class _Counter(Module):
    """Tiny module that records its own execution order."""

    name = "counter"

    def __init__(self, label: str, log: list[str]) -> None:
        super().__init__()
        self.label = label
        self._log = log

    def process(self, ctx: PilotContext) -> None:
        self._log.append(self.label)


def test_empty_pipeline_len():
    assert len(Pipeline()) == 0


def test_pipeline_add_returns_self_for_chaining():
    log: list[str] = []
    p = Pipeline()
    a = _Counter("a", log)
    b = _Counter("b", log)
    chained = p.add(a).add(b)
    assert chained is p
    assert len(p) == 2


def test_pipeline_executes_in_order():
    log: list[str] = []
    p = Pipeline([_Counter("first", log), _Counter("second", log), _Counter("third", log)])
    ctx = PilotContext(query="x")
    p.execute(ctx)
    assert log == ["first", "second", "third"]


def test_pipeline_iter_yields_modules():
    log: list[str] = []
    mods = [_Counter("a", log), _Counter("b", log)]
    p = Pipeline(mods)
    assert list(p) == mods


def test_pipeline_len_reflects_modules():
    log: list[str] = []
    p = Pipeline()
    p.add(_Counter("a", log))
    p.add(_Counter("b", log))
    assert len(p) == 2


def test_pipeline_empty_execute_returns_same_ctx():
    p = Pipeline()
    ctx = PilotContext(query="hi")
    out = p.execute(ctx)
    assert out is ctx
    assert ctx.query == "hi"
