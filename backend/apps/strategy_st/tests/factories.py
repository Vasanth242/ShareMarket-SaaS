"""Test helpers for the ST strategy (scenario provider + fixtures)."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from apps.marketdata.contracts import Candle, MarketDataProvider, Timeframe
from apps.marketdata.providers.fixture import FixtureMarketDataProvider

IST = ZoneInfo("Asia/Kolkata")


def make_candle(
    timestamp: datetime,
    *,
    open_: str,
    high: str,
    low: str,
    close: str,
    volume: str = "1000",
    timeframe: Timeframe = Timeframe.MINUTE_5,
    instrument_id: str = "NSE:DEMO-EQ",
) -> Candle:
    return Candle(
        instrument_id=instrument_id,
        timeframe=timeframe,
        timestamp=timestamp,
        open=Decimal(open_),
        high=Decimal(high),
        low=Decimal(low),
        close=Decimal(close),
        volume=Decimal(volume),
    )


class ScenarioMarketDataProvider(MarketDataProvider):
    """Returns scripted candles per (instrument_id, timeframe)."""

    def __init__(self, candles=None, provider_id: str = "scenario"):
        self._candles = candles or []
        self._provider_id = provider_id
        self._fixture = FixtureMarketDataProvider()

    @property
    def provider_id(self) -> str:
        return self._provider_id

    @property
    def is_synthetic(self) -> bool:
        return True

    def set_candles(self, candles) -> None:
        self._candles = candles

    def list_instruments(self, exchange=None):
        return self._fixture.list_instruments(exchange=exchange)

    def get_instrument(self, instrument_id):
        return self._fixture.get_instrument(instrument_id)

    def get_candles(self, instrument_id, timeframe, start, end):
        return [
            c
            for c in self._candles
            if c.instrument_id == instrument_id
            and c.timeframe == timeframe
            and start <= c.timestamp <= end
        ]

    def get_quote(self, instrument_id):
        return self._fixture.get_quote(instrument_id)

    def health(self):
        return {"provider_id": self.provider_id, "is_synthetic": True, "status": "OK"}
