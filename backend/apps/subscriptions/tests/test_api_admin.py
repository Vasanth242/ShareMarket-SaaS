from __future__ import annotations

from datetime import timedelta

from django.utils import timezone

from apps.subscriptions.models import SubscriptionPlan
from apps.subscriptions.tests.base import SubscriptionsTestCase

PLANS_URL = "/api/v1/admin/plans/"
SUBS_URL = "/api/v1/admin/subscriptions/"


class AdminPlanApiTests(SubscriptionsTestCase):
    def test_normal_user_cannot_list_or_create_plans(self):
        access = self.access_for(self.user.email)
        self.assertEqual(self.client.get(PLANS_URL, **self.auth(access)).status_code, 403)
        resp = self.client.post(
            PLANS_URL,
            {"slug": "x", "name": "X", "duration_days": 30, "price": "10.00"},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 403)

    def test_admin_can_create_plan(self):
        access = self.access_for(self.admin.email)
        resp = self.client.post(
            PLANS_URL,
            {
                "slug": "bundle",
                "name": "Bundle",
                "duration_days": 30,
                "price": "999.00",
                "currency": "INR",
                "is_enabled": True,
                "strategies": ["daily", "index"],
            },
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 201)
        slugs = {s["slug"] for s in resp.json()["strategies"]}
        self.assertEqual(slugs, {"daily", "index"})

    def test_admin_can_change_price(self):
        access = self.access_for(self.admin.email)
        resp = self.client.patch(
            f"{PLANS_URL}{self.plan.id}/",
            {"price": "1234.00"},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["price"], "1234.00")

    def test_normal_user_cannot_change_price(self):
        access = self.access_for(self.user.email)
        resp = self.client.patch(
            f"{PLANS_URL}{self.plan.id}/",
            {"price": "1.00"},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 403)


class AdminSubscriptionApiTests(SubscriptionsTestCase):
    def _assign(self, access, user, plan, **extra):
        payload = {"user_id": user.pk, "plan_id": str(plan.id), **extra}
        return self.client.post(
            SUBS_URL, payload, content_type="application/json", **self.auth(access)
        )

    def test_admin_can_assign_subscription(self):
        access = self.access_for(self.admin.email)
        resp = self._assign(access, self.user, self.plan)
        self.assertEqual(resp.status_code, 201)
        body = resp.json()
        self.assertEqual(body["status"], "ACTIVE")
        self.assertEqual(len(body["entitlements"]), 1)

    def test_normal_user_cannot_assign(self):
        access = self.access_for(self.user.email)
        resp = self._assign(access, self.user, self.plan)
        self.assertEqual(resp.status_code, 403)

    def test_suspend_then_activate(self):
        access = self.access_for(self.admin.email)
        sub_id = self._assign(access, self.user, self.plan).json()["id"]
        resp = self.client.post(
            f"{SUBS_URL}{sub_id}/suspend/", {}, content_type="application/json", **self.auth(access)
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "SUSPENDED")
        resp = self.client.post(
            f"{SUBS_URL}{sub_id}/activate/", {}, content_type="application/json", **self.auth(access)
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "ACTIVE")

    def test_cancel_revokes(self):
        access = self.access_for(self.admin.email)
        sub_id = self._assign(access, self.user, self.plan).json()["id"]
        resp = self.client.post(
            f"{SUBS_URL}{sub_id}/cancel/", {}, content_type="application/json", **self.auth(access)
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "CANCELLED")

    def test_renew_extends_expiry(self):
        access = self.access_for(self.admin.email)
        created = self._assign(access, self.user, self.plan).json()
        sub_id = created["id"]
        resp = self.client.post(
            f"{SUBS_URL}{sub_id}/renew/",
            {"extend_days": 30},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertGreater(resp.json()["expires_at"], created["expires_at"])

    def test_invalid_transition_rejected(self):
        access = self.access_for(self.admin.email)
        sub_id = self._assign(access, self.user, self.plan).json()["id"]
        self.client.post(
            f"{SUBS_URL}{sub_id}/cancel/", {}, content_type="application/json", **self.auth(access)
        )
        resp = self.client.post(
            f"{SUBS_URL}{sub_id}/activate/", {}, content_type="application/json", **self.auth(access)
        )
        self.assertEqual(resp.status_code, 400)

    def test_invalid_dates_rejected(self):
        access = self.access_for(self.admin.email)
        now = timezone.now()
        resp = self._assign(
            access,
            self.user,
            self.plan,
            start_at=now.isoformat(),
            expires_at=(now - timedelta(days=1)).isoformat(),
        )
        self.assertEqual(resp.status_code, 400)

    def test_disabled_plan_rejected(self):
        plan = SubscriptionPlan.objects.create(
            slug="off", name="Off", duration_days=30, price=0, is_enabled=False
        )
        plan.strategies.add(self.strategy)
        access = self.access_for(self.admin.email)
        resp = self._assign(access, self.user, plan)
        self.assertEqual(resp.status_code, 400)

    def test_duplicate_entitlement_rejected(self):
        plan2 = SubscriptionPlan.objects.create(
            slug="daily-extra", name="Daily Extra", duration_days=30, price=100
        )
        plan2.strategies.add(self.strategy)
        access = self.access_for(self.admin.email)
        self.assertEqual(self._assign(access, self.user, self.plan).status_code, 201)
        self.assertEqual(self._assign(access, self.user, plan2).status_code, 400)

    def test_list_filtered_by_user(self):
        access = self.access_for(self.admin.email)
        self._assign(access, self.user, self.plan)
        other_plan = SubscriptionPlan.objects.create(
            slug="other-plan", name="Other", duration_days=30, price=0
        )
        other_plan.strategies.add(self.strategy2)
        self._assign(access, self.other, other_plan)
        resp = self.client.get(
            f"{SUBS_URL}?user_id={self.user.pk}", **self.auth(access)
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.json()), 1)

    def test_entitlements_endpoint(self):
        access = self.access_for(self.admin.email)
        sub_id = self._assign(access, self.user, self.plan).json()["id"]
        resp = self.client.get(
            f"{SUBS_URL}{sub_id}/entitlements/", **self.auth(access)
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.json()), 1)

    def test_unknown_action_rejected(self):
        access = self.access_for(self.admin.email)
        sub_id = self._assign(access, self.user, self.plan).json()["id"]
        resp = self.client.post(
            f"{SUBS_URL}{sub_id}/explode/", {}, content_type="application/json", **self.auth(access)
        )
        self.assertEqual(resp.status_code, 400)

    def test_action_on_missing_subscription_404(self):
        access = self.access_for(self.admin.email)
        resp = self.client.post(
            f"{SUBS_URL}00000000-0000-0000-0000-000000000000/suspend/",
            {},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 404)
