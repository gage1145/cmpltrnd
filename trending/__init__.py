"""Pure-Python statistical trending engine. Must not import Django."""

# Importing the method modules registers them.
from . import mann_kendall, p_chart  # noqa: F401
from .base import Method, Result, TrendInput, available_methods, get_method, register

__all__ = ['Method', 'Result', 'TrendInput', 'available_methods', 'get_method', 'register']
