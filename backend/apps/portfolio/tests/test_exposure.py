from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

from apps.execution import services as execution_services
from apps.portfolio import services as portfolio_services
from apps.risk import services as risk_services
from apps.risk.models import RiskConfiguration

from .test_ledger import CE, PortfolioTestCase


class ExposureTests(PortfolioTestCase):
    def intent(self, instance, *, instrument=CE, side="BUY", qty=10, price=175, intent_type="ENTRY"):
        return execution_services.create_intent(
            user=self.user,
            instance=instance,
            strategy_slug=instance.strategy.slug,
            instrument_id=instrument,
            side=side,
            quantity=Decimal(str(qty)),
            order_type="MARKET",
            intent_type=intent_type,
            price=Decimal(str(price)),
            idempotency_key=f"exp-{uuid4()}",
        )

    def test_exposure_snapshot_across_strategies(self):
        st = self.make_st_instance()
        index = self.make_index_instance()
        self.buy(st, "NSE:DEMO-EQ", 10, 100)
        self.buy(index, CE, 50, 175)
        snapshot = portfolio_services.exposure_snapshot(self.user)
        self.assertEqual(snapshot["open_positions"], 2)
        self.assertEqual(Decimal(snapshot["gross_exposure"]), Decimal("9750"))

    def test_max_open_positions_uses_filled_positions(self):
        instance = self.make_index_instance()
        self.buy(instance, CE, 50, 175)
        RiskConfiguration.objects.create(user=self.user, max_open_positions=1)
        result = risk_services.evaluate_order_intent(
            self.intent(instance), user=self.user
        )
        self.assertFalse(result.approved)
        self.assertEqual(result.code, risk_services.OPEN_POSITIONS_EXCEEDED)
        self.assertEqual(result.snapshot["open_positions"], 1)

    def test_gross_exposure_limit(self):
        instance = self.make_index_instance()
        self.buy(instance, CE, 50, 175)
        RiskConfiguration.objects.create(
            user=self.user, max_gross_exposure=Decimal("8000")
        )
        result = risk_services.evaluate_order_intent(
            self.intent(instance), user=self.user
        )
        self.assertFalse(result.approved)
        self.assertEqual(result.code, risk_services.GROSS_EXPOSURE_EXCEEDED)
        self.assertEqual(Decimal(result.snapshot["gross_exposure"]), Decimal("8750"))

    def test_exit_is_exempt_from_exposure_limits(self):
        instance = self.make_index_instance()
        self.buy(instance, CE, 50, 175)
        RiskConfiguration.objects.create(
            user=self.user,
            max_open_positions=1,
            max_gross_exposure=Decimal("1"),
            is_enabled=False,
        )
        result = risk_services.evaluate_order_intent(
            self.intent(instance, side="SELL", intent_type="STOP_LOSS"),
            user=self.user,
        )
        self.assertTrue(result.approved)
        self.assertTrue(result.snapshot["exit_exempt"])
