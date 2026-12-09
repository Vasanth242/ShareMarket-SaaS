"""Simulated broker adapter: harmless connection-state simulation only.

No orders, positions, P&L, market data or trading simulation.
"""
from __future__ import annotations

from ..capabilities import BrokerCapability
from ..contracts import AdapterMetadata, BrokerClient
from ..responses import BrokerHealth, ConnectionTestResult

_SCHEMA = {
    "type": "object",
    "properties": {
        "username": {
            "type": "string",
            "minLength": 1,
            "maxLength": 64,
            "description": "Demo username (non-secret hint).",
            "x-hint": True,
        },
        "api_key": {
            "type": "string",
            "minLength": 4,
            "maxLength": 128,
            "description": "Simulated API key.",
            "x-secret": True,
        },
        "api_secret": {
            "type": "string",
            "minLength": 8,
            "maxLength": 256,
            "description": "Simulated API secret.",
            "x-secret": True,
        },
    },
    "required": ["username", "api_key", "api_secret"],
    "additionalProperties": False,
}

_METADATA = AdapterMetadata(
    broker_id="simulated",
    name="Simulated Broker",
    description=(
        "Harmless simulated adapter for validating connection workflows. "
        "No trading, orders, positions or market data."
    ),
    adapter_version="1.0.0",
    broker_version="0.0.0-sim",
    is_simulated=True,
    is_operational=False,
    credential_schema=_SCHEMA,
    declared_capabilities=(
        BrokerCapability.CONNECT,
        BrokerCapability.VALIDATE_CREDENTIALS,
        BrokerCapability.ACCOUNT_INFO,
        BrokerCapability.MARKET_DATA,
        BrokerCapability.ORDER_PLACE,
        BrokerCapability.POSITION,
        BrokerCapability.HOLDINGS,
    ),
    implemented_capabilities=(
        BrokerCapability.CONNECT,
        BrokerCapability.VALIDATE_CREDENTIALS,
    ),
    enabled_capabilities=(
        BrokerCapability.CONNECT,
        BrokerCapability.VALIDATE_CREDENTIALS,
    ),
)


class SimulatedBroker(BrokerClient):
    @property
    def metadata(self) -> AdapterMetadata:
        return _METADATA

    def test_connection(self, credentials) -> ConnectionTestResult:
        return ConnectionTestResult(
            ok=True,
            simulated=True,
            real=False,
            status="SIMULATED_VALIDATED",
            message="Simulated connection validated. No real broker was contacted.",
        )

    def health(self) -> BrokerHealth:
        return BrokerHealth(status="OK", message="Simulated adapter healthy (no real connection).")
