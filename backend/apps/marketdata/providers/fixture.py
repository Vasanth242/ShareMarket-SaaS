"""Deterministic synthetic market-data provider for tests and paper foundations.

All data is clearly synthetic. No external APIs, no broker, no network.
"""
from __future__ import annotations

import hashlib
import random
from datetime import date, datetime, time as dtime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from ..contracts import (
    IST_TZ,
    Candle,
    Instrument,
    InstrumentType,
    MarketDataProvider,
    MarketDataStream,
    OptionType,
    Quote,
    StreamEvent,
    Timeframe,
)
from ..errors import DataUnavailableError, InstrumentNotFoundError
from ..normalization import normalize_candles

_IST = ZoneInfo(IST_TZ)
MAX_CANDLES = 20_000

_FIXED_EXPIRY = date(2026, 12, 31)

_INSTRUMENTS = [
    Instrument(
        instrument_id="NSE:DEMO-EQ",
        exchange="NSE",
        trading_symbol="DEMO-EQ",
        name="Demo Equity (synthetic)",
        instrument_type=InstrumentType.EQUITY,
        tick_size=Decimal("0.05"),
        lot_size=1,
    ),
    Instrument(
        instrument_id="NSE:DEMO-INDEX",
        exchange="NSE",
        trading_symbol="DEMO-INDEX",
        name="Demo Index (synthetic)",
        instrument_type=InstrumentType.INDEX,
        tick_size=Decimal("0.05"),
    ),
    Instrument(
        instrument_id="NFO:DEMO-FUT",
        exchange="NFO",
        trading_symbol="DEMO-FUT",
        name="Demo Future (synthetic)",
        instrument_type=InstrumentType.FUTURE,
        tick_size=Decimal("0.05"),
        lot_size=50,
        expiry=_FIXED_EXPIRY,
    ),
    Instrument(
        instrument_id="NFO:DEMO-OPT-CE",
        exchange="NFO",
        trading_symbol="DEMO-OPT-CE",
        name="Demo Option CE (synthetic)",
        instrument_type=InstrumentType.OPTION,
        tick_size=Decimal("0.05"),
        lot_size=50,
        expiry=_FIXED_EXPIRY,
        strike=Decimal("1000"),
        option_type=OptionType.CE,
    ),
    Instrument(
        instrument_id="NFO:DEMO-OPT-PE",
        exchange="NFO",
        trading_symbol="DEMO-OPT-PE",
        name="Demo Option PE (synthetic)",
        instrument_type=InstrumentType.OPTION,
        tick_size=Decimal("0.05"),
        lot_size=50,
        expiry=_FIXED_EXPIRY,
        strike=Decimal("1000"),
        option_type=OptionType.PE,
    ),
]

_BASE_PRICE = {
    "NSE:DEMO-EQ": Decimal("1000"),
    "NSE:DEMO-INDEX": Decimal("24000"),
    "NFO:DEMO-FUT": Decimal("1010"),
    "NFO:DEMO-OPT-CE": Decimal("150"),
    "NFO:DEMO-OPT-PE": Decimal("120"),
}

# Synthetic NIFTY option chain. These identities exist only so the paper/execution
# layer can resolve option metadata; no real market data is implied.
_NIFTY_STRIKES = (23950, 24000, 24050, 24100, 24150)
_NIFTY_EXPIRIES = (date(2026, 12, 24), date(2026, 12, 31))
_NIFTY_SPOT = Instrument(
    instrument_id="NSE:NIFTY 50",
    exchange="NSE",
    trading_symbol="NIFTY 50",
    name="NIFTY 50 (synthetic)",
    instrument_type=InstrumentType.INDEX,
    tick_size=Decimal("0.05"),
)
_INSTRUMENTS.append(_NIFTY_SPOT)
_BASE_PRICE[_NIFTY_SPOT.instrument_id] = Decimal("24012")
for _expiry in _NIFTY_EXPIRIES:
    _code = _expiry.strftime("%d%b").upper()
    for _strike in _NIFTY_STRIKES:
        for _side in (OptionType.CE, OptionType.PE):
            _symbol = f"NIFTY{_code}{_strike}{_side.value}"
            _instrument = Instrument(
                instrument_id=f"NFO:{_symbol}",
                exchange="NFO",
                trading_symbol=_symbol,
                name="NIFTY",
                instrument_type=InstrumentType.OPTION,
                tick_size=Decimal("0.05"),
                lot_size=50,
                expiry=_expiry,
                strike=Decimal(_strike),
                option_type=_side,
            )
            _INSTRUMENTS.append(_instrument)
            _BASE_PRICE[_instrument.instrument_id] = (
                Decimal("175") if _side == OptionType.CE else Decimal("165")
            )

_STEP = {
    Timeframe.MINUTE_1: timedelta(minutes=1),
    Timeframe.MINUTE_5: timedelta(minutes=5),
    Timeframe.MINUTE_15: timedelta(minutes=15),
    Timeframe.HOUR_1: timedelta(hours=1),
}


def _rng(*parts) -> random.Random:
    seed = hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()
    return random.Random(int(seed[:16], 16))


def _quantize(value: Decimal, tick: Decimal) -> Decimal:
    return (value / tick).to_integral_value() * tick


class FixtureMarketDataProvider(MarketDataProvider):
    @property
    def provider_id(self) -> str:
        return "fixture"

    @property
    def is_synthetic(self) -> bool:
        return True

    def list_instruments(self, exchange: str | None = None) -> list[Instrument]:
        if exchange:
            return [i for i in _INSTRUMENTS if i.exchange == exchange]
        return list(_INSTRUMENTS)

    def get_instrument(self, instrument_id: str) -> Instrument:
        for instrument in _INSTRUMENTS:
            if instrument.instrument_id == instrument_id:
                return instrument
        raise InstrumentNotFoundError(f"Instrument not found: {instrument_id}")

    def _timestamps(self, timeframe: Timeframe, start: datetime, end: datetime):
        start = start.astimezone(_IST)
        end = end.astimezone(_IST)
        if timeframe is Timeframe.DAY:
            day = start.date()
            while day <= end.date():
                if day.weekday() < 5:
                    yield datetime.combine(day, dtime(0, 0), tzinfo=_IST)
                day += timedelta(days=1)
            return
        step = _STEP[timeframe]
        cursor = datetime.combine(start.date(), dtime(9, 15), tzinfo=_IST)
        if cursor < start:
            cursor = start
        session_end = dtime(15, 30)
        while cursor <= end:
            if cursor.weekday() < 5 and dtime(9, 15) <= cursor.time() <= session_end:
                yield cursor
            cursor += step

    def get_candles(
        self,
        instrument_id: str,
        timeframe: Timeframe,
        start: datetime,
        end: datetime,
    ) -> list[Candle]:
        instrument = self.get_instrument(instrument_id)
        timestamps = list(self._timestamps(timeframe, start, end))
        if len(timestamps) > MAX_CANDLES:
            raise DataUnavailableError("Requested candle range is too large.")
        base = _BASE_PRICE.get(instrument_id, Decimal("100"))
        tick = instrument.tick_size
        candles: list[Candle] = []
        for ts in timestamps:
            rng = _rng(instrument_id, timeframe.value, ts.isoformat())
            drift = Decimal(str(rng.uniform(-1.5, 1.5)))
            open_ = _quantize(base + drift, tick)
            close = _quantize(open_ + Decimal(str(rng.uniform(-2.0, 2.0))), tick)
            high = _quantize(max(open_, close) + Decimal(str(rng.uniform(0, 1.0))), tick)
            low = _quantize(min(open_, close) - Decimal(str(rng.uniform(0, 1.0))), tick)
            if low <= 0:
                low = tick
            volume = Decimal(rng.randint(1000, 100000))
            candles.append(
                Candle(
                    instrument_id=instrument_id,
                    timeframe=timeframe,
                    timestamp=ts,
                    open=open_,
                    high=high,
                    low=low,
                    close=close,
                    volume=volume,
                )
            )
        return normalize_candles(candles)

    def get_quote(self, instrument_id: str) -> Quote:
        instrument = self.get_instrument(instrument_id)
        now = datetime.now(tz=_IST)
        rng = _rng(instrument_id, "quote", now.strftime("%Y%m%d%H%M"))
        base = _BASE_PRICE.get(instrument_id, Decimal("100"))
        tick = instrument.tick_size
        last = _quantize(base + Decimal(str(rng.uniform(-0.5, 0.5))), tick)
        spread = tick * Decimal("2")
        return Quote(
            instrument_id=instrument_id,
            timestamp=now,
            last_price=last,
            open=last,
            high=_quantize(last + tick, tick),
            low=_quantize(last - tick, tick),
            close=last,
            volume=Decimal(rng.randint(1000, 100000)),
            best_bid=_quantize(last - spread, tick),
            best_ask=_quantize(last + spread, tick),
            source="fixture",
            is_synthetic=True,
        )

    def health(self) -> dict:
        return {
            "provider_id": self.provider_id,
            "is_synthetic": True,
            "status": "OK",
            "message": "Synthetic fixture data only; no real market data.",
        }

    def open_stream(self) -> "MarketDataStream":
        return FixtureMarketDataStream()


class FixtureMarketDataStream(MarketDataStream):
    """Deterministic, thread-free stream. Tests emit events explicitly."""

    def __init__(self) -> None:
        self._subs: set[str] = set()
        self._running = False
        self._listeners: list = []

    def subscribe(self, instrument_ids) -> None:
        self._subs.update(instrument_ids)

    def unsubscribe(self, instrument_ids) -> None:
        for i in instrument_ids:
            self._subs.discard(i)

    def start(self) -> None:
        self._running = True

    def stop(self) -> None:
        self._running = False

    def subscriptions(self) -> list[str]:
        return sorted(self._subs)

    def health(self) -> dict:
        return {
            "status": "OK" if self._running else "STOPPED",
            "is_synthetic": True,
            "subscriptions": len(self._subs),
        }

    def on_event(self, callback) -> None:
        self._listeners.append(callback)

    def emit(self, event: StreamEvent) -> None:
        if not self._running:
            raise DataUnavailableError("Stream is not running.")
        if event.instrument_id not in self._subs:
            return
        for listener in self._listeners:
            listener(event)
