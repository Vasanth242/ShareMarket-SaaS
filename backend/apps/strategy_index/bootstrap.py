"""Register the trusted Index-avg plugin and synthetic provider at startup."""
from __future__ import annotations

import logging

from apps.plugins.context import build_context
from apps.plugins.registry import get_registry

from .config import DEFAULT_CONFIG
from .plugin import PLUGIN_ID, IndexAvgPlugin
from .provider import ensure_index_provider

logger = logging.getLogger("apps.strategy_index")


def register_index_plugin() -> None:
    try:
        ensure_index_provider()
    except Exception:
        logger.exception("Failed to register Index-avg market-data provider")
    registry = get_registry()
    if registry.exists(PLUGIN_ID):
        return
    plugin = IndexAvgPlugin()
    try:
        registry.register(plugin)
        registry.validate(PLUGIN_ID)
        registry.initialize(PLUGIN_ID, build_context(plugin.metadata))
        registry.configure(PLUGIN_ID, dict(DEFAULT_CONFIG))
    except Exception:  # never crash startup because of a plugin
        logger.exception("Failed to register Index-avg strategy plugin")
