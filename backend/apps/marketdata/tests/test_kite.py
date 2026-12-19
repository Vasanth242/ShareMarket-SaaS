"""Deterministic Kite market-data adapter tests; no network or credentials."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from django.test import SimpleTestCase

from apps.marketdata.contracts import Timeframe
from apps.marketdata.errors import InvalidTickError
from apps.marketdata.providers.kite import KiteMarketDataProvider, KiteTickerStream


class FakeTicker:
    MODE_FULL = "full"

    def __init__(self):
        self.subscribed: list[int] = []
        self.unsubscribed: list[int] = []
        self.mode_calls: list[tuple[str, list[int]]] = []
        self.closed = False

    def subscribe(self, tokens):
        self.subscribed.extend(tokens)

    def unsubscribe(self, tokens):
        self.unsubscribed.extend(tokens)

    def set_mode(self, mode, tokens):
        self.mode_calls.append((mode, list(tokens)))

    def connect(self, threaded=True):
        return None

    def close(self):
        self.closed = True


class FakeRest:
    def instruments(self):
        return [
            {
                "exchange": "NSE",
                "tradingsymbol": "ABC",
                "name": "ABC",
                "instrument_type": "EQ",
                "instrument_token": 1,
                "tick_size": "0.05",
                "lot_size": 1,
                "expiry": None,
                "strike": None,
            },
            {
                "exchange": "NFO",
                "tradingsymbol": "NIFTYCE",
                "name": "NIFTY",
                "instrument_type": "CE",
                "instrument_token": 2,
                "tick_size": "0.05",
                "lot_size": 50,
                "expiry": "2026-12-24",
                "strike": "24000",
            },
        ]

    def historical_data(self, token, start, end, interval):
        return [
            {
                "date": datetime.now(timezone.utc).isoformat(),
                "open": 100,
                "high": 105,
                "low": 99,
                "close": 104,
                "volume": 10,
            }
        ]

    def quote(self, symbol):
        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "last_price": 104,
            "ohlc": {"open": 100, "high": 105, "low": 99, "close": 104},
            "volume": 10,
            "depth": {"buy": [{"price": 103.9}], "sell": [{"price": 104.1}]},
        }


class KiteMarketDataTests(SimpleTestCase):
    def setUp(self):
        self.ticker = FakeTicker()
        self.provider = KiteMarketDataProvider(
            rest=FakeRest(),
            api_key="test-key",
            access_token="test-token",
            ticker_factory=lambda *_: self.ticker,
            token_symbols={1: "NSE:ABC", 2: "NFO:NIFTYCE"},
        )

    def test_instrument_mapping_and_candles(self):
        instruments = self.provider.list_instruments("NSE")
        self.assertEqual([i.instrument_id for i in instruments], ["NSE:ABC"])
        candles = self.provider.get_candles(
            "NSE:ABC", Timeframe.MINUTE_5, datetime.now(timezone.utc), datetime.now(timezone.utc)
        )
        self.assertEqual(len(candles), 1)
        self.assertEqual(candles[0].close, Decimal("104"))
        quote = self.provider.get_quote("NSE:ABC")
        self.assertEqual(quote.best_bid, Decimal("103.9"))

    def test_stream_connect_restores_subscription_and_accepts_tick(self):
        stream = self.provider.open_stream()
        events = []
        stream.on_event(events.append)
        stream.subscribe(["NSE:ABC"])
        stream.start()
        stream._on_connect()
        self.assertTrue(stream.connected)
        self.assertEqual(self.ticker.subscribed, [1])
        stream._on_ticks(
            None,
            [{
                "instrument_token": 1,
                "exchange_timestamp": datetime.now(timezone.utc).isoformat(),
                "last_price": 101,
                "sequence": 1,
                "depth": {"buy": [{"price": 100.9}], "sell": [{"price": 101.1}]},
            }],
        )
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].instrument_id, "NSE:ABC")
        self.assertEqual(events[0].source, "kite")

    def test_duplicate_and_stale_ticks_are_rejected(self):
        stream = self.provider.open_stream()
        stream.start()
        stream._on_connect()
        raw = {
            "instrument_token": 1,
            "exchange_timestamp": datetime.now(timezone.utc).isoformat(),
            "last_price": 101,
            "sequence": 2,
        }
        stream._on_ticks(None, [raw])
        with self.assertRaises(InvalidTickError):
            stream._accept_tick(raw)
        stale = dict(raw, sequence=3, exchange_timestamp=(datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat())
        with self.assertRaises(InvalidTickError):
            stream._accept_tick(stale)
    def test_disconnect_and_stop_cleanup(self):
        stream = self.provider.open_stream()
        stream.start()
        stream._on_connect()
        stream._on_close(code=1006, reason="network")
        self.assertFalse(stream.connected)
        stream.stop()
        self.assertTrue(self.ticker.closed)
        self.assertEqual(stream.health()["status"], "STOPPED")
