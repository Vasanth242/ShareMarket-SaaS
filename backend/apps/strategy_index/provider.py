"""Deterministic synthetic NIFTY index/option market data for Index-avg paper tests.

All values are synthetic fixtures, not real market data. No broker or network access.
"""
from __future__ import annotations

from datetime import date, datetime, time as dtime
from decimal import Decimal
from zoneinfo import ZoneInfo

from apps.marketdata.contracts import (
    IST_TZ,
    Candle,
    Instrument,
    InstrumentType,
    MarketDataProvider,
    Quote,
    Timeframe,
)
from apps.marketdata.errors import MarketDataProviderNotFoundError
from apps.marketdata.providers.fixture import FixtureMarketDataProvider
from apps.marketdata.registry import get_marketdata_registry

_IST = ZoneInfo(IST_TZ)
PREVIOUS_SESSION = date(2026, 11, 27)
BATCH_DAY = date(2026, 11, 30)
FIXED_QUOTE_TS = datetime.combine(BATCH_DAY, dtime(9, 15), tzinfo=_IST)

SPOT_ID = "NSE:NIFTY 50"
STRIKE = 24050
CE_ID = "NFO:NIFTY24DEC24050CE"
PE_ID = "NFO:NIFTY24DEC24050PE"


def _candle(instrument_id: str, day: date, *, high: Decimal, low: Decimal) -> Candle:
    mid = (high + low) / Decimal("2")
    return Candle(
        instrument_id=instrument_id,
        timeframe=Timeframe.DAY,
        timestamp=datetime.combine(day, dtime(0, 0), tzinfo=_IST),
        open=mid,
        high=high,
        low=low,
        close=mid,
        volume=Decimal("100000"),
    )


class IndexFixtureMarketDataProvider(MarketDataProvider):
    def __init__(
        self,
        *,
        provider_id: str = "index_fixture",
        daily_candles: list[Candle] | None = None,
        quotes: dict[str, Quote] | None = None,
    ) -> None:
        self._provider_id = provider_id
        self._fixture = FixtureMarketDataProvider()
        self._daily = list(daily_candles) if daily_candles is not None else self._default_daily()
        self._quotes = dict(quotes) if quotes is not None else {}

    @property
    def provider_id(self) -> str:
        return self._provider_id

    @property
    def is_synthetic(self) -> bool:
        return True

    def set_daily_candles(self, candles: list[Candle]) -> None:
        self._daily = list(candles)

    def set_quotes(self, quotes: dict[str, Quote]) -> None:
        self._quotes = dict(quotes)

    def _default_daily(self) -> list[Candle]:
        candles = [
            _candle(SPOT_ID, date(2026, 11, 26), high=Decimal("24020"), low=Decimal("23950")),
            _candle(SPOT_ID, PREVIOUS_SESSION, high=Decimal("24050"), low=Decimal("23980")),
        ]
        for instrument in self._fixture.list_instruments():
            if instrument.name != "NIFTY" or instrument.instrument_type != InstrumentType.OPTION:
                continue
            if instrument.option_type is None:
                continue
            high = Decimal("210") if instrument.option_type.value == "CE" else Decimal("190")
            low = Decimal("150") if instrument.option_type.value == "CE" else Decimal("130")
            candles.append(_candle(instrument.instrument_id, PREVIOUS_SESSION, high=high, low=low))
        return candles

    def list_instruments(self, exchange: str | None = None) -> list[Instrument]:
        return self._fixture.list_instruments(exchange=exchange)

    def get_instrument(self, instrument_id: str) -> Instrument:
        return self._fixture.get_instrument(instrument_id)

    def get_candles(
        self,
        instrument_id: str,
        timeframe: Timeframe,
        start: datetime,
        end: datetime,
    ) -> list[Candle]:
        if timeframe is not Timeframe.DAY:
            return [
                c
                for c in self._fixture.get_candles(instrument_id, timeframe, start, end)
            ]
        return [
            c
            for c in self._daily
            if c.instrument_id == instrument_id and start <= c.timestamp <= end
        ]

    def get_quote(self, instrument_id: str) -> Quote:
        if instrument_id in self._quotes:
            return self._quotes[instrument_id]
        instrument = self.get_instrument(instrument_id)
        if instrument_id == SPOT_ID:
            last = Decimal("24012")
        elif instrument.option_type is not None:
            last = Decimal("175") if instrument.option_type.value == "CE" else Decimal("165")
        else:
            last = Decimal("100")
        tick = instrument.tick_size
        return Quote(
            instrument_id=instrument_id,
            timestamp=FIXED_QUOTE_TS,
            last_price=last,
            best_bid=last - tick,
            best_ask=last + tick,
            source="index_fixture",
            is_synthetic=True,
        )

    def health(self) -> dict:
        return {
            "provider_id": self.provider_id,
            "is_synthetic": True,
            "status": "OK",
            "message": "Synthetic NIFTY index/option fixture; no real market data.",
        }


def ensure_index_provider() -> None:
    registry = get_marketdata_registry()
    try:
        registry.get("index_fixture")
    except MarketDataProviderNotFoundError:
        registry.register(IndexFixtureMarketDataProvider())
