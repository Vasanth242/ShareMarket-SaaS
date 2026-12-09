"""Strategy runtime contracts.

Phase 2 defines the seam for future strategy worker supervision only. No strategy
execution, broker connectivity or order placement is implemented.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum


class WorkerStatus(str, Enum):
    DISABLED = "DISABLED"
    STARTING = "STARTING"
    RUNNING = "RUNNING"
    STOPPING = "STOPPING"
    STOPPED = "STOPPED"
    FAILED = "FAILED"


@dataclass(frozen=True)
class WorkerInfo:
    instance_id: str
    status: WorkerStatus
    pid: int | None = None
    heartbeat_at: str | None = None


class WorkerSupervisor(ABC):
    """Cross-platform worker lifecycle contract (implementation deferred)."""

    @abstractmethod
    def start(self, instance_id: str) -> WorkerInfo:
        raise NotImplementedError

    @abstractmethod
    def stop(self, instance_id: str) -> WorkerInfo:
        raise NotImplementedError

    @abstractmethod
    def status(self, instance_id: str) -> WorkerInfo:
        raise NotImplementedError

    @abstractmethod
    def list_workers(self) -> list[WorkerInfo]:
        raise NotImplementedError
