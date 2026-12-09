"""Register the trusted ST plugin at startup (in-memory; no trading)."""
from __future__ import annotations

import logging

from apps.plugins.context import build_context
from apps.plugins.registry import get_registry

from .config import DEFAULT_CONFIG
from .plugin import PLUGIN_ID, StDailyTouchPlugin

logger = logging.getLogger("apps.strategy_st")


def register_st_plugin() -> None:
    registry = get_registry()
    if registry.exists(PLUGIN_ID):
        return
    plugin = StDailyTouchPlugin()
    try:
        registry.register(plugin)
        registry.validate(PLUGIN_ID)
        registry.initialize(PLUGIN_ID, build_context(plugin.metadata))
        registry.configure(PLUGIN_ID, dict(DEFAULT_CONFIG))
    except Exception:  # never crash startup because of a plugin
        logger.exception("Failed to register ST strategy plugin")
