"""Trusted broker adapter registry (explicit registration only)."""
from __future__ import annotations

import logging
from threading import RLock

from .contracts import BrokerClient
from .errors import BrokerAdapterNotFoundError, BrokerInvalidRequestError

logger = logging.getLogger("apps.brokers.registry")


class BrokerRegistry:
    def __init__(self) -> None:
        self._adapters: dict[str, BrokerClient] = {}
        self._lock = RLock()

    def register(self, adapter: BrokerClient) -> BrokerClient:
        metadata = adapter.metadata
        metadata.validate()
        with self._lock:
            if metadata.broker_id in self._adapters:
                raise BrokerInvalidRequestError(
                    f"Broker adapter '{metadata.broker_id}' is already registered."
                )
            self._adapters[metadata.broker_id] = adapter
            logger.info("Registered broker adapter %s", metadata.broker_id)
            return adapter

    def get(self, broker_id: str) -> BrokerClient:
        adapter = self._adapters.get(broker_id)
        if adapter is None:
            raise BrokerAdapterNotFoundError(
                f"No broker adapter registered for '{broker_id}'."
            )
        return adapter

    def has(self, broker_id: str) -> bool:
        return broker_id in self._adapters

    def all(self) -> list[BrokerClient]:
        return sorted(
            self._adapters.values(), key=lambda a: a.metadata.broker_id
        )

    def ids(self) -> list[str]:
        return sorted(self._adapters)


_default_registry = BrokerRegistry()


def get_broker_registry() -> BrokerRegistry:
    return _default_registry


def reset_broker_registry() -> BrokerRegistry:
    global _default_registry
    _default_registry = BrokerRegistry()
    return _default_registry
