from __future__ import annotations

from decimal import Decimal

from apps.portfolio.tests.test_ledger import CE, PortfolioTestCase
from apps.risk import services as risk_services
from apps.risk.models import RiskConfiguration


class PortfolioApiTests(PortfolioTestCase):
    def test_portfolio_api_attribution_and_ownership(self):
        instance = self.make_index_instance()
        self.buy(instance, CE, 50, 175)
        self.sell(instance, CE, 25, 185)
        access = self.login_access("p8@example.com")
        response = self.client.get("/api/v1/portfolio/", **self.auth(access))
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data["summary"]["open_positions"], 1)
        self.assertEqual(Decimal(data["summary"]["realized_total"]), Decimal("250"))
        self.assertEqual(data["positions"][0]["strategy_slug"], "index-avg")
        self.assertEqual(data["positions"][0]["instance_name"], "Index instance")
        self.assertTrue(data["summary"]["daily_loss_enforced"])

        other = self.login_access("p8other@example.com")
        other_data = self.client.get("/api/v1/portfolio/", **self.auth(other)).json()
        self.assertEqual(other_data["positions"], [])
        self.assertEqual(other_data["closed_trades"], [])

        recon = self.client.get(
            "/api/v1/portfolio/reconciliation/", **self.auth(access)
        )
        self.assertEqual(recon.status_code, 200)
        self.assertFalse(recon.json()["ok"])
        other_recon = self.client.get(
            "/api/v1/portfolio/reconciliation/", **self.auth(other)
        )
        self.assertTrue(other_recon.json()["ok"])

    def test_paper_order_and_risk_attribution(self):
        instance = self.make_index_instance()
        self.buy(instance, CE, 50, 175)
        access = self.login_access("p8@example.com")
        orders = self.client.get("/api/v1/paper-orders/", **self.auth(access)).json()
        self.assertEqual(orders[0]["strategy_slug"], "index-avg")
        self.assertEqual(orders[0]["intent_type"], "ENTRY")
        self.assertEqual(orders[0]["instance_name"], "Index instance")

        RiskConfiguration.objects.create(user=self.user, max_order_value=Decimal("1"))
        intent = self.intent_for_risk(instance)
        result = risk_services.evaluate_order_intent(intent, user=self.user)
        self.assertFalse(result.approved)
        decisions = self.client.get("/api/v1/risk/decisions/", **self.auth(access)).json()
        self.assertEqual(decisions[0]["strategy_slug"], "index-avg")
        self.assertEqual(decisions[0]["instance_name"], "Index instance")

    def intent_for_risk(self, instance):
        from uuid import uuid4

        from apps.execution import services as execution_services

        return execution_services.create_intent(
            user=self.user,
            instance=instance,
            strategy_slug=instance.strategy.slug,
            instrument_id=CE,
            side="BUY",
            quantity=Decimal("10"),
            order_type="MARKET",
            intent_type="ENTRY",
            price=Decimal("175"),
            idempotency_key=f"risk-{uuid4()}",
        )
