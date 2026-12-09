from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

from apps.audit.models import AuditRecord
from apps.execution import services as execution_services
from apps.execution.models import PaperOrder
from apps.instances import services as instance_services
from apps.instances.services import InstanceError
from apps.marketdata.registry import get_marketdata_registry
from apps.notifications.models import NotificationEvent
from apps.plugins.registry import get_registry
from apps.catalog.models import Strategy
from apps.risk import services as risk_services
from apps.risk.models import RiskConfiguration
from apps.strategy_index.config import DEFAULT_CONFIG
from apps.strategy_index.engine import IndexAvgEngine, StrategyError, _new_state, run_batch
from apps.strategy_index.provider import CE_ID, PE_ID, IndexFixtureMarketDataProvider
from apps.strategy_index.tests.base import IndexTestCase
from apps.strategy_index.tests.factories import at, ce


class ValidationTests(IndexTestCase):
    def running(self, config=None):
        instance = self.make_instance(config)
        instance_services.start_instance(instance)
        return instance

    def register_provider(self, provider):
        get_marketdata_registry().register(provider)
        return provider

    def test_multi_instance_isolation(self):
        provider = IndexFixtureMarketDataProvider()
        i1 = self.make_instance()
        i2 = self.make_instance()
        e1 = IndexAvgEngine(
            instance=i1, provider=provider, state=_new_state(), config=i1.config
        )
        e2 = IndexAvgEngine(
            instance=i2, provider=provider, state=_new_state(), config=i2.config
        )
        events = [ce(at(9, 16, 5), "171", ask="175")]
        e1.run(events, clock=at(9, 16, 10))
        e2.run(events, clock=at(9, 16, 10))
        orders = PaperOrder.objects.filter(user=self.user)
        self.assertEqual(orders.count(), 2)
        self.assertEqual({o.instance_id for o in orders}, {i1.pk, i2.pk})
        self.assertIsNotNone(e1.state["active_position"])
        self.assertIsNotNone(e2.state["active_position"])
        self.assertNotEqual(
            e1.state["active_position"]["entry_order_id"],
            e2.state["active_position"]["entry_order_id"],
        )

    def test_plugin_registered_and_catalogue_seeded(self):
        record = get_registry().get("index-avg")
        self.assertEqual(record.metadata.strategy_slug, "index-avg")
        self.assertEqual(record.metadata.plugin_version, "1.0.0")
        self.assertEqual(record.state.value, "READY")
        self.assertTrue(Strategy.objects.filter(slug="index-avg").exists())
        instance = self.make_instance()
        self.assertEqual(instance.plugin_id, "index-avg")

    def test_configuration_validation(self):
        plugin = get_registry().get("index-avg").plugin
        self.assertEqual(plugin.validate_config(dict(DEFAULT_CONFIG)), [])
        self.assertTrue(plugin.validate_config({**DEFAULT_CONFIG, "strike_step": 0}))
        self.assertTrue(plugin.validate_config({**DEFAULT_CONFIG, "unknown": 1}))
        self.assertTrue(
            plugin.validate_config({**DEFAULT_CONFIG, "initial_sl_points": -1})
        )
        self.assertTrue(
            plugin.validate_config({**DEFAULT_CONFIG, "entry_start_time": "9:16"})
        )
        with self.assertRaises(InstanceError):
            self.make_instance({"strike_step": 0})

    def test_missing_provider_marks_instance_failed(self):
        instance = self.running({"marketdata_provider": "does-not-exist"})
        with self.assertRaises(StrategyError):
            run_batch(instance, [ce(at(9, 16, 5), "171", ask="175")], clock=at(9, 16, 10))
        instance.refresh_from_db()
        self.assertEqual(instance.health, "FAIL")

    def test_day_skip_marks_degraded(self):
        provider_id = f"index-{uuid4().hex[:8]}"
        base = IndexFixtureMarketDataProvider(provider_id=provider_id)
        base.set_daily_candles(
            [c for c in base._daily if c.instrument_id != PE_ID]
        )
        self.register_provider(base)
        instance = self.running({"marketdata_provider": provider_id})
        run_batch(
            instance, [ce(at(9, 16, 5), "171", ask="175")], clock=at(9, 16, 10)
        )
        instance.refresh_from_db()
        self.assertEqual(instance.health, "DEGRADED")
        state = instance_services.get_state(instance, "index", "engine").value
        self.assertFalse(state["prepared"])
        self.assertTrue(state["prepare_error"])

    def test_reconciliation_state_matches_orders(self):
        instance = self.running()
        run_batch(
            instance,
            [
                ce(at(9, 16, 5), "171", ask="175", sequence=1),
                ce(at(9, 20, 0), "200", sequence=2),
                ce(at(9, 30, 0), "170", sequence=3),
            ],
            clock=at(9, 30, 1),
        )
        state = instance_services.get_state(instance, "index", "engine").value
        orders = PaperOrder.objects.filter(user=self.user).order_by("created_at")
        self.assertEqual(orders.count(), 2)
        entry = orders.first()
        exit_order = orders.last()
        self.assertEqual(entry.status, PaperOrder.Status.FILLED)
        self.assertEqual(entry.quantity, Decimal("50"))
        self.assertEqual(exit_order.status, PaperOrder.Status.FILLED)
        self.assertEqual(state["completed"][-1]["entry_order_id"], str(entry.pk))
        self.assertEqual(state["completed"][-1]["exit_order_id"], str(exit_order.pk))
        self.assertEqual(Decimal(state["completed"][-1]["exit_price"]), exit_order.price)
        self.assertTrue(AuditRecord.objects.filter(event="index.ready").exists())
        self.assertTrue(AuditRecord.objects.filter(event="index.entry").exists())
        self.assertTrue(AuditRecord.objects.filter(event="index.exit").exists())
        self.assertTrue(NotificationEvent.objects.filter(event_type="index.ready").exists())
        self.assertTrue(NotificationEvent.objects.filter(event_type="index.entry").exists())

    def test_risk_exit_exemption(self):
        RiskConfiguration.objects.create(
            user=self.user, max_order_value=Decimal("1"), is_enabled=False
        )
        base = dict(
            pk=None,
            execution_mode="PAPER",
            quantity=Decimal("50"),
            price=Decimal("175"),
            trigger_price=None,
            reference_price=None,
            instrument_type="OPTION",
        )
        entry = risk_services.evaluate_order_intent(
            SimpleNamespace(**base, intent_type="ENTRY"), user=self.user
        )
        self.assertFalse(entry.approved)
        stop = risk_services.evaluate_order_intent(
            SimpleNamespace(**base, intent_type="STOP_LOSS"), user=self.user
        )
        self.assertTrue(stop.approved)
        self.assertTrue(stop.snapshot.get("exit_exempt"))

    def test_entitlement_exit_exemption(self):
        entry = execution_services.create_intent(
            user=self.other,
            instance=None,
            strategy_slug="index-avg",
            instrument_id=CE_ID,
            side="BUY",
            quantity=Decimal("50"),
            order_type="LIMIT",
            intent_type="ENTRY",
            price=Decimal("175"),
            idempotency_key=f"ent-{uuid4()}",
        )
        with self.assertRaises(execution_services.ExecutionError) as ctx:
            execution_services.execute_intent(entry)
        self.assertEqual(ctx.exception.code, execution_services.ENTITLEMENT_REQUIRED)
        self.assertFalse(PaperOrder.objects.filter(user=self.other).exists())

        exit_intent = execution_services.create_intent(
            user=self.other,
            instance=None,
            strategy_slug="index-avg",
            instrument_id=CE_ID,
            side="SELL",
            quantity=Decimal("50"),
            order_type="MARKET",
            intent_type="EXIT",
            price=Decimal("175"),
            idempotency_key=f"exit-{uuid4()}",
        )
        order = execution_services.execute_intent(exit_intent)
        self.assertEqual(order.status, PaperOrder.Status.FILLED)
        self.assertTrue(PaperOrder.objects.filter(user=self.other).exists())
