"""Register trusted built-in broker adapters (no network, no trading)."""
from __future__ import annotations

import logging

from .adapters.simulated import SimulatedBroker
from .adapters.zerodha import ZerodhaBroker
from .registry import BrokerRegistry, get_broker_registry

logger = logging.getLogger("apps.brokers.bootstrap")


def register_builtin_brokers(registry: BrokerRegistry | None = None) -> None:
    registry = registry or get_broker_registry()
    for adapter in (SimulatedBroker(), ZerodhaBroker()):
        try:
            registry.register(adapter)
        except Exception:  # never crash startup
            logger.exception("Failed to register broker adapter %s", adapter.metadata.broker_id)
