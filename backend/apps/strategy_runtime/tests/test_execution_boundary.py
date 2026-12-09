from __future__ import annotations

import inspect
from decimal import Decimal
from uuid import uuid4

from apps.core.tests.phase12_base import Phase12TestCase
from apps.execution import services as execution_services
from apps.execution.models import OrderIntent
from apps.execution.router import ExecutionModeRouter
from apps.plugins.runtime import StrategyRuntimeError
from apps.strategy_index.plugin import IndexAvgPlugin
from apps.strategy_index.provider import CE_ID
from apps.strategy_st import engine as st_engine
from apps.strategy_index import engine as index_engine
from apps.strategy_st.plugin import StDailyTouchPlugin


class RuntimeBoundaryTests(Phase12TestCase):
    def test_plugins_expose_runtimes(self):
        self.assertIsNotNone(StDailyTouchPlugin().runtime)
        self.assertIsNotNone(IndexAvgPlugin().runtime)

    def test_runtime_rejects_unknown_action(self):
        with self.assertRaises(StrategyRuntimeError):
            StDailyTouchPlugin().runtime.run(None, {"action": "unknown"})
        with self.assertRaises(StrategyRuntimeError):
            IndexAvgPlugin().runtime.run(None, {"action": "unknown"})

    def test_execution_router_paper_and_live(self):
        router = ExecutionModeRouter()
        adapter = router.select("PAPER", paper_executor=lambda intent, **kw: "paper-ok")
        self.assertEqual(adapter.execute(None), "paper-ok")
        live = router.select("LIVE", paper_executor=lambda *a, **k: None)
        with self.assertRaises(execution_services.ExecutionError) as ctx:
            live.execute(None)
        self.assertEqual(ctx.exception.code, execution_services.LIVE_DISABLED)

    def test_live_intent_is_rejected_by_router(self):
        instance = self.make_index_instance()
        intent = OrderIntent.objects.create(
            user=self.user,
            instance=instance,
            strategy_slug="index-avg",
            instrument_id=CE_ID,
            instrument_type="OPTION",
            side="BUY",
            quantity=Decimal("50"),
            order_type="MARKET",
            intent_type="ENTRY",
            execution_mode=OrderIntent.ExecutionMode.LIVE,
            idempotency_key=f"live-{uuid4()}",
            status=OrderIntent.Status.VALIDATED,
        )
        with self.assertRaises(execution_services.ExecutionError) as ctx:
            execution_services.execute_intent(intent)
        self.assertEqual(ctx.exception.code, execution_services.LIVE_DISABLED)

    def test_engines_use_instance_execution_mode(self):
        for module in (st_engine, index_engine):
            source = inspect.getsource(module)
            self.assertNotIn('execution_mode="PAPER"', source)
            self.assertIn("execution_mode=self.instance.execution_mode", source)
