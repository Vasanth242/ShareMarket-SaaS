"""ST plugin-owned runtime adapter (delegates to the ST decision engine)."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Mapping

from apps.plugins.runtime import StrategyRuntimeError

from .engine import StrategyError, run_step


class StDailyTouchRuntime:
    def run(self, instance, command: Mapping[str, Any]) -> Mapping[str, Any]:
        if command.get("action") != "step":
            raise StrategyRuntimeError("ST runtime only supports action='step'.")
        at = command.get("at")
        if not isinstance(at, datetime):
            raise StrategyRuntimeError("ST step requires a datetime 'at'.")
        try:
            return run_step(instance, at)
        except StrategyError as exc:
            raise StrategyRuntimeError(str(exc)) from exc
