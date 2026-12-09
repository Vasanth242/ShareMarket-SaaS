from __future__ import annotations

from datetime import datetime, timedelta, timezone as dt_tz, date
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.test import SimpleTestCase

from apps.core.tests.phase8_base import Phase8TestCase
from apps.marketdata.contracts import (
    Candle,
    Instrument,
    InstrumentType,
    OptionType,
    StreamEvent,
    Timeframe,
    Quote,
)
from apps.marketdata.errors import InvalidCandleError, InvalidInstrumentError, InstrumentNotFoundError
from apps.marketdata.normalization import normalize_candles
from apps.marketdata.providers.fixture import FixtureMarketDataProvider

IST = ZoneInfo("Asia/Kolkata")


class InstrumentContractTests(SimpleTestCase):
    def test_option_requires_expiry_strike_and_type(self):
        inst = Instrument(
            instrument_id="NFO:X",
            exchange="NFO",
            trading_symbol="X",
            name="X",
            instrument_type=InstrumentType.OPTION,
            tick_size=Decimal("0.05"),
        )
        with self.assertRaises(InvalidInstrumentError):
            inst.validate()

    def test_equity_must_not_have_strike(self):
        inst = Instrument(
            instrument_id="NSE:X",
            exchange="NSE",
            trading_symbol="X",
            name="X",
            instrument_type=InstrumentType.EQUITY,
            tick_size=Decimal("0.05"),
            strike=Decimal("100"),
        )
        with self.assertRaises(InvalidInstrumentError):
            inst.validate()

    def test_valid_option(self):
        inst = Instrument(
            instrument_id="NFO:X",
            exchange="NFO",
            trading_symbol="X",
            name="X",
            instrument_type=InstrumentType.OPTION,
            tick_size=Decimal("0.05"),
            expiry=date(2026, 12, 31),
            strike=Decimal("1000"),
            option_type=OptionType.CE,
        )
        inst.validate()


class CandleTests(SimpleTestCase):
    def _candle(self, ts, **over):
        base = dict(
            instrument_id="NSE:DEMO-EQ",
            timeframe=Timeframe.MINUTE_5,
            timestamp=ts,
            open=Decimal("100"),
            high=Decimal("101"),
            low=Decimal("99"),
            close=Decimal("100.5"),
            volume=Decimal("1000"),
        )
        base.update(over)
        return Candle(**base)

    def test_invalid_high_rejected(self):
        with self.assertRaises(InvalidCandleError):
            self._candle(datetime(2026, 1, 1, 9, 15, tzinfo=IST), high=Decimal("99"))

    def test_naive_timestamp_rejected(self):
        with self.assertRaises(InvalidCandleError):
            self._candle(datetime(2026, 1, 1, 9, 15))

    def test_normalize_sorts_and_dedups(self):
        t1 = datetime(2026, 1, 1, 9, 20, tzinfo=IST)
        t2 = datetime(2026, 1, 1, 9, 15, tzinfo=IST)
        candles = [self._candle(t1), self._candle(t2), self._candle(t1)]
        normalized = normalize_candles(candles)
        self.assertEqual(len(normalized), 2)
        self.assertEqual(normalized[0].timestamp, t2)
        self.assertEqual(normalized[1].timestamp, t1)

    def test_timeframe_parse(self):
        self.assertEqual(Timeframe.parse("5m"), Timeframe.MINUTE_5)
        self.assertEqual(Timeframe.parse("day"), Timeframe.DAY)


class FixtureProviderTests(SimpleTestCase):
    def setUp(self):
        self.provider = FixtureMarketDataProvider()

    def test_instruments(self):
        instruments = self.provider.list_instruments()
        self.assertGreaterEqual(len(instruments), 5)
        self.assertTrue(all(i.instrument_id for i in instruments))

    def test_unknown_instrument(self):
        with self.assertRaises(InstrumentNotFoundError):
            self.provider.get_instrument("NSE:NOPE")

    def test_deterministic_candles(self):
        start = datetime(2026, 1, 5, 9, 15, tzinfo=IST)
        end = datetime(2026, 1, 5, 10, 15, tzinfo=IST)
        a = self.provider.get_candles("NSE:DEMO-EQ", Timeframe.MINUTE_5, start, end)
        b = self.provider.get_candles("NSE:DEMO-EQ", Timeframe.MINUTE_5, start, end)
        self.assertTrue(a)
        self.assertEqual([c.timestamp for c in a], [c.timestamp for c in b])
        self.assertEqual([c.close for c in a], [c.close for c in b])
        # ordered ascending
        self.assertEqual(a, sorted(a, key=lambda c: c.timestamp))

    def test_daily_candles_exclude_weekends(self):
        start = datetime(2026, 1, 1, 0, 0, tzinfo=IST)  # Thu
        end = datetime(2026, 1, 10, 0, 0, tzinfo=IST)
        candles = self.provider.get_candles("NSE:DEMO-EQ", Timeframe.DAY, start, end)
        self.assertTrue(all(c.timestamp.weekday() < 5 for c in candles))

    def test_quote_is_synthetic(self):
        q = self.provider.get_quote("NSE:DEMO-EQ")
        self.assertTrue(q.is_synthetic)
        self.assertGreater(q.last_price, 0)
        self.assertIsInstance(q, Quote)

    def test_stream_lifecycle_and_events(self):
        stream = self.provider.open_stream()
        received = []
        stream.on_event(received.append)
        stream.subscribe(["NSE:DEMO-EQ"])
        stream.start()
        self.assertEqual(stream.subscriptions(), ["NSE:DEMO-EQ"])
        stream.emit(
            StreamEvent(
                instrument_id="NSE:DEMO-EQ",
                timestamp=datetime.now(tz=IST),
                last_price=Decimal("1000"),
            )
        )
        self.assertEqual(len(received), 1)
        stream.unsubscribe(["NSE:DEMO-EQ"])
        stream.stop()
        self.assertEqual(stream.subscriptions(), [])


class MarketDataApiTests(Phase8TestCase):
    def test_requires_auth(self):
        self.assertEqual(self.client.get("/api/v1/marketdata/instruments/").status_code, 401)

    def test_instruments_api(self):
        access = self.login_access("p8@example.com")
        resp = self.client.get("/api/v1/marketdata/instruments/", **self.auth(access))
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json())
        self.assertTrue(resp.json()[0]["is_synthetic"])

    def test_candles_api(self):
        access = self.login_access("p8@example.com")
        resp = self.client.get(
            "/api/v1/marketdata/candles/",
            {
                "instrument_id": "NSE:DEMO-EQ",
                "timeframe": "5minute",
                "start": "2026-01-05T09:15:00+05:30",
                "end": "2026-01-05T10:15:00+05:30",
            },
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data)
        self.assertEqual(data, sorted(data, key=lambda c: c["timestamp"]))
        self.assertTrue(data[0]["is_synthetic"])

    def test_invalid_timeframe(self):
        access = self.login_access("p8@example.com")
        resp = self.client.get(
            "/api/v1/marketdata/candles/",
            {
                "instrument_id": "NSE:DEMO-EQ",
                "timeframe": "nope",
                "start": "2026-01-05T09:15:00+05:30",
                "end": "2026-01-05T10:15:00+05:30",
            },
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 400)

    def test_unknown_instrument_404(self):
        access = self.login_access("p8@example.com")
        resp = self.client.get(
            "/api/v1/marketdata/instruments/NSE:NOPE/", **self.auth(access)
        )
        self.assertEqual(resp.status_code, 404)

    def test_health_flags_synthetic(self):
        access = self.login_access("p8@example.com")
        resp = self.client.get("/api/v1/marketdata/health/", **self.auth(access))
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["synthetic_only"])
