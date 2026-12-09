"""Optional strategy runtime interface.

The plugin owns its strategy-specific decision engine. The platform invokes the
registered runtime with explicit commands and never reinterprets its signals.
"""
from __future__ import annotations

from typing import Any, Mapping, Protocol, runtime_checkable


class StrategyRuntimeError(ValueError):
    """A plugin runtime rejected/failed a command (safe message)."""


@runtime_checkable
class StrategyRuntime(Protocol):
    def run(self, instance: Any, command: Mapping[str, Any]) -> Mapping[str, Any]:
        ...


def get_runtime(plugin_id: str) -> StrategyRuntime:
    from .registry import get_registry

    record = get_registry().get(plugin_id)
    runtime = record.plugin.runtime
    if runtime is None:
        raise StrategyRuntimeError(
            f"Plugin '{plugin_id}' does not expose a strategy runtime."
        )
    return runtime
