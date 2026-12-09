from __future__ import annotations

from uuid import uuid4

from decimal import Decimal

from apps.catalog.models import Strategy
from apps.core.tests.phase8_base import Phase8TestCase
from apps.instances import services as instance_services
from apps.marketdata.registry import get_marketdata_registry
from apps.strategy_st.config import DEFAULT_CONFIG
from apps.strategy_st.tests.factories import ScenarioMarketDataProvider
from apps.subscriptions import services as subscription_services
from apps.subscriptions.models import SubscriptionPlan


class StStrategyTestCase(Phase8TestCase):
    def setUp(self) -> None:
        super().setUp()
        self.st_strategy = Strategy.objects.get(slug="st-daily-touch")
        plan = SubscriptionPlan.objects.create(
            slug="st-plan",
            name="ST Plan",
            duration_days=30,
            price=Decimal("0"),
            is_enabled=True,
        )
        plan.strategies.add(self.st_strategy)
        subscription_services.create_subscription(user=self.user, plan=plan)

    def make_instance(self, config=None, user=None):
        merged = dict(DEFAULT_CONFIG)
        merged.update(config or {})
        return instance_services.create_instance(
            user=user or self.user,
            strategy=self.st_strategy,
            name="ST instance",
            config=merged,
        )

    def register_scenario(self, candles, overrides=None):
        provider_id = f"scenario-{uuid4().hex[:8]}"
        provider = ScenarioMarketDataProvider(candles, provider_id=provider_id)
        get_marketdata_registry().register(provider)
        config = dict(overrides or {})
        config["marketdata_provider"] = provider_id
        return provider, config
