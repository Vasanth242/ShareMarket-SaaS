"""ST plugin runtime for LIVE mode: observation only.

PAPER mode keeps using the existing paper step engine. LIVE mode never trades,
never imports ST, and never contacts a broker: it returns read-only integration
status derived from adapter snapshots.
"""
from __future__ import annotations

from typing import Any, Mapping

from apps.plugins.runtime import StrategyRuntimeError


class StDailyTouchExternalRuntime:
    def run(self, instance, command: Mapping[str, Any]) -> Mapping[str, Any]:
        from apps.integration.observability import integration_status

        action = command.get("action")
        if action != "status":
            raise StrategyRuntimeError(
                "ST LIVE runtime is observation-only; supported action is 'status'."
            )
        if getattr(instance, "execution_mode", "") != "LIVE":
            raise StrategyRuntimeError("External runtime requires a LIVE instance.")
        return {
            "actions": [{"type": "INTEGRATION_STATUS"}],
            "status": integration_status(),
            "health": "OK",
            "commands_enabled": False,
        }
