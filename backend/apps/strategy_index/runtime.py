"""Index-avg plugin-owned runtime adapter (delegates to the replay engine)."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Mapping

from apps.plugins.runtime import StrategyRuntimeError

from .engine import StrategyError, run_batch


class IndexAvgRuntime:
    def run(self, instance, command: Mapping[str, Any]) -> Mapping[str, Any]:
        if command.get("action") != "replay":
            raise StrategyRuntimeError("Index runtime only supports action='replay'.")
        events = command.get("events") or []
        if not isinstance(events, list):
            raise StrategyRuntimeError("Index replay requires an events list.")
        clock = command.get("clock")
        if clock is not None and not isinstance(clock, datetime):
            raise StrategyRuntimeError("Index replay clock must be a datetime.")
        try:
            return run_batch(
                instance,
                events,
                clock=clock,
                flush=bool(command.get("flush", True)),
            )
        except StrategyError as exc:
            raise StrategyRuntimeError(str(exc)) from exc
