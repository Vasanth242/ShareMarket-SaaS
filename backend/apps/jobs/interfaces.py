"""Background-processing interface.

Phase 2 establishes the seam only. Redis/Celery are intentionally deferred (ADR-0014).
The platform must not be coupled to any particular backend: callers use
``get_task_queue()`` and the ``TaskQueue`` interface.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class JobResult:
    accepted: bool
    task: str
    detail: str = ""


class TaskQueue(ABC):
    """Minimal queue contract implemented by any backend (inline, null, celery, ...)."""

    @property
    @abstractmethod
    def name(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def enqueue(self, task: str, *args, **kwargs) -> JobResult:
        raise NotImplementedError

    @abstractmethod
    def healthy(self) -> bool:
        raise NotImplementedError
