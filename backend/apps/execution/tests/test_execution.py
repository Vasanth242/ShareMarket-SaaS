from __future__ import annotations

from decimal import Decimal

from apps.core.tests.phase8_base import Phase8TestCase
from apps.execution import services
from apps.execution.models import OrderIntent, PaperOrder
from apps.execution.services import ExecutionError
from apps.risk.models import RiskConfiguration


class ExecutionServiceTests(Phase8TestCase):
    _counter = 0

    def make_intent(self, user=None, **over):
        ExecutionServiceTests._counter += 1
        params = dict(
            user=user or self.user,
            instance=None,
            strategy_slug="demo-momentum",
            instrument_id="NSE:DEMO-EQ",
            side="BUY",
            quantity=Decimal("10"),
            order_type="MARKET",
            intent_type="ENTRY",
            price=None,
            trigger_price=None,
            execution_mode="PAPER",
            idempotency_key=f"k-{ExecutionServiceTests._counter}",
        )
        params.update(over)
        return services.create_intent(**params)

    def test_create_valid_intent(self):
        intent = self.make_intent()
        self.assertEqual(intent.status, OrderIntent.Status.VALIDATED)
        self.assertEqual(intent.instrument_type, "EQUITY")

    def test_live_intent_rejected(self):
        with self.assertRaises(ExecutionError) as ctx:
            self.make_intent(execution_mode="LIVE")
        self.assertEqual(ctx.exception.code, services.LIVE_DISABLED)
        self.assertEqual(OrderIntent.objects.count(), 0)

    def test_idempotent_create(self):
        a = self.make_intent(idempotency_key="same-key")
        b = self.make_intent(idempotency_key="same-key")
        self.assertEqual(a.pk, b.pk)
        self.assertEqual(OrderIntent.objects.count(), 1)

    def test_execute_immediate_full(self):
        intent = self.make_intent()
        order = services.execute_intent(intent)
        self.assertEqual(order.status, PaperOrder.Status.FILLED)
        self.assertEqual(order.filled_quantity, Decimal("10"))
        self.assertEqual(order.mode, "PAPER")
        intent.refresh_from_db()
        self.assertEqual(intent.status, OrderIntent.Status.EXECUTED)
        statuses = list(order.events.values_list("status", flat=True))
        self.assertIn("SUBMITTED", statuses)
        self.assertIn("FILLED", statuses)

    def test_execute_idempotent_returns_same_order(self):
        intent = self.make_intent()
        first = services.execute_intent(intent)
        second = services.execute_intent(intent)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(PaperOrder.objects.count(), 1)

    def test_entitlement_required(self):
        intent = self.make_intent(user=self.other)
        with self.assertRaises(ExecutionError) as ctx:
            services.execute_intent(intent)
        self.assertEqual(ctx.exception.code, services.ENTITLEMENT_REQUIRED)
        self.assertEqual(PaperOrder.objects.count(), 0)

    def test_risk_rejection(self):
        RiskConfiguration.objects.create(user=self.user, max_order_value=Decimal("100"))
        intent = self.make_intent()
        with self.assertRaises(ExecutionError) as ctx:
            services.execute_intent(intent)
        self.assertEqual(ctx.exception.code, "ORDER_VALUE_EXCEEDED")
        intent.refresh_from_db()
        self.assertEqual(intent.status, OrderIntent.Status.RISK_REJECTED)
        self.assertEqual(PaperOrder.objects.count(), 0)

    def test_limit_without_price_rejected(self):
        intent = self.make_intent(order_type="LIMIT", price=None)
        self.assertEqual(intent.status, OrderIntent.Status.REJECTED)
        with self.assertRaises(ExecutionError) as ctx:
            services.execute_intent(intent)
        self.assertEqual(ctx.exception.code, services.INTENT_INVALID)

    def test_partial_fill(self):
        intent = self.make_intent()
        order = services.execute_intent(
            intent, fill_model="partial", fill_quantity=Decimal("4")
        )
        self.assertEqual(order.status, PaperOrder.Status.PARTIALLY_FILLED)
        self.assertEqual(order.filled_quantity, Decimal("4"))

    def test_invalid_partial_fill_rolls_back(self):
        intent = self.make_intent()
        with self.assertRaises(ExecutionError):
            services.execute_intent(
                intent, fill_model="partial", fill_quantity=Decimal("10")
            )
        self.assertEqual(PaperOrder.objects.count(), 0)

    def test_no_fill_leaves_open(self):
        intent = self.make_intent()
        order = services.execute_intent(intent, fill_model="no_fill")
        self.assertEqual(order.status, PaperOrder.Status.OPEN)
        self.assertEqual(order.filled_quantity, Decimal("0"))


class ExecutionApiTests(Phase8TestCase):
    def _create_intent(self, access, **over):
        payload = {
            "strategy_slug": "demo-momentum",
            "instrument_id": "NSE:DEMO-EQ",
            "side": "BUY",
            "quantity": "10.0000",
            "order_type": "MARKET",
            "intent_type": "ENTRY",
            "idempotency_key": "api-key-1",
        }
        payload.update(over)
        return self.client.post(
            "/api/v1/order-intents/",
            payload,
            content_type="application/json",
            **self.auth(access),
        )

    def test_requires_auth(self):
        self.assertEqual(self.client.get("/api/v1/order-intents/").status_code, 401)

    def test_create_execute_and_list(self):
        access = self.login_access("p8@example.com")
        created = self._create_intent(access)
        self.assertEqual(created.status_code, 201)
        iid = created.json()["id"]
        executed = self.client.post(
            f"/api/v1/order-intents/{iid}/execute/",
            {},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(executed.status_code, 200)
        order = executed.json()["order"]
        self.assertEqual(order["status"], "FILLED")
        self.assertEqual(order["mode"], "PAPER")
        listed = self.client.get("/api/v1/paper-orders/", **self.auth(access))
        self.assertEqual(len(listed.json()), 1)
        detail = self.client.get(
            f"/api/v1/paper-orders/{order['id']}/", **self.auth(access)
        )
        self.assertEqual(detail.status_code, 200)

    def test_live_intent_rejected_by_api(self):
        access = self.login_access("p8@example.com")
        resp = self._create_intent(access, execution_mode="LIVE")
        self.assertEqual(resp.status_code, 400)

    def test_idor_intent(self):
        access_other = self.login_access("p8other@example.com")
        other_intent = self._create_intent(access_other, idempotency_key="other-1")
        self.assertEqual(other_intent.status_code, 201)
        access = self.login_access("p8@example.com")
        resp = self.client.get(
            f"/api/v1/order-intents/{other_intent.json()['id']}/", **self.auth(access)
        )
        self.assertEqual(resp.status_code, 404)

    def test_execute_returns_risk_error(self):
        RiskConfiguration.objects.create(user=self.user, max_order_value=Decimal("1"))
        access = self.login_access("p8@example.com")
        iid = self._create_intent(access, idempotency_key="risk-1").json()["id"]
        resp = self.client.post(
            f"/api/v1/order-intents/{iid}/execute/",
            {},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["error"]["details"]["code"], "ORDER_VALUE_EXCEEDED")
