from __future__ import annotations

from django.test import SimpleTestCase

from apps.plugins.registry import get_registry
from apps.strategy_st.config import DEFAULT_CONFIG, CONFIG_SCHEMA
from apps.strategy_st.plugin import METADATA, PLUGIN_ID


class StPluginTests(SimpleTestCase):
    def test_registered(self):
        self.assertTrue(get_registry().exists(PLUGIN_ID))
        record = get_registry().get(PLUGIN_ID)
        self.assertEqual(record.metadata.plugin_id, PLUGIN_ID)
        self.assertEqual(record.metadata.strategy_slug, "st-daily-touch")

    def test_default_config_valid(self):
        record = get_registry().get(PLUGIN_ID)
        self.assertEqual(record.plugin.validate_config(dict(DEFAULT_CONFIG)), [])

    def test_invalid_config_rejected(self):
        record = get_registry().get(PLUGIN_ID)
        self.assertTrue(record.plugin.validate_config({}))
        self.assertTrue(
            record.plugin.validate_config({**DEFAULT_CONFIG, "st_period": "bad"})
        )

    def test_metadata_contract(self):
        self.assertEqual(METADATA.contract_version, "1.0")
        self.assertIn("configure", METADATA.capabilities)
        self.assertIn("instruments", CONFIG_SCHEMA["properties"])
