"""Shared fixtures for subscription/entitlement tests."""
from __future__ import annotations

from decimal import Decimal

from apps.accounts.tests.base import AuthTestCase
from apps.catalog.models import Strategy
from apps.permissions.services import assign_role
from apps.subscriptions import services
from apps.subscriptions.models import SubscriptionPlan


class SubscriptionsTestCase(AuthTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.strategy = Strategy.objects.create(slug="daily", name="Daily Momentum")
        self.strategy2 = Strategy.objects.create(slug="index", name="Index Options")
        self.plan = SubscriptionPlan.objects.create(
            slug="daily-plan",
            name="Daily Plan",
            duration_days=30,
            price=Decimal("499.00"),
            currency="INR",
            is_enabled=True,
        )
        self.plan.strategies.add(self.strategy)
        self.user = self.create_user("trader@example.com")
        self.other = self.create_user("other@example.com")
        self.admin = self.create_user("padmin@example.com")
        assign_role(self.admin, "platform_admin")

    def make_sub(self, user=None, plan=None, **kwargs):
        return services.create_subscription(
            user=user or self.user, plan=plan or self.plan, **kwargs
        )
