from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

from apps.execution import services
from apps.execution.models import PaperOrder
from apps.portfolio import services as portfolio_services
from apps.portfolio.tests.test_ledger import CE, PortfolioTestCase


class PartialFillLedgerTests(PortfolioTestCase):
    def partial_entry(self, instance, qty=50, fill_qty=20, price=100):
        intent = services.create_intent(
            user=self.user,
            instance=instance,
            strategy_slug=instance.strategy.slug,
            instrument_id=CE,
            side="BUY",
            quantity=Decimal(str(qty)),
            order_type="MARKET",
            intent_type="ENTRY",
            price=Decimal(str(price)),
            idempotency_key=f"partial-{uuid4()}",
        )
        return services.execute_intent(
            intent, fill_model="partial", fill_quantity=Decimal(str(fill_qty)),
            fill_price=Decimal(str(price)),
        )

    def partial_exit(self, instance, qty=20, fill_qty=10, price=110):
        intent = services.create_intent(
            user=self.user,
            instance=instance,
            strategy_slug=instance.strategy.slug,
            instrument_id=CE,
            side="SELL",
            quantity=Decimal(str(qty)),
            order_type="MARKET",
            intent_type="EXIT",
            price=Decimal(str(price)),
            idempotency_key=f"partial-exit-{uuid4()}",
        )
        return services.execute_intent(
            intent, fill_model="partial", fill_quantity=Decimal(str(fill_qty)),
            fill_price=Decimal(str(price)),
        )

    def test_partial_entry_and_exit_are_included(self):
        instance = self.make_index_instance()
        entry = self.partial_entry(instance)
        self.assertEqual(entry.status, PaperOrder.Status.PARTIALLY_FILLED)
        positions = portfolio_services.open_positions(self.user)
        self.assertEqual(len(positions), 1)
        self.assertEqual(Decimal(positions[0]["quantity"]), Decimal("20"))

        self.partial_exit(instance)
        positions = portfolio_services.open_positions(self.user)
        self.assertEqual(Decimal(positions[0]["quantity"]), Decimal("10"))
        self.assertEqual(Decimal(positions[0]["average_cost"]), Decimal("100"))

    def test_cancelled_partial_fill_remains_in_ledger(self):
        instance = self.make_index_instance()
        order = self.partial_entry(instance)
        order.status = PaperOrder.Status.CANCELLED
        order.save(update_fields=["status", "updated_at"])
        positions = portfolio_services.open_positions(self.user)
        self.assertEqual(Decimal(positions[0]["quantity"]), Decimal("20"))

    def test_multiple_entry_fills_average_cost(self):
        instance = self.make_index_instance()
        self.partial_entry(instance, qty=50, fill_qty=20, price=100)
        self.partial_entry(instance, qty=50, fill_qty=20, price=110)
        positions = portfolio_services.open_positions(self.user)
        self.assertEqual(Decimal(positions[0]["quantity"]), Decimal("40"))
        self.assertEqual(Decimal(positions[0]["average_cost"]), Decimal("105"))

    def test_partial_fill_counts_toward_open_positions(self):
        from apps.risk import services as risk_services
        from apps.risk.models import RiskConfiguration

        instance = self.make_index_instance()
        self.partial_entry(instance)
        RiskConfiguration.objects.create(user=self.user, max_open_positions=1)
        intent = services.create_intent(
            user=self.user,
            instance=instance,
            strategy_slug=instance.strategy.slug,
            instrument_id=CE,
            side="BUY",
            quantity=Decimal("10"),
            order_type="MARKET",
            intent_type="ENTRY",
            price=Decimal("110"),
            idempotency_key=f"partial-risk-{uuid4()}",
        )
        result = risk_services.evaluate_order_intent(intent, user=self.user)
        self.assertFalse(result.approved)
        self.assertEqual(result.code, risk_services.OPEN_POSITIONS_EXCEEDED)
