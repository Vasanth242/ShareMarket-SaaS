"""Kite Connect market-data adapter.

The real SDK is optional and imported only by the default ticker factory. Tests
inject deterministic fakes, so this module never contacts a network or requires
credentials during CI/local tests.
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Callable, Mapping, Sequence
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
    to_decimal,
)
from ..errors import (
    DataUnavailableError,
    InstrumentNotFoundError,
    InvalidInstrumentError,
    InvalidTickError,
)
from ..normalization import ensure_aware, normalize_candles
from ..ticks import validate_tick_event

_IST = ZoneInfo(IST_TZ)
logger = logging.getLogger("apps.marketdata.kite")


def default_ticker_factory(api_key: str, access_token: str):
    """Construct KiteTicker lazily; credentials are never logged."""
    from kiteconnect import KiteTicker  # type: ignore

    return KiteTicker(api_key, access_token, reconnect=False)


class KiteTickerStream(MarketDataStream):
    """Validated, reconnecting KiteTicker subscription boundary."""

    def __init__(
        self,
        *,
        api_key: str,
        access_token: str,
        token_symbols: Mapping[int, str],
        ticker_factory: Callable[[str, str], Any] = default_ticker_factory,
        stale_after_seconds: int = 15,
        max_backoff_seconds: float = 30.0,
        now_fn: Callable[[], datetime] | None = None,
    ):
        self._api_key = api_key
        self._access_token = access_token
        self._token_symbols = {int(k): str(v) for k, v in token_symbols.items()}
        self._ticker_factory = ticker_factory
        self._stale_after = max(1, int(stale_after_seconds))
        self._max_backoff = max(1.0, float(max_backoff_seconds))
        self._now = now_fn or (lambda: datetime.now(timezone.utc))
        self._subscriptions: set[str] = set()
        self._ticker = None
        self._running = False
        self._connected = False
        self._listeners: list[Callable[[StreamEvent], None]] = []
        self._last_sequence: dict[int, int] = {}
        self._last_tick_at: datetime | None = None
        self._last_error = ""
        self._stop = threading.Event()
        self._reconnect_thread: threading.Thread | None = None

    @property
    def connected(self) -> bool:
        return self._connected

    def on_event(self, callback: Callable[[StreamEvent], None]) -> None:
        self._listeners.append(callback)

    def subscribe(self, instrument_ids: Sequence[str]) -> None:
        additions = {str(value) for value in instrument_ids}
        unknown = additions - set(self._token_symbols.values())
        if unknown:
            raise InvalidInstrumentError(
                "Unknown Kite instrument ids: " + ", ".join(sorted(unknown))
            )
        self._subscriptions.update(additions)
        if self._connected and self._ticker is not None:
            tokens = self._tokens_for(additions)
            if tokens:
                self._ticker.subscribe(tokens)
                self._ticker.set_mode(self._ticker.MODE_FULL, tokens)

    def unsubscribe(self, instrument_ids: Sequence[str]) -> None:
        removals = {str(value) for value in instrument_ids}
        self._subscriptions.difference_update(removals)
        if self._connected and self._ticker is not None:
            tokens = self._tokens_for(removals)
            if tokens:
                self._ticker.unsubscribe(tokens)

    def subscriptions(self) -> list[str]:
        return sorted(self._subscriptions)

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._stop.clear()
        self._connect()

    def stop(self) -> None:
        self._stop.set()
        self._running = False
        self._connected = False
        ticker = self._ticker
        self._ticker = None
        if ticker is not None:
            try:
                ticker.close()
            except Exception:
                logger.exception("KiteTicker close failed")

    def health(self) -> dict:
        age = None
        if self._last_tick_at is not None:
            age = max(0.0, (self._now() - self._last_tick_at).total_seconds())
        return {
            "provider_id": "kite",
            "status": "OK" if self._connected else ("STOPPED" if not self._running else "DISCONNECTED"),
            "connected": self._connected,
            "running": self._running,
            "subscriptions": len(self._subscriptions),
            "last_tick_age_seconds": int(age) if age is not None else None,
            "fresh": age is not None and age <= self._stale_after,
            "last_error": self._last_error,
            "is_synthetic": False,
        }

    # ---- connection lifecycle -------------------------------------------------

    def _connect(self) -> None:
        if not self._running or self._stop.is_set():
            return
        try:
            ticker = self._ticker_factory(self._api_key, self._access_token)
            ticker.on_connect = self._on_connect
            ticker.on_ticks = self._on_ticks
            ticker.on_close = self._on_close
            ticker.on_error = self._on_error
            self._ticker = ticker
            ticker.connect(threaded=True)
        except Exception as exc:
            self._last_error = type(exc).__name__
            logger.warning("KiteTicker connection failed: %s", type(exc).__name__)
            self._schedule_reconnect()

    def _on_connect(self, ws=None, response=None) -> None:
        self._connected = True
        self._last_error = ""
        ticker = self._ticker
        if ticker is None:
            return
        try:
            tokens = self._tokens_for(self._subscriptions)
            if tokens:
                ticker.subscribe(tokens)
                ticker.set_mode(ticker.MODE_FULL, tokens)
        except Exception as exc:
            self._last_error = type(exc).__name__
            logger.warning("Kite subscription restore failed: %s", type(exc).__name__)

    def _on_close(self, ws=None, code=None, reason=None) -> None:
        self._connected = False
        self._last_error = f"closed:{code}"[:64]
        if self._running and not self._stop.is_set():
            self._schedule_reconnect()

    def _on_error(self, ws=None, code=None, reason=None) -> None:
        self._last_error = f"error:{code}"[:64]
        logger.warning("KiteTicker error code=%s", code)

    def _schedule_reconnect(self) -> None:
        if self._reconnect_thread is not None and self._reconnect_thread.is_alive():
            return
        self._reconnect_thread = threading.Thread(
            target=self._reconnect_loop, name="kite-reconnect", daemon=True
        )
        self._reconnect_thread.start()

    def _reconnect_loop(self) -> None:
        backoff = 1.0
        while self._running and not self._stop.is_set():
            if self._stop.wait(backoff):
                return
            try:
                self._connect()
                if self._connected:
                    return
            except Exception:
                logger.exception("KiteTicker reconnect failed")
            backoff = min(self._max_backoff, backoff * 2)

    # ---- tick handling --------------------------------------------------------

    def _tokens_for(self, instrument_ids: set[str]) -> list[int]:
        wanted = {
            key for key, value in self._token_symbols.items() if value in instrument_ids
        }
        return sorted(wanted)

    def _on_ticks(self, ws=None, ticks=None) -> None:
        for raw in ticks or []:
            try:
                self._accept_tick(raw)
            except (InvalidTickError, ValueError, TypeError) as exc:
                self._last_error = type(exc).__name__
                logger.warning("Rejected Kite tick: %s", type(exc).__name__)

    def _accept_tick(self, raw: dict) -> None:
        if not isinstance(raw, dict):
            raise InvalidTickError("tick is not an object")
        try:
            token = int(raw.get("instrument_token"))
        except (TypeError, ValueError):
            raise InvalidTickError("instrument_token is invalid")
        instrument_id = self._token_symbols.get(token)
        if not instrument_id:
            raise InvalidTickError("instrument_token is not mapped")
        stamp = raw.get("exchange_timestamp") or raw.get("timestamp")
        try:
            timestamp = ensure_aware(datetime.fromisoformat(str(stamp).replace("Z", "+00:00")))
        except (TypeError, ValueError):
            raise InvalidTickError("tick timestamp is invalid")
        now = self._now()
        if timestamp > now + timedelta(seconds=2):
            raise InvalidTickError("tick timestamp is in the future")
        if (now - timestamp).total_seconds() > self._stale_after:
            raise InvalidTickError("tick is stale")
        sequence = raw.get("sequence")
        sequence = int(sequence) if sequence is not None else None
        previous = self._last_sequence.get(token)
        if sequence is not None and previous is not None and sequence <= previous:
            raise InvalidTickError("duplicate or out-of-order tick")
        depth = raw.get("depth") or {}
        buys = depth.get("buy") or []
        sells = depth.get("sell") or []
        bid = to_decimal(buys[0]["price"], field_name="best_bid") if buys else None
        ask = to_decimal(sells[0]["price"], field_name="best_ask") if sells else None
        event = StreamEvent(
            instrument_id=instrument_id,
            timestamp=timestamp.astimezone(_IST),
            last_price=to_decimal(raw.get("last_price"), field_name="last_price"),
            volume=(
                to_decimal(raw.get("volume"), field_name="volume")
                if raw.get("volume") is not None
                else None
            ),
            is_synthetic=False,
            best_bid=bid,
            best_ask=ask,
            sequence=sequence,
            source="kite",
        )
        errors = validate_tick_event(event)
        if errors:
            raise InvalidTickError("; ".join(errors))
        if sequence is not None:
            self._last_sequence[token] = sequence
        self._last_tick_at = now
        for listener in self._listeners:
            listener(event)


class KiteMarketDataProvider(MarketDataProvider):
    """REST + streaming Kite provider with injected transport."""

    def __init__(
        self,
        *,
        rest: Any,
        api_key: str,
        access_token: str,
        ticker_factory: Callable[[str, str], Any] = default_ticker_factory,
        token_symbols: Mapping[int, str] | None = None,
        stale_after_seconds: int = 15,
    ):
        self._rest = rest
        self._api_key = api_key
        self._access_token = access_token
        self._ticker_factory = ticker_factory
        self._token_symbols = {int(k): str(v) for k, v in (token_symbols or {}).items()}
        self._stale_after = stale_after_seconds
        self._instruments: dict[str, Instrument] | None = None

    @property
    def provider_id(self) -> str:
        return "kite"

    @property
    def is_synthetic(self) -> bool:
        return False

    def _load_instruments(self) -> dict[str, Instrument]:
        if self._instruments is not None:
            return self._instruments
        rows = self._rest.instruments()
        instruments: dict[str, Instrument] = {}
        for row in rows:
            exchange = str(row.get("exchange") or "")
            symbol = str(row.get("tradingsymbol") or "")
            if not exchange or not symbol:
                continue
            kind = str(row.get("instrument_type") or "").upper()
            if kind in ("CE", "PE"):
                instrument_type = InstrumentType.OPTION
                option_type = OptionType(kind)
            elif kind == "FUT":
                instrument_type = InstrumentType.FUTURE
                option_type = None
            elif exchange == "INDICES":
                instrument_type = InstrumentType.INDEX
                option_type = None
            else:
                instrument_type = InstrumentType.EQUITY
                option_type = None
            expiry = row.get("expiry")
            expiry_date = None
            if expiry:
                try:
                    expiry_date = datetime.fromisoformat(str(expiry)).date()
                except ValueError:
                    expiry_date = None
            try:
                instrument = Instrument(
                    instrument_id=f"{exchange}:{symbol}",
                    exchange=exchange,
                    trading_symbol=symbol,
                    name=str(row.get("name") or symbol),
                    instrument_type=instrument_type,
                    tick_size=to_decimal(row.get("tick_size") or "0.05", field_name="tick_size"),
                    lot_size=int(row["lot_size"]) if row.get("lot_size") else None,
                    expiry=expiry_date,
                    strike=to_decimal(row["strike"], field_name="strike") if row.get("strike") else None,
                    option_type=option_type,
                )
                instrument.validate()
            except (InvalidInstrumentError, ValueError, TypeError):
                continue
            instruments[instrument.instrument_id] = instrument
            token = row.get("instrument_token")
            if token is not None:
                self._token_symbols[int(token)] = instrument.instrument_id
        self._instruments = instruments
        return instruments

    def list_instruments(self, exchange: str | None = None) -> list[Instrument]:
        rows = list(self._load_instruments().values())
        return [row for row in rows if exchange is None or row.exchange == exchange.upper()]

    def get_instrument(self, instrument_id: str) -> Instrument:
        try:
            return self._load_instruments()[instrument_id]
        except KeyError as exc:
            raise InstrumentNotFoundError(f"Unknown instrument: {instrument_id}") from exc

    def get_candles(
        self, instrument_id: str, timeframe: Timeframe, start: datetime, end: datetime
    ) -> list[Candle]:
        instrument = self.get_instrument(instrument_id)
        token = next(
            (key for key, value in self._token_symbols.items() if value == instrument_id),
            None,
        )
        if token is None:
            raise DataUnavailableError("No Kite token mapping for this instrument.")
        rows = self._rest.historical_data(token, start, end, timeframe.value)
        candles = [
            Candle(
                instrument_id=instrument_id,
                timeframe=timeframe,
                timestamp=ensure_aware(
                    datetime.fromisoformat(
                        str(row["date"]).replace("Z", "+00:00")
                    )
                ),
                open=to_decimal(row["open"], field_name="open"),
                high=to_decimal(row["high"], field_name="high"),
                low=to_decimal(row["low"], field_name="low"),
                close=to_decimal(row["close"], field_name="close"),
                volume=to_decimal(row.get("volume") or 0, field_name="volume"),
            )
            for row in rows
        ]
        return normalize_candles(candles)

    def get_quote(self, instrument_id: str) -> Quote:
        instrument = self.get_instrument(instrument_id)
        data = self._rest.quote(instrument.instrument_id)
        return Quote(
            instrument_id=instrument_id,
            timestamp=ensure_aware(
                datetime.fromisoformat(str(data["timestamp"]).replace("Z", "+00:00"))
            ),
            last_price=to_decimal(data["last_price"], field_name="last_price"),
            open=to_decimal(data["ohlc"]["open"], field_name="open") if data.get("ohlc") else None,
            high=to_decimal(data["ohlc"]["high"], field_name="high") if data.get("ohlc") else None,
            low=to_decimal(data["ohlc"]["low"], field_name="low") if data.get("ohlc") else None,
            close=to_decimal(data["ohlc"]["close"], field_name="close") if data.get("ohlc") else None,
            volume=to_decimal(data.get("volume") or 0, field_name="volume"),
            best_bid=to_decimal(data["depth"]["buy"][0]["price"], field_name="best_bid")
            if data.get("depth", {}).get("buy")
            else None,
            best_ask=to_decimal(data["depth"]["sell"][0]["price"], field_name="best_ask")
            if data.get("depth", {}).get("sell")
            else None,
            source="kite",
            is_synthetic=False,
        )

    def open_stream(self) -> KiteTickerStream:
        self._load_instruments()
        return KiteTickerStream(
            api_key=self._api_key,
            access_token=self._access_token,
            token_symbols=self._token_symbols,
            ticker_factory=self._ticker_factory,
            stale_after_seconds=self._stale_after,
        )

    def health(self) -> dict:
        return {"provider_id": "kite", "is_synthetic": False, "status": "OK"}
