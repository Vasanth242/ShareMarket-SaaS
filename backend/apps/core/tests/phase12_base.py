from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

from apps.catalog.models import Strategy
from apps.core.tests.phase8_base import Phase8TestCase
from apps.instances import services as instance_services
from apps.marketdata.registry import get_marketdata_registry
from apps.strategy_index.config import DEFAULT_CONFIG as INDEX_DEFAULT
from apps.strategy_index.provider import IndexFixtureMarketDataProvider
from apps.strategy_st.config import DEFAULT_CONFIG as ST_DEFAULT
from apps.strategy_st.tests.factories import ScenarioMarketDataProvider
from apps.subscriptions import services as subscription_services
from apps.subscriptions.models import SubscriptionPlan


class Phase12TestCase(Phase8TestCase):
    """Entitlements and helpers for both integrated paper strategies."""

    def setUp(self) -> None:
        super().setUp()
        self.st_strategy, _ = Strategy.objects.get_or_create(
            slug="st-daily-touch",
            defaults={
                "name": "ST Daily Touch (Reclaim/Breakout)",
                "description": "Synthetic test catalogue entry.",
                "is_available": True,
            },
        )
        self.index_strategy, _ = Strategy.objects.get_or_create(
            slug="index-avg",
            defaults={
                "name": "Index-avg (NIFTY Options)",
                "description": "Synthetic test catalogue entry.",
                "is_available": True,
            },
        )
        # Guard against catalogue state changed by an earlier test/module.
        for strategy in (self.st_strategy, self.index_strategy):
            if not strategy.is_available:
                strategy.is_available = True
                strategy.save(update_fields=["is_available", "updated_at"])
        plan = SubscriptionPlan.objects.create(
            slug="phase12-plan",
            name="Phase 12 Plan",
            duration_days=30,
            price=Decimal("0"),
            is_enabled=True,
        )
        plan.strategies.add(self.st_strategy, self.index_strategy)
        subscription_services.create_subscription(user=self.user, plan=plan)

    def make_st_instance(self, config=None):
        merged = dict(ST_DEFAULT)
        merged.update(config or {})
        return instance_services.create_instance(
            user=self.user,
            strategy=self.st_strategy,
            name="ST instance",
            config=merged,
        )

    def make_index_instance(self, config=None):
        merged = dict(INDEX_DEFAULT)
        merged.update(config or {})
        return instance_services.create_instance(
            user=self.user,
            strategy=self.index_strategy,
            name="Index instance",
            config=merged,
        )

    def register_st_provider(self, candles, overrides=None):
        provider_id = f"st-scenario-{uuid4().hex[:8]}"
        provider = ScenarioMarketDataProvider(candles, provider_id=provider_id)
        get_marketdata_registry().register(provider)
        config = dict(overrides or {})
        config["marketdata_provider"] = provider_id
        return provider, config

    def register_index_provider(self, provider=None):
        provider = provider or IndexFixtureMarketDataProvider(
            provider_id=f"index-{uuid4().hex[:8]}"
        )
        get_marketdata_registry().register(provider)
        return provider
