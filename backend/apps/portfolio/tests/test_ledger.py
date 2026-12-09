from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

from apps.core.tests.phase12_base import Phase12TestCase
from apps.execution import services
from apps.portfolio import services as portfolio_services

EQ = "NSE:DEMO-EQ"
CE = "NFO:NIFTY24DEC24050CE"


class PortfolioTestCase(Phase12TestCase):
    def fill(self, *, instance, instrument, side, qty, price, intent_type, slug):
        intent = services.create_intent(
            user=self.user,
            instance=instance,
            strategy_slug=slug,
            instrument_id=instrument,
            side=side,
            quantity=Decimal(str(qty)),
            order_type="MARKET",
            intent_type=intent_type,
            price=Decimal(str(price)),
            idempotency_key=f"pf-{uuid4()}",
        )
        return services.execute_intent(intent, fill_price=Decimal(str(price)))

    def buy(self, instance, instrument, qty, price, *, slug=None):
        return self.fill(
            instance=instance,
            instrument=instrument,
            side="BUY",
            qty=qty,
            price=price,
            intent_type="ENTRY",
            slug=slug or instance.strategy.slug,
        )

    def sell(self, instance, instrument, qty, price, *, slug=None):
        return self.fill(
            instance=instance,
            instrument=instrument,
            side="SELL",
            qty=qty,
            price=price,
            intent_type="EXIT",
            slug=slug or instance.strategy.slug,
        )


class LedgerTests(PortfolioTestCase):
    def test_st_partial_and_final_exit_cycle(self):
        instance = self.make_st_instance()
        self.buy(instance, EQ, 100, 100)
        self.sell(instance, EQ, 50, 110)
        open_positions = portfolio_services.open_positions(self.user)
        self.assertEqual(len(open_positions), 1)
        self.assertEqual(Decimal(open_positions[0]["quantity"]), Decimal("50"))
        self.assertEqual(Decimal(open_positions[0]["average_cost"]), Decimal("100"))
        self.assertEqual(
            Decimal(open_positions[0]["cost_basis"]), Decimal("5000")
        )

        self.sell(instance, EQ, 50, 90)
        self.assertEqual(portfolio_services.open_positions(self.user), [])
        closed = portfolio_services.closed_trades(self.user)
        self.assertEqual(len(closed), 1)
        self.assertEqual(closed[0]["strategy_slug"], "st-daily-touch")
        self.assertEqual(closed[0]["instance_name"], "ST instance")
        self.assertEqual(Decimal(closed[0]["quantity"]), Decimal("100"))
        self.assertEqual(Decimal(closed[0]["realized_pnl"]), Decimal("0"))
        summary = portfolio_services.summary(self.user)
        self.assertEqual(Decimal(summary["realized_total"]), Decimal("0"))

    def test_index_full_exit_realized_pnl_and_attribution(self):
        instance = self.make_index_instance()
        self.buy(instance, CE, 50, 175)
        self.sell(instance, CE, 50, 185)
        closed = portfolio_services.closed_trades(self.user)
        self.assertEqual(len(closed), 1)
        self.assertEqual(closed[0]["strategy_slug"], "index-avg")
        self.assertEqual(closed[0]["instance_id"], str(instance.pk))
        self.assertEqual(Decimal(closed[0]["realized_pnl"]), Decimal("500"))
        summary = portfolio_services.summary(self.user)
        self.assertEqual(Decimal(summary["realized_total"]), Decimal("500"))
        self.assertTrue(summary["daily_loss_enforced"])

    def test_reopen_starts_new_cycle(self):
        instance = self.make_index_instance()
        self.buy(instance, CE, 50, 175)
        self.sell(instance, CE, 50, 185)
        self.buy(instance, CE, 25, 180)
        self.assertEqual(len(portfolio_services.closed_trades(self.user)), 1)
        open_positions = portfolio_services.open_positions(self.user)
        self.assertEqual(len(open_positions), 1)
        self.assertEqual(Decimal(open_positions[0]["quantity"]), Decimal("25"))
        self.assertEqual(Decimal(open_positions[0]["average_cost"]), Decimal("180"))

    def test_open_position_mark_and_unrealized(self):
        instance = self.make_index_instance()
        self.buy(instance, CE, 50, 170)
        positions = portfolio_services.open_positions(self.user)
        self.assertEqual(len(positions), 1)
        self.assertTrue(positions[0]["priced"])
        self.assertEqual(Decimal(positions[0]["mark_price"]), Decimal("175"))
        self.assertEqual(
            Decimal(positions[0]["unrealized_pnl"]), Decimal("250")
        )

    def test_cross_user_isolation(self):
        instance = self.make_index_instance()
        self.buy(instance, CE, 50, 175)
        self.assertEqual(portfolio_services.open_positions(self.other), [])
        self.assertEqual(portfolio_services.summary(self.other)["open_positions"], 0)
