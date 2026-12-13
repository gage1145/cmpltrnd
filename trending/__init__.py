"""Pure-Python statistical trending engine. Must not import Django."""

from .base import Method, Result, TrendInput, available_methods, get_method, register

# Importing the method modules registers them.
from . import mann_kendall, p_chart  # noqa: E402,F401

__all__ = ['Method', 'Result', 'TrendInput', 'available_methods', 'get_method', 'register']
