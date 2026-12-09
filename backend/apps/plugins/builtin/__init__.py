"""Trusted built-in plugin declarations.

Registration is explicit and code-level. There is no dynamic import of external
code, ZIP upload or marketplace loader.
"""
from __future__ import annotations

from ..contract import StrategyPlugin
from .dummy_alpha import DummyMomentumPlugin
from .dummy_beta import DummyMeanReversionPlugin

__all__ = ["DummyMomentumPlugin", "DummyMeanReversionPlugin", "get_builtin_plugin_classes"]


def get_builtin_plugin_classes() -> list[type[StrategyPlugin]]:
    return [DummyMomentumPlugin, DummyMeanReversionPlugin]
