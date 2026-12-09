"""Task queue backends.

Selection is via the ``BACKGROUND_TASK_BACKEND`` setting:
  - "null"   (default) accept and drop — background processing deferred
  - "inline" execute synchronously in-process (handy for tests/dev)

A future ``CeleryTaskQueue`` can be added without changing callers.
"""
from __future__ import annotations

import logging

from django.conf import settings

from .interfaces import JobResult, TaskQueue
from .registry import get_task

logger = logging.getLogger("apps.jobs")


class NullTaskQueue(TaskQueue):
    @property
    def name(self) -> str:
        return "null"

    def enqueue(self, task: str, *args, **kwargs) -> JobResult:
        logger.info("Task dropped (no background backend configured): %s", task)
        return JobResult(accepted=True, task=task, detail="dropped (no backend)")

    def healthy(self) -> bool:
        return True


class InlineTaskQueue(TaskQueue):
    @property
    def name(self) -> str:
        return "inline"

    def enqueue(self, task: str, *args, **kwargs) -> JobResult:
        func = get_task(task)
        func(*args, **kwargs)
        return JobResult(accepted=True, task=task, detail="executed inline")

    def healthy(self) -> bool:
        return True


def get_task_queue() -> TaskQueue:
    backend = getattr(settings, "BACKGROUND_TASK_BACKEND", "null")
    if backend == "inline":
        return InlineTaskQueue()
    return NullTaskQueue()
