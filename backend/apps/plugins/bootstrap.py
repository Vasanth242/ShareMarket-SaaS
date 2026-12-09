"""Bootstrap the trusted built-in plugins into the process registry.

Drives each dummy through validate → initialize → configure(defaults) so it is
READY and inspectable. READY means "validated and configured", NOT "executing".
No trading, DB writes or external calls occur.
"""
from __future__ import annotations

import logging

from .builtin import get_builtin_plugin_classes
from .context import build_context
from .registry import PluginRegistry, get_registry

logger = logging.getLogger("apps.plugins.bootstrap")


def register_builtin_plugins(registry: PluginRegistry | None = None) -> None:
    registry = registry or get_registry()
    for plugin_cls in get_builtin_plugin_classes():
        plugin = plugin_cls()
        plugin_id = plugin.metadata.plugin_id
        try:
            registry.register(plugin)
            registry.validate(plugin_id)
            registry.initialize(plugin_id, build_context(plugin.metadata))
            registry.configure(plugin_id, dict(plugin.metadata.default_config))
            logger.info("Bootstrapped plugin %s", plugin_id)
        except Exception:  # never crash app startup because of a plugin
            logger.exception("Failed to bootstrap plugin %s", plugin_id)
