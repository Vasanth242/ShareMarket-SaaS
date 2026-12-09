from __future__ import annotations

from decimal import Decimal
from io import StringIO

from django.core.management import call_command

from apps.instances import services as instance_services
from apps.portfolio import services as portfolio_services
from apps.portfolio.reconciliation import reconcile_user
from apps.portfolio.tests.test_ledger import CE, PortfolioTestCase


class ReconciliationTests(PortfolioTestCase):
    def state_active(self, instance, instrument=CE, qty=50):
        instance_services.set_state(
            instance,
            "index",
            "engine",
            {"active_position": {"instrument_id": instrument, "quantity": qty}},
            expected_version=0,
        )

    def test_matching_state_and_ledger(self):
        instance = self.make_index_instance()
        self.buy(instance, CE, 50, 175)
        self.state_active(instance, qty=50)
        report = reconcile_user(self.user)
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["instances_checked"], 1)

    def test_quantity_mismatch(self):
        instance = self.make_index_instance()
        self.buy(instance, CE, 50, 175)
        self.state_active(instance, qty=40)
        report = reconcile_user(self.user)
        self.assertFalse(report["ok"])
        self.assertEqual(report["discrepancies"][0]["type"], "QUANTITY_MISMATCH")

    def test_state_without_ledger(self):
        instance = self.make_index_instance()
        self.state_active(instance, qty=50)
        report = reconcile_user(self.user)
        self.assertEqual(report["discrepancies"][0]["type"], "LEDGER_MISSING")

    def test_ledger_without_state(self):
        instance = self.make_index_instance()
        self.buy(instance, CE, 50, 175)
        report = reconcile_user(self.user)
        self.assertEqual(report["discrepancies"][0]["type"], "STATE_MISSING")

    def test_reconciliation_is_read_only(self):
        instance = self.make_index_instance()
        self.buy(instance, CE, 50, 175)
        self.state_active(instance, qty=50)
        before = instance_services.get_state(instance, "index", "engine").version
        reconcile_user(self.user)
        after = instance_services.get_state(instance, "index", "engine").version
        self.assertEqual(before, after)
        self.assertEqual(
            Decimal(portfolio_services.open_positions(self.user)[0]["quantity"]),
            Decimal("50"),
        )

    def test_reconcile_command_outputs_report(self):
        instance = self.make_index_instance()
        self.buy(instance, CE, 50, 175)
        self.state_active(instance, qty=50)
        out = StringIO()
        call_command("reconcile_paper", user="p8@example.com", stdout=out)
        text = out.getvalue()
        self.assertIn('"ok": true', text)
        self.assertIn('"instances_checked": 1', text)
