"""Shared Phase 8 test fixtures (entitlement + demo plugin catalogue)."""
from __future__ import annotations

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase

from apps.accounts.tests.base import seed_rbac
from apps.catalog.models import Strategy
from apps.permissions.services import assign_role
from apps.subscriptions import services as subscription_services
from apps.subscriptions.models import SubscriptionPlan

User = get_user_model()


class Phase8TestCase(TestCase):
    PASSWORD = "StrongPassw0rd!123"

    def setUp(self) -> None:
        cache.clear()
        seed_rbac()
        self.user = self.create_user("p8@example.com")
        self.other = self.create_user("p8other@example.com")
        self.admin = self.create_user("p8admin@example.com")
        assign_role(self.admin, "platform_admin")

        self.strategy = Strategy.objects.create(
            slug="demo-momentum", name="Demo Momentum (dummy)", is_available=True
        )
        plan = SubscriptionPlan.objects.create(
            slug="demo-plan",
            name="Demo Plan",
            duration_days=30,
            price=Decimal("0"),
            is_enabled=True,
        )
        plan.strategies.add(self.strategy)
        self.subscription = subscription_services.create_subscription(
            user=self.user, plan=plan
        )

    def create_user(self, email: str, *, is_superuser: bool = False):
        if is_superuser:
            user = User.objects.create_superuser(
                username=email, email=email, password=self.PASSWORD
            )
        else:
            user = User.objects.create_user(
                username=email, email=email, password=self.PASSWORD
            )
        assign_role(user, "user")
        return user

    def login_access(self, email: str) -> str:
        resp = self.client.post(
            "/api/v1/auth/login/",
            {"email": email, "password": self.PASSWORD},
            content_type="application/json",
        )
        assert resp.status_code == 200, resp.content
        return resp.json()["access"]

    def auth(self, access: str) -> dict:
        return {"HTTP_AUTHORIZATION": f"Bearer {access}"}
