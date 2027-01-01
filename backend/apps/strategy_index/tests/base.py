from __future__ import annotations

from apps.catalog.models import Strategy
from apps.core.tests.phase8_base import Phase8TestCase
from apps.instances import services as instance_services
from apps.strategy_index.config import DEFAULT_CONFIG
from apps.subscriptions import services as subscription_services
from apps.subscriptions.models import SubscriptionPlan


class IndexTestCase(Phase8TestCase):
    def setUp(self) -> None:
        super().setUp()
        self.index_strategy, _ = Strategy.objects.get_or_create(
            slug="index-avg",
            defaults={
                "name": "Index-avg (NIFTY Options)",
                "description": "Synthetic test catalogue entry.",
                "is_available": True,
            },
        )
        # Legacy adapters are test-only after the Index-ST migration. The
        # production catalogue migration marks this strategy unavailable.
        if not self.index_strategy.is_available:
            self.index_strategy.is_available = True
            self.index_strategy.save(update_fields=["is_available", "updated_at"])
        plan = SubscriptionPlan.objects.create(
            slug="index-plan",
            name="Index Plan",
            duration_days=30,
            price=0,
            is_enabled=True,
        )
        plan.strategies.add(self.index_strategy)
        subscription_services.create_subscription(user=self.user, plan=plan)

    def make_instance(self, config=None, user=None):
        merged = dict(DEFAULT_CONFIG)
        merged.update(config or {})
        return instance_services.create_instance(
            user=user or self.user,
            strategy=self.index_strategy,
            name="Index instance",
            config=merged,
        )
