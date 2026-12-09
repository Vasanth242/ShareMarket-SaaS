"""Plugin system exceptions (safe messages; no internal details leaked to API)."""
from __future__ import annotations


class PluginError(Exception):
    """Base for plugin-system errors."""


class PluginMetadataError(PluginError):
    pass


class PluginRegistrationError(PluginError):
    pass


class PluginNotFound(PluginError):
    pass


class PluginStateError(PluginError):
    pass


class PluginLifecycleError(PluginError):
    pass


class PluginConfigError(PluginError):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("Invalid configuration: " + "; ".join(errors))
