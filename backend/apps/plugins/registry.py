"""Trusted, in-process plugin registry.

Only explicitly registered, trusted plugin instances are accepted. There is no
arbitrary import, ZIP upload or dynamic marketplace loader.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import Enum
from threading import RLock
from typing import Iterable

from .contract import PluginHealth, PluginMetadata, StrategyPlugin
from .context import StrategyContext
from .errors import (
    PluginLifecycleError,
    PluginNotFound,
    PluginRegistrationError,
    PluginStateError,
)

logger = logging.getLogger("apps.plugins.registry")


class PluginState(str, Enum):
    REGISTERED = "REGISTERED"
    VALIDATED = "VALIDATED"
    INITIALIZED = "INITIALIZED"
    READY = "READY"
    DISABLED = "DISABLED"
    ERROR = "ERROR"


_ALLOWED_TRANSITIONS: dict[PluginState, set[PluginState]] = {
    PluginState.REGISTERED: {PluginState.VALIDATED},
    PluginState.VALIDATED: {PluginState.INITIALIZED},
    PluginState.INITIALIZED: {PluginState.READY},
    PluginState.READY: {PluginState.DISABLED},
    PluginState.DISABLED: {PluginState.READY},
    PluginState.ERROR: set(),
}


@dataclass
class PluginRecord:
    metadata: PluginMetadata
    plugin: StrategyPlugin
    state: PluginState = PluginState.REGISTERED
    error: str | None = None
    config: dict | None = field(default=None)


class PluginRegistry:
    def __init__(self) -> None:
        self._records: dict[str, PluginRecord] = {}
        self._lock = RLock()

    # --- registration & discovery ---------------------------------------
    def register(self, plugin: StrategyPlugin) -> PluginRecord:
        try:
            metadata = plugin.metadata
            metadata.validate()
        except Exception as exc:  # metadata problems -> registration error
            raise PluginRegistrationError(str(exc)) from exc

        with self._lock:
            if metadata.plugin_id in self._records:
                raise PluginRegistrationError(
                    f"Plugin '{metadata.plugin_id}' is already registered."
                )
            record = PluginRecord(metadata=metadata, plugin=plugin)
            self._records[metadata.plugin_id] = record
            logger.info("Registered plugin %s (%s)", metadata.plugin_id, metadata.plugin_version)
            return record

    def get(self, plugin_id: str) -> PluginRecord:
        record = self._records.get(plugin_id)
        if record is None:
            raise PluginNotFound(f"Plugin '{plugin_id}' is not registered.")
        return record

    def all(self) -> list[PluginRecord]:
        return sorted(self._records.values(), key=lambda r: r.metadata.plugin_id)

    def ids(self) -> list[str]:
        return sorted(self._records)

    def exists(self, plugin_id: str) -> bool:
        return plugin_id in self._records

    def find_by_strategy_slug(self, strategy_slug: str) -> PluginRecord | None:
        for record in self._records.values():
            if record.metadata.strategy_slug == strategy_slug:
                return record
        return None

    # --- lifecycle -------------------------------------------------------
    def _transition(self, record: PluginRecord, target: PluginState) -> None:
        allowed = _ALLOWED_TRANSITIONS.get(record.state, set())
        if target not in allowed:
            raise PluginStateError(
                f"Cannot move plugin '{record.metadata.plugin_id}' from "
                f"{record.state.value} to {target.value}."
            )

    def validate(self, plugin_id: str) -> PluginRecord:
        record = self.get(plugin_id)
        self._transition(record, PluginState.VALIDATED)
        try:
            record.plugin.validate_metadata()
        except Exception as exc:
            record.state = PluginState.ERROR
            record.error = str(exc)
            logger.warning("Plugin %s validation failed: %s", plugin_id, exc)
            raise PluginLifecycleError(str(exc)) from exc
        record.state = PluginState.VALIDATED
        record.error = None
        return record

    def initialize(self, plugin_id: str, context: StrategyContext) -> PluginRecord:
        record = self.get(plugin_id)
        self._transition(record, PluginState.INITIALIZED)
        try:
            record.plugin.initialize(context)
        except Exception as exc:
            record.state = PluginState.ERROR
            record.error = str(exc)
            logger.warning("Plugin %s initialization failed: %s", plugin_id, exc)
            raise PluginLifecycleError(str(exc)) from exc
        record.state = PluginState.INITIALIZED
        record.error = None
        return record

    def configure(self, plugin_id: str, config: dict) -> PluginRecord:
        record = self.get(plugin_id)
        self._transition(record, PluginState.READY)
        try:
            record.plugin.configure(config)
        except Exception as exc:
            record.state = PluginState.ERROR
            record.error = str(exc)
            logger.warning("Plugin %s configuration failed: %s", plugin_id, exc)
            raise PluginLifecycleError(str(exc)) from exc
        record.state = PluginState.READY
        record.config = dict(config)
        record.error = None
        return record

    def disable(self, plugin_id: str) -> PluginRecord:
        record = self.get(plugin_id)
        self._transition(record, PluginState.DISABLED)
        record.state = PluginState.DISABLED
        return record

    def enable(self, plugin_id: str) -> PluginRecord:
        record = self.get(plugin_id)
        self._transition(record, PluginState.READY)
        record.state = PluginState.READY
        return record

    def health(self, plugin_id: str) -> PluginHealth:
        record = self.get(plugin_id)
        try:
            return record.plugin.health()
        except Exception as exc:  # health must never crash the registry
            logger.warning("Plugin %s health check failed: %s", plugin_id, exc)
            return PluginHealth.fail("health check failed")

    def cleanup(self, plugin_id: str) -> None:
        record = self.get(plugin_id)
        try:
            record.plugin.cleanup()
        finally:
            with self._lock:
                self._records.pop(plugin_id, None)
            logger.info("Cleaned up plugin %s", plugin_id)


_default_registry = PluginRegistry()


def get_registry() -> PluginRegistry:
    return _default_registry


def reset_default_registry() -> PluginRegistry:
    """Test/utility helper: replace the process-wide registry."""
    global _default_registry
    _default_registry = PluginRegistry()
    return _default_registry


def register_many(registry: PluginRegistry, plugins: Iterable[StrategyPlugin]) -> None:
    for plugin in plugins:
        registry.register(plugin)
