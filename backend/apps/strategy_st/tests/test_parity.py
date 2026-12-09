from __future__ import annotations

from decimal import Decimal

from django.test import SimpleTestCase

from apps.strategy_st import parity


class SlLimitParityTests(SimpleTestCase):
    """Mirrors original tests/test_sl_limit_pricing_isolated.py expected values."""

    def test_long_0_10(self):
        limit, trigger = parity.sl_limit_prices("LONG", Decimal("4641.07"), Decimal("0.10"))
        self.assertEqual(trigger, Decimal("4641.00"))
        self.assertEqual(limit, Decimal("4636.40"))

    def test_short_0_10(self):
        limit, trigger = parity.sl_limit_prices("SHORT", Decimal("1834.88"), Decimal("0.10"))
        self.assertEqual(trigger, Decimal("1834.90"))
        self.assertEqual(limit, Decimal("1836.80"))

    def test_long_0_05(self):
        limit, trigger = parity.sl_limit_prices("LONG", Decimal("100.03"), Decimal("0.05"))
        self.assertEqual(trigger, Decimal("100.00"))
        self.assertEqual(limit, Decimal("99.90"))

    def test_short_0_05(self):
        limit, trigger = parity.sl_limit_prices("SHORT", Decimal("100.03"), Decimal("0.05"))
        self.assertEqual(trigger, Decimal("100.05"))
        self.assertEqual(limit, Decimal("100.15"))

    def test_long_tick_1(self):
        limit, trigger = parity.sl_limit_prices("LONG", Decimal("4641.07"), Decimal("1"))
        self.assertEqual(trigger, Decimal("4641"))
        self.assertEqual(limit, Decimal("4636"))

    def test_short_tick_1(self):
        limit, trigger = parity.sl_limit_prices("SHORT", Decimal("4641.07"), Decimal("1"))
        self.assertEqual(trigger, Decimal("4642"))
        self.assertEqual(limit, Decimal("4646"))

    def test_zero_cushion(self):
        limit, trigger = parity.sl_limit_prices(
            "LONG", Decimal("4641.07"), Decimal("0.10"), cushion=Decimal("0")
        )
        self.assertEqual(limit, trigger)

    def test_invalid_side(self):
        with self.assertRaises(ValueError):
            parity.sl_limit_prices("BUY", Decimal("100"), Decimal("0.10"))

    def test_invalid_sl(self):
        with self.assertRaises(ValueError):
            parity.sl_limit_prices("LONG", Decimal("0"), Decimal("0.10"))


class TargetsAndRiskTests(SimpleTestCase):
    def test_long_targets(self):
        t1, t2 = parity.entry_targets("LONG", Decimal("100"), Decimal("1"), Decimal("2"))
        self.assertEqual(t1, Decimal("101.00"))
        self.assertEqual(t2, Decimal("102.00"))

    def test_short_targets(self):
        t1, t2 = parity.entry_targets("SHORT", Decimal("100"), Decimal("1"), Decimal("2"))
        self.assertEqual(t1, Decimal("99.00"))
        self.assertEqual(t2, Decimal("98.00"))

    def test_stop_from_candle(self):
        self.assertEqual(
            parity.stop_from_candle("LONG", Decimal("110"), Decimal("100"), Decimal("0.25")),
            Decimal("99.75"),
        )
        self.assertEqual(
            parity.stop_from_candle("SHORT", Decimal("110"), Decimal("100"), Decimal("0.25")),
            Decimal("110.275"),
        )

    def test_risk_pct(self):
        self.assertEqual(parity.risk_pct(Decimal("100"), Decimal("99")), Decimal("1"))
        self.assertEqual(parity.risk_pct(Decimal("100"), Decimal("101")), Decimal("1"))


class QualityTests(SimpleTestCase):
    def test_body_pct(self):
        self.assertEqual(
            parity.candle_body_pct(Decimal("100"), Decimal("101"), Decimal("99"), Decimal("100.5")),
            Decimal("0.25"),
        )

    def test_close_location(self):
        self.assertEqual(
            parity.close_location_pct(Decimal("101"), Decimal("99"), Decimal("100.5")),
            Decimal("0.75"),
        )

    def test_range_pct(self):
        self.assertEqual(
            parity.candle_range_pct(Decimal("101"), Decimal("99"), Decimal("100")),
            Decimal("2"),
        )

    def test_avg_previous_volume(self):
        self.assertEqual(
            parity.avg_previous_volume([Decimal("10"), Decimal("20"), Decimal("30")], 2),
            Decimal("25"),
        )


class MarginSizingTests(SimpleTestCase):
    def test_even_quantity(self):
        qty = parity.margin_sized_even_quantity(
            Decimal("100"), Decimal("10000"), Decimal("5")
        )
        self.assertEqual(qty, 500)
        self.assertEqual(qty % 2, 0)

    def test_budget_too_small(self):
        self.assertIsNone(
            parity.margin_sized_even_quantity(Decimal("100"), Decimal("1"), Decimal("1"))
        )

    def test_no_odd_quantity(self):
        qty = parity.margin_sized_even_quantity(
            Decimal("300"), Decimal("10000"), Decimal("5")
        )
        self.assertEqual(qty % 2, 0)


class SupertrendTests(SimpleTestCase):
    def test_atr_seed_matches_mean_true_range(self):
        highs = [Decimal(x) for x in ["10", "11", "12", "13", "14"]]
        lows = [Decimal(x) for x in ["9", "10", "11", "12", "13"]]
        closes = [Decimal(x) for x in ["9.5", "10.5", "11.5", "12.5", "13.5"]]
        atr = parity.calculate_atr(highs, lows, closes, period=3)
        # TR0=1, TR1=max(1,1.5,1.5)=1.5, TR2=max(1,1.5,1.5)=1.5 -> seed=1.3333
        self.assertIsNone(atr[1])
        self.assertAlmostEqual(float(atr[2]), (1 + 1.5 + 1.5) / 3, places=4)

    def test_uptrend_direction_is_negative(self):
        closes = [Decimal(100 + i) for i in range(40)]
        highs = [c + Decimal("1") for c in closes]
        lows = [c - Decimal("1") for c in closes]
        result = parity.compute_supertrend(highs, lows, closes, 10, Decimal("3"))
        self.assertEqual(result["direction"][-1], -1)
        self.assertLess(result["st"][-1], closes[-1])

    def test_downtrend_direction_is_positive(self):
        closes = [Decimal(200 - i) for i in range(40)]
        highs = [c + Decimal("1") for c in closes]
        lows = [c - Decimal("1") for c in closes]
        result = parity.compute_supertrend(highs, lows, closes, 10, Decimal("3"))
        self.assertEqual(result["direction"][-1], 1)
        self.assertGreater(result["st"][-1], closes[-1])

    def test_insufficient_data(self):
        result = parity.compute_supertrend(
            [Decimal("1")], [Decimal("1")], [Decimal("1")], 10, Decimal("3")
        )
        self.assertIsNone(result["st"][0])
