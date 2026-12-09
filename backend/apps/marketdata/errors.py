"""Market-data errors (safe messages, no secrets)."""
from __future__ import annotations


class MarketDataError(Exception):
    code = "MARKET_DATA_ERROR"
    default_message = "A market-data error occurred."

    def __init__(self, message: str | None = None):
        self.safe_message = (message or self.default_message).strip()
        super().__init__(self.safe_message)


class InstrumentNotFoundError(MarketDataError):
    code = "INSTRUMENT_NOT_FOUND"
    default_message = "Instrument not found."


class InvalidInstrumentError(MarketDataError):
    code = "INVALID_INSTRUMENT"
    default_message = "Instrument is invalid."


class InvalidCandleError(MarketDataError):
    code = "INVALID_CANDLE"
    default_message = "Candle data is invalid."


class InvalidTickError(MarketDataError):
    code = "INVALID_TICK"
    default_message = "Tick data is invalid."


class DataUnavailableError(MarketDataError):
    code = "DATA_UNAVAILABLE"
    default_message = "Market data is unavailable."


class StreamingNotSupportedError(MarketDataError):
    code = "STREAMING_NOT_SUPPORTED"
    default_message = "Streaming is not supported by this provider."


class MarketDataProviderNotFoundError(MarketDataError):
    code = "PROVIDER_NOT_FOUND"
    default_message = "Market-data provider not found."
