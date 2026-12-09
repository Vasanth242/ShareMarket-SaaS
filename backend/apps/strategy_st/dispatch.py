"""ST runtime dispatch by instance execution mode.

PAPER  -> existing paper step engine (unchanged).
LIVE   -> observation-only external runtime (no orders, no broker, no ST import).
"""
from __future__ import annotations

from typing import Any, Mapping

from apps.plugins.runtime import StrategyRuntimeError

from .external_runtime import StDailyTouchExternalRuntime


class StDailyTouchRuntime:
    def run(self, instance, command: Mapping[str, Any]) -> Mapping[str, Any]:
        mode = str(getattr(instance, "execution_mode", "PAPER")).upper()
        if mode == "LIVE":
            return StDailyTouchExternalRuntime().run(instance, command)
        if mode != "PAPER":
            raise StrategyRuntimeError(f"Unsupported execution mode: {mode}")
        if getattr(instance, "plugin_id", "") != "st-daily-touch":
            raise StrategyRuntimeError("Not an ST strategy instance.")

        from .runtime import StDailyTouchRuntime as PaperRuntime

        return PaperRuntime().run(instance, command)
