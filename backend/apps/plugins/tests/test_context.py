from __future__ import annotations

from datetime import datetime

from apps.plugins.context import (
    PlatformEntitlementChecker,
    StrategyContext,
    build_context,
)
from apps.plugins.tests.factories import make_metadata
from apps.subscriptions.tests.base import SubscriptionsTestCase


class StrategyContextTests(SubscriptionsTestCase):
    def test_build_context_fields_and_defaults(self):
        metadata = make_metadata()
        ctx = build_context(metadata, user_id=self.user.pk)
        self.assertIsInstance(ctx, StrategyContext)
        self.assertEqual(ctx.strategy_id, metadata.plugin_id)
        self.assertEqual(ctx.strategy_slug, metadata.strategy_slug)
        self.assertIsInstance(ctx.clock.now(), datetime)
        self.assertIn(metadata.plugin_id, ctx.logger.name)
        self.assertIsInstance(ctx.entitlements, PlatformEntitlementChecker)
        # Future interfaces are intentionally absent.
        self.assertIsNone(ctx.broker)
        self.assertIsNone(ctx.market_data)
        self.assertIsNone(ctx.execution)
        self.assertIsNone(ctx.risk)

    def test_entitlement_checker_delegates_to_phase4_service(self):
        self.make_sub(user=self.user)  # plan grants strategy "daily"
        checker = PlatformEntitlementChecker()
        self.assertTrue(checker.is_entitled(self.user.pk, "daily"))
        self.assertFalse(checker.is_entitled(self.other.pk, "daily"))
        self.assertFalse(checker.is_entitled(self.user.pk, "does-not-exist"))
        self.assertFalse(checker.is_entitled(0, "daily"))

    def test_context_does_not_expose_orm_or_request(self):
        ctx = build_context(make_metadata())
        for forbidden in ("db", "models", "request", "connection", "settings"):
            self.assertFalse(hasattr(ctx, forbidden))
