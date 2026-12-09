from __future__ import annotations

from dataclasses import replace
from datetime import date

from apps.marketdata.contracts import InstrumentType, OptionType
from apps.strategy_index import parity
from apps.strategy_index.engine import IndexAvgEngine, _new_state
from apps.strategy_index.provider import (
    CE_ID,
    PE_ID,
    IndexFixtureMarketDataProvider,
)
from apps.strategy_index.tests.base import IndexTestCase
from apps.strategy_index.tests.factories import DAY, at, ce


class InstrumentSelectionTests(IndexTestCase):
    def provider(self):
        return IndexFixtureMarketDataProvider()

    def test_selects_nearest_expiry_pair(self):
        provider = self.provider()
        contracts, expiry = parity.select_contracts(
            provider.list_instruments(exchange="NFO"),
            today=DAY,
            strike=24050,
        )
        self.assertEqual(expiry, date(2026, 12, 24))
        self.assertEqual(contracts["CE"].instrument_id, CE_ID)
        self.assertEqual(contracts["PE"].instrument_id, PE_ID)
        self.assertEqual(contracts["CE"].option_type, OptionType.CE)
        self.assertEqual(contracts["PE"].option_type, OptionType.PE)

    def test_missing_strike_raises(self):
        with self.assertRaises(parity.InstrumentSelectionError):
            parity.select_contracts(
                self.provider().list_instruments(exchange="NFO"),
                today=DAY,
                strike=99999,
            )

    def test_duplicate_side_raises(self):
        instruments = self.provider().list_instruments(exchange="NFO")
        duplicate = replace(
            next(i for i in instruments if i.instrument_id == CE_ID),
            instrument_id="NFO:DUPLICATE-CE",
            trading_symbol="DUPLICATE-CE",
        )
        with self.assertRaises(parity.InstrumentSelectionError):
            parity.select_contracts(
                instruments + [duplicate], today=DAY, strike=24050
            )

    def test_expired_contracts_are_not_selected(self):
        instruments = self.provider().list_instruments(exchange="NFO")
        future = [
            i for i in instruments if i.expiry and i.expiry >= date(2027, 1, 1)
        ]
        with self.assertRaises(parity.InstrumentSelectionError):
            parity.select_contracts(future, today=DAY, strike=24050)

    def test_missing_option_previous_candle_skips_day(self):
        provider = self.provider()
        provider.set_daily_candles(
            [c for c in provider._daily if c.instrument_id != PE_ID]
        )
        engine = IndexAvgEngine(
            instance=self.make_instance(),
            provider=provider,
            state=_new_state(),
            config=self.make_instance().config,
        )
        result = engine.run([ce(at(9, 16, 5), "171", ask="175")], clock=at(9, 16, 10))
        self.assertIn("DAY_SKIPPED", [a["type"] for a in result["actions"]])
        self.assertFalse(engine.state["prepared"])
        self.assertIsNone(engine.state["active_position"])
        self.assertTrue(engine.errors)

    def test_missing_spot_candle_skips_day(self):
        provider = self.provider()
        provider.set_daily_candles(
            [c for c in provider._daily if c.instrument_id != "NSE:NIFTY 50"]
        )
        instance = self.make_instance()
        engine = IndexAvgEngine(
            instance=instance,
            provider=provider,
            state=_new_state(),
            config=instance.config,
        )
        engine.run([ce(at(9, 16, 5), "171", ask="175")], clock=at(9, 16, 10))
        self.assertIn("DAY_SKIPPED", [a["type"] for a in engine.actions])
