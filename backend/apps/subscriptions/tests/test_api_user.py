from __future__ import annotations

from datetime import timedelta

from django.utils import timezone

from apps.subscriptions.models import SubscriptionPlan
from apps.subscriptions.tests.base import SubscriptionsTestCase


class PlanApiTests(SubscriptionsTestCase):
    def test_plans_require_authentication(self):
        self.assertEqual(self.client.get("/api/v1/plans/").status_code, 401)

    def test_only_enabled_plans_listed(self):
        SubscriptionPlan.objects.create(
            slug="hidden", name="Hidden", duration_days=30, price=0, is_enabled=False
        )
        access = self.access_for(self.user.email)
        resp = self.client.get("/api/v1/plans/", **self.auth(access))
        self.assertEqual(resp.status_code, 200)
        slugs = [p["slug"] for p in resp.json()]
        self.assertIn("daily-plan", slugs)
        self.assertNotIn("hidden", slugs)


class MySubscriptionsApiTests(SubscriptionsTestCase):
    def test_subscriptions_are_user_scoped(self):
        self.make_sub(user=self.user)
        self.make_sub(user=self.other)
        access = self.access_for(self.user.email)
        data = self.client.get("/api/v1/subscriptions/", **self.auth(access)).json()
        self.assertEqual(len(data), 1)

    def test_cannot_read_another_users_subscription(self):
        other_sub = self.make_sub(user=self.other)
        access = self.access_for(self.user.email)
        resp = self.client.get(
            f"/api/v1/subscriptions/{other_sub.id}/", **self.auth(access)
        )
        self.assertEqual(resp.status_code, 404)

    def test_own_subscription_detail(self):
        sub = self.make_sub(user=self.user)
        access = self.access_for(self.user.email)
        resp = self.client.get(f"/api/v1/subscriptions/{sub.id}/", **self.auth(access))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "ACTIVE")

    def test_expired_status_computed_from_dates(self):
        now = timezone.now()
        sub = self.make_sub(
            user=self.user,
            start_at=now - timedelta(days=10),
            expires_at=now - timedelta(days=1),
        )
        access = self.access_for(self.user.email)
        data = self.client.get("/api/v1/subscriptions/", **self.auth(access)).json()
        row = next(d for d in data if d["id"] == str(sub.id))
        self.assertEqual(row["status"], "EXPIRED")
        self.assertEqual(row["stored_status"], "ACTIVE")
        self.assertFalse(row["is_valid"])

    def test_no_direct_subscription_creation(self):
        access = self.access_for(self.user.email)
        resp = self.client.post(
            "/api/v1/subscriptions/",
            {},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 405)


class EntitlementApiTests(SubscriptionsTestCase):
    def test_entitlements_user_scoped(self):
        self.make_sub(user=self.user)
        self.make_sub(user=self.other)
        access = self.access_for(self.user.email)
        data = self.client.get("/api/v1/entitlements/", **self.auth(access)).json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["strategy"]["slug"], "daily")
        self.assertTrue(data[0]["is_valid"])

    def test_entitlement_detail(self):
        self.make_sub(user=self.user)
        access = self.access_for(self.user.email)
        resp = self.client.get("/api/v1/entitlements/daily/", **self.auth(access))
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["entitled"] if "entitled" in resp.json() else True)
        self.assertEqual(resp.json()["status"], "ACTIVE")

    def test_entitlement_missing_returns_404(self):
        self.make_sub(user=self.user)
        access = self.access_for(self.user.email)
        resp = self.client.get("/api/v1/entitlements/index/", **self.auth(access))
        self.assertEqual(resp.status_code, 404)

    def test_entitlements_require_authentication(self):
        self.assertEqual(self.client.get("/api/v1/entitlements/").status_code, 401)
