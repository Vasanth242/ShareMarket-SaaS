"""Zerodha adapter skeleton.

Architecture only. It does NOT import kiteconnect, authenticate, contact Zerodha,
retrieve market data, or place/modify/cancel orders. Real connectivity is
explicitly not implemented and must never be reported as successful here.
"""
from __future__ import annotations

from ..capabilities import BrokerCapability
from ..contracts import AdapterMetadata, BrokerClient
from ..errors import BrokerUnsupportedOperationError
from ..responses import BrokerHealth

_SCHEMA = {
    "type": "object",
    "properties": {
        "api_key": {
            "type": "string",
            "minLength": 4,
            "maxLength": 128,
            "description": "Zerodha API key (semi-sensitive hint).",
            "x-hint": True,
        },
        "api_secret": {
            "type": "string",
            "minLength": 8,
            "maxLength": 256,
            "description": "Zerodha API secret.",
            "x-secret": True,
        },
        "access_token": {
            "type": "string",
            "minLength": 8,
            "maxLength": 2048,
            "description": "Optional pre-issued access token.",
            "x-secret": True,
        },
    },
    "required": ["api_key", "api_secret"],
    "additionalProperties": False,
}

_METADATA = AdapterMetadata(
    broker_id="zerodha",
    name="Zerodha (Kite)",
    description=(
        "Zerodha adapter skeleton. Real connectivity is not implemented; only local "
        "credential-structure validation is available. No network calls are made."
    ),
    adapter_version="0.1.0",
    broker_version="kiteconnect (not integrated)",
    is_simulated=False,
    is_operational=False,
    credential_schema=_SCHEMA,
    declared_capabilities=(
        BrokerCapability.CONNECT,
        BrokerCapability.VALIDATE_CREDENTIALS,
        BrokerCapability.ACCOUNT_INFO,
        BrokerCapability.MARKET_DATA,
        BrokerCapability.MARKET_DATA_STREAM,
        BrokerCapability.ORDER_PLACE,
        BrokerCapability.ORDER_MODIFY,
        BrokerCapability.ORDER_CANCEL,
        BrokerCapability.POSITION,
        BrokerCapability.HOLDINGS,
    ),
    # Only local credential-format validation is implemented.
    implemented_capabilities=(BrokerCapability.VALIDATE_CREDENTIALS,),
    enabled_capabilities=(BrokerCapability.VALIDATE_CREDENTIALS,),
)


class ZerodhaBroker(BrokerClient):
    @property
    def metadata(self) -> AdapterMetadata:
        return _METADATA

    def test_connection(self, credentials):
        raise BrokerUnsupportedOperationError(
            "Live Zerodha connection testing is not implemented in this phase."
        )

    def health(self) -> BrokerHealth:
        return BrokerHealth(
            status="UNKNOWN",
            message="Zerodha adapter skeleton; real connection not implemented.",
        )
