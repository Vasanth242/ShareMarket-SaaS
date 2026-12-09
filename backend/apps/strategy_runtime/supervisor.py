"""Supervisor selection. Phase 2 provides only a disabled implementation."""
from __future__ import annotations

import logging

from .contracts import WorkerInfo, WorkerStatus, WorkerSupervisor

logger = logging.getLogger("apps.strategy_runtime")


class DisabledSupervisor(WorkerSupervisor):
    """A no-op supervisor: records intent, never spawns processes."""

    def start(self, instance_id: str) -> WorkerInfo:
        logger.info("Strategy execution disabled in this phase; start ignored: %s", instance_id)
        return WorkerInfo(instance_id=instance_id, status=WorkerStatus.DISABLED)

    def stop(self, instance_id: str) -> WorkerInfo:
        return WorkerInfo(instance_id=instance_id, status=WorkerStatus.DISABLED)

    def status(self, instance_id: str) -> WorkerInfo:
        return WorkerInfo(instance_id=instance_id, status=WorkerStatus.DISABLED)

    def list_workers(self) -> list[WorkerInfo]:
        return []


def get_supervisor() -> WorkerSupervisor:
    return DisabledSupervisor()
