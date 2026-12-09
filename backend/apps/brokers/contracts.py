"""BrokerClient contract + adapter metadata.

Adapters are trusted code. Future operations are interface stubs that raise
``BrokerUnsupportedOperationError`` and never make network calls.
"""
from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Mapping

from .capabilities import (
    PHASE6_ENABLED_CAPABILITIES,
    BrokerCapability,
    as_capability,
)
from .credential_schema import (
    credential_fields as _credential_fields,
    validate_credential_schema,
)
from .errors import BrokerInvalidRequestError, BrokerUnsupportedOperationError
from .responses import (
    BrokerHealth,
    ConnectionTestResult,
    CredentialStructureResult,
    OperationResult,
)

_BROKER_ID_RE = re.compile(r"^[a-z][a-z0-9_-]{2,63}$")


@dataclass(frozen=True)
class AdapterMetadata:
    broker_id: str
    name: str
    description: str
    adapter_version: str
    broker_version: str
    is_simulated: bool
    is_operational: bool
    credential_schema: Mapping[str, Any]
    declared_capabilities: tuple[BrokerCapability, ...] = ()
    implemented_capabilities: tuple[BrokerCapability, ...] = ()
    enabled_capabilities: tuple[BrokerCapability, ...] = ()

    def validate(self) -> None:
        if not _BROKER_ID_RE.match(self.broker_id):
            raise BrokerInvalidRequestError("broker_id is not a valid identifier.")
        if not self.name.strip():
            raise BrokerInvalidRequestError("Broker name is required.")
        if not self.adapter_version.strip() or not self.broker_version.strip():
            raise BrokerInvalidRequestError("Adapter and broker versions are required.")
        if not isinstance(self.credential_schema, Mapping):
            raise BrokerInvalidRequestError("credential_schema must be an object.")
        if self.credential_schema.get("type") not in (None, "object"):
            raise BrokerInvalidRequestError("credential_schema must describe an object.")

        declared = {as_capability(c) for c in self.declared_capabilities}
        implemented = {as_capability(c) for c in self.implemented_capabilities}
        enabled = {as_capability(c) for c in self.enabled_capabilities}

        if not implemented <= declared:
            raise BrokerInvalidRequestError(
                "Implemented capabilities must be declared."
            )
        if not enabled <= implemented:
            raise BrokerInvalidRequestError(
                "Enabled capabilities must be implemented."
            )
        if not enabled <= PHASE6_ENABLED_CAPABILITIES:
            raise BrokerInvalidRequestError(
                "Only connection/credential capabilities may be enabled in this phase."
            )

    @property
    def credential_fields(self) -> list[dict]:
        return _credential_fields(self.credential_schema)

    def capability_summary(self) -> dict:
        return {
            "declared": [c.value for c in self.declared_capabilities],
            "implemented": [c.value for c in self.implemented_capabilities],
            "enabled": [c.value for c in self.enabled_capabilities],
            "market_data_enabled": BrokerCapability.MARKET_DATA
            in set(self.enabled_capabilities),
            "orders_enabled": BrokerCapability.ORDER_PLACE
            in set(self.enabled_capabilities),
        }


class BrokerClient(ABC):
    @property
    @abstractmethod
    def metadata(self) -> AdapterMetadata:
        raise NotImplementedError

    # --- credential structure (no network) ------------------------------
    def validate_credentials_structure(self, credentials: Any) -> CredentialStructureResult:
        data = dict(credentials or {}) if isinstance(credentials, Mapping) else {}
        errors = validate_credential_schema(self.metadata.credential_schema, data)
        hint = self._masked_hint(data) if not errors else ""
        return CredentialStructureResult(valid=not errors, errors=tuple(errors), masked_hint=hint)

    def _masked_hint(self, credentials: Mapping[str, Any]) -> str:
        for field in self.metadata.credential_fields:
            if field["hint"]:
                value = credentials.get(field["name"])
                if isinstance(value, str) and value:
                    suffix = value[-4:] if len(value) >= 4 else ""
                    return f"••••{suffix}"
        return "••••"

    # --- connection lifecycle ------------------------------------------
    def test_connection(self, credentials: Mapping[str, Any]) -> ConnectionTestResult:
        raise BrokerUnsupportedOperationError(
            "Connection testing is not implemented for this broker adapter."
        )

    def health(self) -> BrokerHealth:
        return BrokerHealth(status="UNKNOWN", message="Not connected.")

    def disconnect(self) -> OperationResult:
        return OperationResult(ok=True, message="Disconnected.")

    def cleanup(self) -> None:
        return None

    # --- capability-guarded future operations (never make network calls) --
    def _require(self, capability: BrokerCapability) -> None:
        if capability not in set(self.metadata.enabled_capabilities):
            raise BrokerUnsupportedOperationError(
                f"Broker capability '{capability.value}' is not enabled."
            )

    def get_account_info(self):
        self._require(BrokerCapability.ACCOUNT_INFO)
        raise BrokerUnsupportedOperationError("Account information is not available in this phase.")

    def get_quote(self, symbol: str):
        self._require(BrokerCapability.MARKET_DATA)
        raise BrokerUnsupportedOperationError("Market data is not available in this phase.")

    def place_order(self, order):
        self._require(BrokerCapability.ORDER_PLACE)
        raise BrokerUnsupportedOperationError("Order placement is disabled in this phase.")

    def modify_order(self, order_id, changes):
        self._require(BrokerCapability.ORDER_MODIFY)
        raise BrokerUnsupportedOperationError("Order modification is disabled in this phase.")

    def cancel_order(self, order_id):
        self._require(BrokerCapability.ORDER_CANCEL)
        raise BrokerUnsupportedOperationError("Order cancellation is disabled in this phase.")

    def get_positions(self):
        self._require(BrokerCapability.POSITION)
        raise BrokerUnsupportedOperationError("Positions are not available in this phase.")

    def get_holdings(self):
        self._require(BrokerCapability.HOLDINGS)
        raise BrokerUnsupportedOperationError("Holdings are not available in this phase.")

    # --- Phase 8 declared interfaces (never make network calls) -----------
    def get_instruments(self, exchange: str):
        self._require(BrokerCapability.INSTRUMENTS)
        raise BrokerUnsupportedOperationError("Instrument master is not available in this phase.")

    def get_historical_candles(self, instrument_id, timeframe, start, end):
        self._require(BrokerCapability.HISTORICAL_DATA)
        raise BrokerUnsupportedOperationError("Historical data is not available in this phase.")

    def get_quote(self, symbols):
        self._require(BrokerCapability.QUOTE)
        raise BrokerUnsupportedOperationError("Quotes are not available in this phase.")

    def get_ltp(self, symbols):
        self._require(BrokerCapability.MARKET_DATA)
        raise BrokerUnsupportedOperationError("LTP is not available in this phase.")

    def get_order_margins(self, orders):
        self._require(BrokerCapability.ORDER_MARGINS)
        raise BrokerUnsupportedOperationError("Order margins are not available in this phase.")

    def get_order_history(self, order_id):
        self._require(BrokerCapability.ORDER_HISTORY)
        raise BrokerUnsupportedOperationError("Order history is not available in this phase.")

    def get_trade_history(self, order_id=None):
        self._require(BrokerCapability.TRADE_HISTORY)
        raise BrokerUnsupportedOperationError("Trade history is not available in this phase.")

    def get_funds(self):
        self._require(BrokerCapability.FUNDS)
        raise BrokerUnsupportedOperationError("Funds are not available in this phase.")
