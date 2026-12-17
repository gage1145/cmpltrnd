"""Core types and method registry for the trending engine.

This package must not import Django: it is pure statistics so it can be
unit-tested in isolation and reused by monitors, the evaluator and backtests.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, ClassVar


@dataclass(frozen=True)
class TrendInput:
    """A complaint time series, oldest period first.

    ``denominators`` (e.g. units shipped per period) are required by rate-based
    methods such as the p-chart; count-based methods use them when present.
    """

    periods: Sequence[Any]
    counts: Sequence[float]
    denominators: Sequence[float] | None = None

    def __post_init__(self):
        if len(self.periods) != len(self.counts):
            raise ValueError('periods and counts must be the same length')
        if self.denominators is not None:
            if len(self.denominators) != len(self.counts):
                raise ValueError('denominators and counts must be the same length')
            if any(d <= 0 for d in self.denominators):
                raise ValueError('denominators must be positive')

    @property
    def rates(self) -> list[float] | None:
        if self.denominators is None:
            return None
        return [c / d for c, d in zip(self.counts, self.denominators)]

    def __len__(self) -> int:
        return len(self.counts)


@dataclass
class Result:
    signal: bool
    stats: dict[str, Any] = field(default_factory=dict)
    plot_data: dict[str, Any] = field(default_factory=dict)
    message: str = ''


class Method(ABC):
    """A trending method. Subclasses declare ``name`` and default ``params``."""

    name: ClassVar[str]
    default_params: ClassVar[dict[str, Any]] = {}

    def resolve_params(self, params: dict[str, Any] | None) -> dict[str, Any]:
        params = params or {}
        unknown = set(params) - set(self.default_params)
        if unknown:
            raise ValueError(f'{self.name}: unknown params {sorted(unknown)}')
        return {**self.default_params, **params}

    def evaluate(self, data: TrendInput, params: dict[str, Any] | None = None) -> Result:
        return self._evaluate(data, self.resolve_params(params))

    @abstractmethod
    def _evaluate(self, data: TrendInput, params: dict[str, Any]) -> Result: ...


_REGISTRY: dict[str, Method] = {}


def register(cls: type[Method]) -> type[Method]:
    if cls.name in _REGISTRY:
        raise ValueError(f'method {cls.name!r} already registered')
    _REGISTRY[cls.name] = cls()
    return cls


def get_method(name: str) -> Method:
    try:
        return _REGISTRY[name]
    except KeyError:
        raise KeyError(f'unknown trending method {name!r}; available: {available_methods()}') from None


def available_methods() -> list[str]:
    return sorted(_REGISTRY)
