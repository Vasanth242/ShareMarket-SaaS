"""Broker capability model."""
from __future__ import annotations

from enum import Enum


class BrokerCapability(str, Enum):
    CONNECT = "connect"
    VALIDATE_CREDENTIALS = "validate_credentials"
    ACCOUNT_INFO = "account_info"
    INSTRUMENTS = "instruments"
    HISTORICAL_DATA = "historical_data"
    QUOTE = "quote"
    MARKET_DATA = "market_data"
    MARKET_DATA_STREAM = "market_data_stream"
    ORDER_MARGINS = "order_margins"
    ORDER_PLACE = "order_place"
    ORDER_MODIFY = "order_modify"
    ORDER_CANCEL = "order_cancel"
    ORDER_HISTORY = "order_history"
    TRADE_HISTORY = "trade_history"
    POSITION = "position"
    HOLDINGS = "holdings"
    FUNDS = "funds"


# Capabilities that may be ENABLED (operational) in Phase 6. Trading/market-data
# capabilities must remain disabled until a later phase explicitly enables them.
PHASE6_ENABLED_CAPABILITIES = {
    BrokerCapability.CONNECT,
    BrokerCapability.VALIDATE_CREDENTIALS,
}


def as_capability(value) -> BrokerCapability:
    if isinstance(value, BrokerCapability):
        return value
    return BrokerCapability(str(value))
