"""Typed market-data contracts and models."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Any, Callable, Mapping, Sequence

from .errors import (
    DataUnavailableError,
    InvalidCandleError,
    InvalidInstrumentError,
    MarketDataError,
)

IST_TZ = "Asia/Kolkata"


class InstrumentType(str, Enum):
    EQUITY = "EQUITY"
    INDEX = "INDEX"
    FUTURE = "FUTURE"
    OPTION = "OPTION"


class OptionType(str, Enum):
    CE = "CE"
    PE = "PE"


class Timeframe(str, Enum):
    MINUTE_1 = "1minute"
    MINUTE_5 = "5minute"
    MINUTE_15 = "15minute"
    HOUR_1 = "60minute"
    DAY = "day"

    @classmethod
    def parse(cls, value: str) -> "Timeframe":
        normalized = str(value).strip().lower()
        aliases = {
            "1m": cls.MINUTE_1,
            "1minute": cls.MINUTE_1,
            "minute": cls.MINUTE_1,
            "5m": cls.MINUTE_5,
            "5minute": cls.MINUTE_5,
            "15m": cls.MINUTE_15,
            "15minute": cls.MINUTE_15,
            "1h": cls.HOUR_1,
            "60minute": cls.HOUR_1,
            "day": cls.DAY,
            "1d": cls.DAY,
            "daily": cls.DAY,
        }
        if normalized not in aliases:
            raise MarketDataError(f"Unsupported timeframe: {value!r}")
        return aliases[normalized]


def to_decimal(value: Any, *, field_name: str) -> Decimal:
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise MarketDataError(f"Invalid decimal for {field_name}: {value!r}") from exc
    if not dec.is_finite():
        raise MarketDataError(f"Invalid decimal for {field_name}: {value!r}")
    return dec


@dataclass(frozen=True)
class Instrument:
    instrument_id: str
    exchange: str
    trading_symbol: str
    name: str
    instrument_type: InstrumentType
    tick_size: Decimal
    lot_size: int | None = None
    expiry: date | None = None
    strike: Decimal | None = None
    option_type: OptionType | None = None
    isin: str | None = None
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def validate(self) -> None:
        if not self.instrument_id or not self.exchange or not self.trading_symbol:
            raise InvalidInstrumentError("instrument_id, exchange and trading_symbol are required.")
        if self.tick_size <= 0:
            raise InvalidInstrumentError("tick_size must be positive.")
        if self.lot_size is not None and self.lot_size <= 0:
            raise InvalidInstrumentError("lot_size must be positive when set.")
        if self.instrument_type == InstrumentType.OPTION:
            if self.expiry is None or self.strike is None or self.option_type is None:
                raise InvalidInstrumentError(
                    "Options require expiry, strike and option_type."
                )
        if self.instrument_type in (InstrumentType.EQUITY, InstrumentType.INDEX):
            if self.strike is not None or self.option_type is not None:
                raise InvalidInstrumentError(
                    "Equity/index instruments must not define strike/option_type."
                )

    @property
    def is_derivative(self) -> bool:
        return self.instrument_type in (InstrumentType.FUTURE, InstrumentType.OPTION)


@dataclass(frozen=True)
class Candle:
    instrument_id: str
    timeframe: Timeframe
    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        if self.timestamp.tzinfo is None:
            raise InvalidCandleError("Candle timestamp must be timezone-aware.")
        prices = (self.open, self.high, self.low, self.close)
        if any(p <= 0 for p in prices):
            raise InvalidCandleError("Candle prices must be positive.")
        if self.high < max(self.open, self.close, self.low):
            raise InvalidCandleError("Candle high is inconsistent.")
        if self.low > min(self.open, self.close, self.high):
            raise InvalidCandleError("Candle low is inconsistent.")
        if self.volume < 0:
            raise InvalidCandleError("Candle volume must be non-negative.")


@dataclass(frozen=True)
class Quote:
    instrument_id: str
    timestamp: datetime
    last_price: Decimal
    open: Decimal | None = None
    high: Decimal | None = None
    low: Decimal | None = None
    close: Decimal | None = None
    volume: Decimal | None = None
    best_bid: Decimal | None = None
    best_ask: Decimal | None = None
    source: str = "fixture"
    is_synthetic: bool = True


@dataclass(frozen=True)
class StreamEvent:
    instrument_id: str
    timestamp: datetime
    last_price: Decimal
    volume: Decimal | None = None
    is_synthetic: bool = True
    best_bid: Decimal | None = None
    best_ask: Decimal | None = None
    sequence: int | None = None
    source: str = "fixture"


class MarketDataProvider(ABC):
    @property
    @abstractmethod
    def provider_id(self) -> str:
        raise NotImplementedError

    @property
    @abstractmethod
    def is_synthetic(self) -> bool:
        raise NotImplementedError

    @abstractmethod
    def list_instruments(self, exchange: str | None = None) -> list[Instrument]:
        raise NotImplementedError

    @abstractmethod
    def get_instrument(self, instrument_id: str) -> Instrument:
        raise NotImplementedError

    @abstractmethod
    def get_candles(
        self,
        instrument_id: str,
        timeframe: Timeframe,
        start: datetime,
        end: datetime,
    ) -> list[Candle]:
        raise NotImplementedError

    @abstractmethod
    def get_quote(self, instrument_id: str) -> Quote:
        raise NotImplementedError

    def health(self) -> dict:
        return {"provider_id": self.provider_id, "is_synthetic": self.is_synthetic, "status": "OK"}

    def open_stream(self) -> "MarketDataStream":
        raise DataUnavailableError("This provider does not support streaming.")


class MarketDataStream(ABC):
    @abstractmethod
    def subscribe(self, instrument_ids: Sequence[str]) -> None:
        raise NotImplementedError

    @abstractmethod
    def unsubscribe(self, instrument_ids: Sequence[str]) -> None:
        raise NotImplementedError

    @abstractmethod
    def start(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def stop(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def subscriptions(self) -> list[str]:
        raise NotImplementedError

    @abstractmethod
    def health(self) -> dict:
        raise NotImplementedError

    def on_event(self, callback: Callable[[StreamEvent], None]) -> None:
        """Register a listener; providers may implement."""
        raise DataUnavailableError("Event listeners are not supported by this stream.")
