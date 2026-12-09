from __future__ import annotations

from apps.subscriptions.tests.base import SubscriptionsTestCase


class SubscriptionSecurityTests(SubscriptionsTestCase):
    def test_unauthenticated_cannot_view_subscriptions(self):
        self.assertEqual(self.client.get("/api/v1/subscriptions/").status_code, 401)

    def test_user_cannot_bypass_via_entitlement_creation(self):
        access = self.access_for(self.user.email)
        resp = self.client.post(
            "/api/v1/entitlements/",
            {"strategy": "daily"},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 405)

    def test_user_cannot_use_admin_subscription_endpoints(self):
        access = self.access_for(self.user.email)
        for url in (
            "/api/v1/admin/subscriptions/",
            "/api/v1/admin/plans/",
            "/api/v1/admin/subscriptions/00000000-0000-0000-0000-000000000000/suspend/",
        ):
            method = self.client.get if url.endswith("/") and "suspend" not in url else self.client.post
            resp = method(url, {}, content_type="application/json", **self.auth(access))
            self.assertIn(resp.status_code, (403, 405), url)

    def test_user_cannot_escalate_expiry(self):
        # User has no endpoint to change expiry; admin renew requires permission.
        access = self.access_for(self.user.email)
        resp = self.client.post(
            "/api/v1/admin/subscriptions/00000000-0000-0000-0000-000000000000/renew/",
            {"extend_days": 3650},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 403)

    def test_subscription_response_has_no_internal_secrets(self):
        self.make_sub(user=self.user)
        access = self.access_for(self.user.email)
        body = self.client.get("/api/v1/subscriptions/", **self.auth(access)).json()
        text = str(body).lower()
        for forbidden in ("password", "token", "secret"):
            self.assertNotIn(forbidden, text)
