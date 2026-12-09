from __future__ import annotations

from datetime import date, datetime, time as dtime
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.test import SimpleTestCase

from apps.strategy_index import parity

IST = ZoneInfo("Asia/Kolkata")


class IndexParityTests(SimpleTestCase):
    def test_strike_rounds_up(self):
        self.assertEqual(parity.round_up_strike("24000", 50), Decimal("24000"))
        self.assertEqual(parity.round_up_strike("24000.01", 50), Decimal("24050"))
        self.assertEqual(parity.round_up_strike("23999.99", 50), Decimal("24000"))
        self.assertEqual(parity.round_up_strike("24050", 50), Decimal("24050"))

    def test_tick_rounding_matches_original(self):
        self.assertEqual(parity.round_to_tick("175.03", "0.05"), Decimal("175.05"))
        self.assertEqual(parity.round_to_tick("175.02", "0.05"), Decimal("175.00"))
        self.assertEqual(parity.round_to_tick("175.00", "0.05"), Decimal("175.00"))

    def test_option_reference(self):
        self.assertEqual(
            parity.option_reference("210", "150", "190", "130"), Decimal("170")
        )

    def test_entry_cap_and_initial_stop(self):
        self.assertEqual(parity.entry_cap("170", 1.05), Decimal("178.50"))
        self.assertEqual(parity.initial_stop("175", 25), Decimal("150"))
        self.assertEqual(parity.trailing_stop("175", 25, 45, 20), None)
        self.assertEqual(parity.trailing_stop("175", 44, 45, 20), None)
        self.assertEqual(parity.trailing_stop("175", 45, 45, 20), Decimal("195"))
        self.assertEqual(parity.trailing_stop("175", 64, 45, 20), Decimal("195"))
        self.assertEqual(parity.trailing_stop("175", 65, 45, 20), Decimal("215"))
        self.assertEqual(parity.trailing_stop("175", 85, 45, 20), Decimal("235"))
        self.assertEqual(parity.trailing_level("85", 45, 20), 2)

    def test_signal_kinds(self):
        self.assertEqual(parity.signal_kind(None, 170, 171, True), "OPENING")
        self.assertEqual(parity.signal_kind(169, 170, 171, True), "CROSS")
        self.assertIsNone(parity.signal_kind(171, 170, 172, True))
        self.assertIsNone(parity.signal_kind(169, 170, 169, True))
        self.assertIsNone(parity.signal_kind(169, 170, 171, False))

    def test_time_boundaries(self):
        ts = lambda h, m: datetime(2026, 11, 30, h, m, tzinfo=IST)
        self.assertTrue(parity.in_entry_window(ts(9, 16), dtime(9, 16), dtime(15, 15)))
        self.assertTrue(parity.in_entry_window(ts(15, 15), dtime(9, 16), dtime(15, 15)))
        self.assertFalse(parity.in_entry_window(ts(9, 15), dtime(9, 16), dtime(15, 15)))
        self.assertFalse(parity.in_entry_window(ts(15, 16), dtime(9, 16), dtime(15, 15)))
        self.assertFalse(parity.should_force_exit(ts(15, 34), dtime(15, 35)))
        self.assertTrue(parity.should_force_exit(ts(15, 35), dtime(15, 35)))
