from __future__ import annotations

from datetime import timedelta

from django.utils import timezone

from apps.catalog.models import Strategy
from apps.subscriptions import services
from apps.subscriptions.models import (
    StrategyEntitlement,
    Subscription,
    SubscriptionPlan,
)
from apps.subscriptions.tests.base import SubscriptionsTestCase


class CreateSubscriptionTests(SubscriptionsTestCase):
    def test_active_subscription_creates_active_entitlement(self):
        sub = self.make_sub()
        self.assertEqual(sub.status, Subscription.Status.ACTIVE)
        ent = sub.entitlements.get()
        self.assertEqual(ent.status, StrategyEntitlement.Status.ACTIVE)
        self.assertEqual(ent.user_id, self.user.pk)
        self.assertEqual(ent.effective_from, sub.start_at)
        self.assertEqual(ent.effective_until, sub.expires_at)

    def test_disabled_plan_rejected(self):
        plan = SubscriptionPlan.objects.create(
            slug="off", name="Off", duration_days=30, price=0, is_enabled=False
        )
        with self.assertRaises(services.SubscriptionError):
            self.make_sub(plan=plan)

    def test_invalid_dates_rejected(self):
        now = timezone.now()
        with self.assertRaises(services.SubscriptionError):
            self.make_sub(start_at=now, expires_at=now - timedelta(days=1))

    def test_duplicate_active_entitlement_rejected(self):
        self.make_sub()
        plan2 = SubscriptionPlan.objects.create(
            slug="daily-2", name="Daily 2", duration_days=30, price=100
        )
        plan2.strategies.add(self.strategy)
        with self.assertRaises(services.SubscriptionError):
            self.make_sub(plan=plan2)

    def test_stale_active_entitlement_allows_new_subscription(self):
        now = timezone.now()
        # Create an already-expired subscription (stored ACTIVE, dates in the past).
        self.make_sub(
            start_at=now - timedelta(days=60), expires_at=now - timedelta(days=30)
        )
        # A new subscription for the same strategy must be allowed (stale downgraded).
        new_sub = self.make_sub()
        self.assertEqual(new_sub.status, Subscription.Status.ACTIVE)
        active = StrategyEntitlement.objects.filter(
            user=self.user,
            strategy=self.strategy,
            status=StrategyEntitlement.Status.ACTIVE,
        )
        self.assertEqual(active.count(), 1)


class LifecycleTests(SubscriptionsTestCase):
    def test_suspend_marks_entitlement_suspended(self):
        sub = self.make_sub()
        services.suspend(sub)
        sub.refresh_from_db()
        self.assertEqual(sub.status, Subscription.Status.SUSPENDED)
        self.assertEqual(sub.entitlements.get().status, StrategyEntitlement.Status.SUSPENDED)

    def test_reactivate_suspended(self):
        sub = self.make_sub()
        services.suspend(sub)
        services.activate(sub)
        sub.refresh_from_db()
        self.assertEqual(sub.status, Subscription.Status.ACTIVE)
        self.assertEqual(sub.entitlements.get().status, StrategyEntitlement.Status.ACTIVE)

    def test_cancel_revokes_entitlement(self):
        sub = self.make_sub()
        services.cancel(sub)
        sub.refresh_from_db()
        self.assertEqual(sub.status, Subscription.Status.CANCELLED)
        self.assertEqual(sub.entitlements.get().status, StrategyEntitlement.Status.REVOKED)

    def test_cannot_reactivate_cancelled(self):
        sub = self.make_sub()
        services.cancel(sub)
        with self.assertRaises(services.SubscriptionError):
            services.activate(sub)

    def test_renew_extends_expiry(self):
        sub = self.make_sub()
        old_expiry = sub.expires_at
        services.renew(sub, extend_days=30)
        sub.refresh_from_db()
        self.assertGreater(sub.expires_at, old_expiry)
        self.assertEqual(sub.status, Subscription.Status.ACTIVE)

    def test_expired_can_be_renewed(self):
        now = timezone.now()
        sub = self.make_sub(
            start_at=now - timedelta(days=60), expires_at=now - timedelta(days=1)
        )
        # stored status ACTIVE but dates expired; sweep marks it EXPIRED
        services.expire(sub)
        sub.refresh_from_db()
        self.assertEqual(sub.status, Subscription.Status.EXPIRED)
        services.renew(sub, extend_days=10)
        sub.refresh_from_db()
        self.assertEqual(sub.status, Subscription.Status.ACTIVE)
        self.assertGreater(sub.expires_at, now)

    def test_sweep_expired_syncs_status(self):
        now = timezone.now()
        sub = self.make_sub(
            start_at=now - timedelta(days=10), expires_at=now - timedelta(days=1)
        )
        count = services.sweep_expired()
        self.assertGreaterEqual(count, 1)
        sub.refresh_from_db()
        self.assertEqual(sub.status, Subscription.Status.EXPIRED)
        self.assertEqual(sub.entitlements.get().status, StrategyEntitlement.Status.EXPIRED)

    def test_expire_requires_valid_transition(self):
        sub = self.make_sub()
        services.cancel(sub)
        with self.assertRaises(services.SubscriptionError):
            services.expire(sub)
