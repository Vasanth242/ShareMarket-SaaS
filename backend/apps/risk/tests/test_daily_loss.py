from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

from apps.core.tests.phase12_base import Phase12TestCase
from apps.execution import services as execution_services
from apps.marketdata.contracts import Quote
from apps.marketdata.registry import get_marketdata_registry
from apps.risk import daily_loss
from apps.risk.models import DailyRiskSnapshot, RiskConfiguration
from apps.risk import services as risk_services
from apps.strategy_index.provider import (
    CE_ID,
    FIXED_QUOTE_TS,
    IndexFixtureMarketDataProvider,
)

EQ = "NSE:DEMO-EQ"


class DailyLossTests(Phase12TestCase):
    def fill(self, instance, instrument, side, qty, price, intent_type="ENTRY"):
        intent = execution_services.create_intent(
            user=self.user,
            instance=instance,
            strategy_slug=instance.strategy.slug,
            instrument_id=instrument,
            side=side,
            quantity=Decimal(str(qty)),
            order_type="MARKET",
            intent_type=intent_type,
            price=Decimal(str(price)),
            idempotency_key=f"dl-{uuid4()}",
        )
        return execution_services.execute_intent(
            intent, fill_price=Decimal(str(price))
        )

    def buy(self, instance, instrument, qty, price):
        return self.fill(instance, instrument, "BUY", qty, price)

    def sell(self, instance, instrument, qty, price):
        return self.fill(instance, instrument, "SELL", qty, price, "EXIT")

    def entry_intent(self, instance, instrument="NSE:DEMO-EQ", qty=10, price=100):
        return execution_services.create_intent(
            user=self.user,
            instance=instance,
            strategy_slug=instance.strategy.slug,
            instrument_id=instrument,
            side="BUY",
            quantity=Decimal(str(qty)),
            order_type="MARKET",
            intent_type="ENTRY",
            price=Decimal(str(price)),
            idempotency_key=f"dl-entry-{uuid4()}",
        )

    def test_baseline_is_persisted_and_reused(self):
        first = daily_loss.ensure_daily_snapshot(self.user)
        second = daily_loss.ensure_daily_snapshot(self.user)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(DailyRiskSnapshot.objects.filter(user=self.user).count(), 1)

    def test_realized_loss_breaches_and_blocks_entry(self):
        instance = self.make_st_instance()
        daily_loss.ensure_daily_snapshot(self.user)
        RiskConfiguration.objects.create(user=self.user, max_daily_loss=Decimal("100"))
        self.buy(instance, EQ, 50, 100)
        self.sell(instance, EQ, 50, 98)
        status = daily_loss.daily_loss_status(self.user)
        self.assertEqual(status["status"], "BREACHED")
        self.assertEqual(Decimal(status["daily_pnl"]), Decimal("-100"))

        result = risk_services.evaluate_order_intent(
            self.entry_intent(instance), user=self.user
        )
        self.assertFalse(result.approved)
        self.assertEqual(result.code, risk_services.DAILY_LOSS_EXCEEDED)

    def test_loss_below_limit_is_allowed(self):
        instance = self.make_st_instance()
        daily_loss.ensure_daily_snapshot(self.user)
        RiskConfiguration.objects.create(user=self.user, max_daily_loss=Decimal("100"))
        self.buy(instance, EQ, 50, 100)
        self.sell(instance, EQ, 50, 98.01)
        status = daily_loss.daily_loss_status(self.user)
        self.assertEqual(status["status"], "OK")

    def test_unrealized_mark_loss_breaches(self):
        provider = IndexFixtureMarketDataProvider(
            provider_id=f"dl-mark-{uuid4().hex[:8]}"
        )
        get_marketdata_registry().register(provider)
        instance = self.make_index_instance(
            {"marketdata_provider": provider.provider_id}
        )
        provider.set_quotes(
            {
                CE_ID: Quote(
                    instrument_id=CE_ID,
                    timestamp=FIXED_QUOTE_TS,
                    last_price=Decimal("170"),
                    best_bid=Decimal("169.95"),
                    best_ask=Decimal("170.05"),
                    is_synthetic=True,
                )
            }
        )
        daily_loss.ensure_daily_snapshot(self.user)
        RiskConfiguration.objects.create(user=self.user, max_daily_loss=Decimal("100"))
        self.buy(instance, CE_ID, 50, 170)
        provider.set_quotes(
            {
                CE_ID: Quote(
                    instrument_id=CE_ID,
                    timestamp=FIXED_QUOTE_TS,
                    last_price=Decimal("168"),
                    best_bid=Decimal("167.95"),
                    best_ask=Decimal("168.05"),
                    is_synthetic=True,
                )
            }
        )
        status = daily_loss.daily_loss_status(self.user)
        self.assertEqual(status["status"], "BREACHED")
        self.assertEqual(Decimal(status["daily_pnl"]), Decimal("-100"))

    def test_missing_mark_fails_closed_for_entries(self):
        provider = IndexFixtureMarketDataProvider(
            provider_id=f"dl-nomark-{uuid4().hex[:8]}"
        )
        get_marketdata_registry().register(provider)
        instance = self.make_index_instance(
            {"marketdata_provider": provider.provider_id}
        )
        daily_loss.ensure_daily_snapshot(self.user)
        self.buy(instance, CE_ID, 50, 175)
        provider.set_quotes(
            {
                CE_ID: Quote(
                    instrument_id=CE_ID,
                    timestamp=FIXED_QUOTE_TS,
                    last_price=Decimal("0"),
                    best_bid=Decimal("0"),
                    best_ask=Decimal("0"),
                    is_synthetic=True,
                )
            }
        )
        status = daily_loss.daily_loss_status(self.user)
        self.assertEqual(status["status"], "UNAVAILABLE")
        result = risk_services.evaluate_order_intent(
            self.entry_intent(instance, instrument=CE_ID, qty=10, price=175),
            user=self.user,
        )
        self.assertFalse(result.approved)
        self.assertEqual(result.code, risk_services.DAILY_LOSS_UNAVAILABLE)

    def test_day_rollover_creates_new_baseline(self):
        day = date(2026, 11, 28)
        daily_loss.ensure_daily_snapshot(self.user, day)
        next_day = daily_loss.ensure_daily_snapshot(self.user, day + timedelta(days=1))
        self.assertEqual(
            DailyRiskSnapshot.objects.filter(user=self.user, trade_date=day).count(), 1
        )
        self.assertEqual(next_day.trade_date, day + timedelta(days=1))

    def test_exit_is_exempt_when_daily_loss_breached(self):
        instance = self.make_st_instance()
        daily_loss.ensure_daily_snapshot(self.user)
        RiskConfiguration.objects.create(user=self.user, max_daily_loss=Decimal("1"))
        self.buy(instance, EQ, 50, 100)
        self.sell(instance, EQ, 50, 90)
        intent = execution_services.create_intent(
            user=self.user,
            instance=instance,
            strategy_slug=instance.strategy.slug,
            instrument_id=EQ,
            side="SELL",
            quantity=Decimal("10"),
            order_type="MARKET",
            intent_type="STOP_LOSS",
            price=Decimal("100"),
            idempotency_key=f"dl-exit-{uuid4()}",
        )
        result = risk_services.evaluate_order_intent(intent, user=self.user)
        self.assertTrue(result.approved)
        self.assertTrue(result.snapshot["exit_exempt"])

    def test_disabled_limit(self):
        instance = self.make_st_instance()
        daily_loss.ensure_daily_snapshot(self.user)
        RiskConfiguration.objects.create(user=self.user, max_daily_loss=Decimal("0"))
        self.buy(instance, EQ, 50, 100)
        self.sell(instance, EQ, 50, 90)
        status = daily_loss.daily_loss_status(self.user)
        self.assertEqual(status["status"], "DISABLED")

    def test_daily_loss_api(self):
        access = self.login_access("p8@example.com")
        before = self.client.get("/api/v1/risk/daily-loss/", **self.auth(access))
        self.assertEqual(before.status_code, 200)
        self.assertEqual(before.json()["status"], "NOT_INITIALIZED")
        daily_loss.ensure_daily_snapshot(self.user)
        after = self.client.get("/api/v1/risk/daily-loss/", **self.auth(access))
        self.assertEqual(after.status_code, 200)
        self.assertIn(after.json()["status"], {"OK", "DISABLED"})
