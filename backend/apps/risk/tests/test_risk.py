from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace

from apps.core.tests.phase8_base import Phase8TestCase
from apps.risk import services
from apps.risk.models import RiskConfiguration, RiskDecision


class RiskServiceTests(Phase8TestCase):
    def intent(self, **over):
        base = dict(
            pk=None,
            execution_mode="PAPER",
            quantity=Decimal("10"),
            price=Decimal("100"),
            trigger_price=None,
            reference_price=None,
            instrument_type="EQUITY",
        )
        base.update(over)
        return SimpleNamespace(**base)

    def test_approved(self):
        result = services.evaluate_order_intent(self.intent(), user=self.user)
        self.assertTrue(result.approved)
        self.assertEqual(result.code, services.APPROVED)

    def test_live_execution_rejected(self):
        result = services.evaluate_order_intent(
            self.intent(execution_mode="LIVE"), user=self.user
        )
        self.assertFalse(result.approved)
        self.assertEqual(result.code, services.EXECUTION_MODE_DISABLED)

    def test_invalid_quantity_rejected(self):
        result = services.evaluate_order_intent(
            self.intent(quantity=Decimal("0")), user=self.user
        )
        self.assertFalse(result.approved)
        self.assertEqual(result.code, services.INVALID_QUANTITY)

    def test_invalid_price_rejected(self):
        result = services.evaluate_order_intent(
            self.intent(price=None, reference_price=None), user=self.user
        )
        self.assertFalse(result.approved)
        self.assertEqual(result.code, services.INVALID_PRICE)

    def test_quantity_limit(self):
        RiskConfiguration.objects.create(user=self.user, max_quantity=Decimal("5"))
        result = services.evaluate_order_intent(self.intent(), user=self.user)
        self.assertFalse(result.approved)
        self.assertEqual(result.code, services.QUANTITY_EXCEEDED)

    def test_order_value_limit(self):
        RiskConfiguration.objects.create(user=self.user, max_order_value=Decimal("500"))
        result = services.evaluate_order_intent(self.intent(), user=self.user)
        self.assertFalse(result.approved)
        self.assertEqual(result.code, services.ORDER_VALUE_EXCEEDED)

    def test_instrument_not_allowed(self):
        RiskConfiguration.objects.create(
            user=self.user, allowed_instrument_types=["OPTION"]
        )
        result = services.evaluate_order_intent(self.intent(), user=self.user)
        self.assertFalse(result.approved)
        self.assertEqual(result.code, services.INSTRUMENT_NOT_ALLOWED)

    def test_risk_disabled_fails_closed(self):
        RiskConfiguration.objects.create(user=self.user, is_enabled=False)
        result = services.evaluate_order_intent(self.intent(), user=self.user)
        self.assertFalse(result.approved)
        self.assertEqual(result.code, services.RISK_DISABLED)

    def test_open_positions_limit(self):
        RiskConfiguration.objects.create(user=self.user, max_open_positions=2)
        result = services.evaluate_order_intent(
            self.intent(), user=self.user, open_positions=2
        )
        self.assertFalse(result.approved)
        self.assertEqual(result.code, services.OPEN_POSITIONS_EXCEEDED)

    def test_rate_limit(self):
        RiskConfiguration.objects.create(user=self.user, max_orders_per_minute=5)
        result = services.evaluate_order_intent(
            self.intent(), user=self.user, orders_last_minute=5
        )
        self.assertFalse(result.approved)
        self.assertEqual(result.code, services.RATE_LIMIT_EXCEEDED)

    def test_decision_persisted(self):
        services.evaluate_order_intent(self.intent(), user=self.user)
        self.assertEqual(RiskDecision.objects.filter(user=self.user).count(), 1)

    def test_global_config_used(self):
        RiskConfiguration.objects.create(user=None, max_order_value=Decimal("500"))
        result = services.evaluate_order_intent(self.intent(), user=self.user)
        self.assertFalse(result.approved)
        self.assertEqual(result.code, services.ORDER_VALUE_EXCEEDED)

    def test_api_config_and_decisions(self):
        services.evaluate_order_intent(self.intent(), user=self.user)
        access = self.login_access("p8@example.com")
        cfg = self.client.get("/api/v1/risk/configuration/", **self.auth(access))
        self.assertEqual(cfg.status_code, 200)
        patch = self.client.patch(
            "/api/v1/risk/configuration/",
            {"max_order_value": "123456.0000"},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(patch.status_code, 200)
        decisions = self.client.get("/api/v1/risk/decisions/", **self.auth(access))
        self.assertEqual(decisions.status_code, 200)
        self.assertTrue(decisions.json())

    def test_risk_decisions_scoped(self):
        services.evaluate_order_intent(self.intent(), user=self.other)
        access = self.login_access("p8@example.com")
        data = self.client.get("/api/v1/risk/decisions/", **self.auth(access)).json()
        self.assertEqual(data, [])
