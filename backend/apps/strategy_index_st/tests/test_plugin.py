from __future__ import annotations

from django.test import TestCase

from apps.catalog.models import Strategy
from apps.plugins.registry import get_registry


class IndexSTPluginTests(TestCase):
    def test_plugin_is_registered(self):
        registry = get_registry()
        self.assertTrue(registry.exists("index-st-paper"))
        record = registry.get("index-st-paper")
        self.assertEqual(record.metadata.strategy_slug, "index-st-paper")

    def test_catalogue_marks_index_st_available_and_legacy_unavailable(self):
        self.assertTrue(Strategy.objects.get(slug="index-st-paper").is_available)
        self.assertFalse(Strategy.objects.get(slug="index-avg").is_available)
        self.assertFalse(Strategy.objects.get(slug="index-avg-paper").is_available)
