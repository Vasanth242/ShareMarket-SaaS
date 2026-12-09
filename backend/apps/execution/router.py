"""Execution-mode routing seam.

PAPER is operational and delegates to the existing paper pipeline. LIVE is an
unavailable adapter: it never contacts a broker, SDK, network or real account.
"""
from __future__ import annotations

from typing import Any, Callable


class ExecutionModeRouter:
    def select(self, mode: Any, *, paper_executor: Callable) -> "ExecutionAdapter":
        normalized = str(mode).upper()
        if normalized == "PAPER":
            return PaperExecutionAdapter(paper_executor)
        if normalized == "LIVE":
            return UnavailableLiveAdapter()
        raise ValueError(f"Unknown execution mode: {mode!r}")


class ExecutionAdapter:
    adapter_id = "base"

    def execute(self, intent, **kwargs):
        raise NotImplementedError


class PaperExecutionAdapter(ExecutionAdapter):
    adapter_id = "paper"

    def __init__(self, executor: Callable):
        self._executor = executor

    def execute(self, intent, **kwargs):
        return self._executor(intent, **kwargs)


class UnavailableLiveAdapter(ExecutionAdapter):
    adapter_id = "live_unavailable"

    def execute(self, intent, **kwargs):
        from .services import LIVE_DISABLED, ExecutionError

        raise ExecutionError("Live execution is disabled.", code=LIVE_DISABLED)
