from __future__ import annotations

from datetime import timedelta

from django.utils import timezone

from apps.catalog.models import Strategy
from apps.subscriptions import entitlements, services
from apps.subscriptions.tests.base import SubscriptionsTestCase


class EntitlementServiceTests(SubscriptionsTestCase):
    def test_active_subscription_is_entitled(self):
        self.make_sub()
        self.assertTrue(entitlements.is_entitled(self.user, self.strategy))
        status = entitlements.get_entitlement_status(self.user, self.strategy)
        self.assertTrue(status["entitled"])
        self.assertEqual(status["status"], "ACTIVE")

    def test_expired_dates_not_entitled_without_sweep(self):
        now = timezone.now()
        self.make_sub(
            start_at=now - timedelta(days=10), expires_at=now - timedelta(days=1)
        )
        # No sweep has run; validity is computed from dates.
        self.assertFalse(entitlements.is_entitled(self.user, self.strategy))
        self.assertEqual(
            entitlements.get_entitlement_status(self.user, self.strategy)["status"],
            "EXPIRED",
        )

    def test_pending_not_entitled(self):
        now = timezone.now()
        self.make_sub(
            start_at=now + timedelta(days=1), expires_at=now + timedelta(days=30)
        )
        self.assertFalse(entitlements.is_entitled(self.user, self.strategy))

    def test_suspended_not_entitled(self):
        sub = self.make_sub()
        services.suspend(sub)
        self.assertFalse(entitlements.is_entitled(self.user, self.strategy))
        self.assertEqual(
            entitlements.get_entitlement_status(self.user, self.strategy)["status"],
            "SUSPENDED",
        )

    def test_cancelled_not_entitled(self):
        sub = self.make_sub()
        services.cancel(sub)
        self.assertFalse(entitlements.is_entitled(self.user, self.strategy))
        self.assertEqual(
            entitlements.get_entitlement_status(self.user, self.strategy)["status"],
            "REVOKED",
        )

    def test_unavailable_strategy_not_entitled(self):
        self.make_sub()
        self.strategy.is_available = False
        self.strategy.save(update_fields=["is_available"])
        self.assertFalse(entitlements.is_entitled(self.user, self.strategy))
        self.assertEqual(
            entitlements.get_entitlement_status(self.user, self.strategy)["status"],
            "UNAVAILABLE",
        )

    def test_no_entitlement(self):
        status = entitlements.get_entitlement_status(self.user, "index")
        self.assertFalse(status["entitled"])
        self.assertEqual(status["status"], "NONE")

    def test_other_user_not_entitled(self):
        self.make_sub()
        self.assertFalse(entitlements.is_entitled(self.other, self.strategy))

    def test_assert_entitled_raises(self):
        with self.assertRaises(entitlements.EntitlementError):
            entitlements.assert_entitled(self.user, self.strategy)
