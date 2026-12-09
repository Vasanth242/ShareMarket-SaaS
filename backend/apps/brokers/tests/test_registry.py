from __future__ import annotations

from django.test import SimpleTestCase

from apps.brokers.adapters.simulated import SimulatedBroker
from apps.brokers.adapters.zerodha import ZerodhaBroker
from apps.brokers.capabilities import BrokerCapability
from apps.brokers.errors import BrokerAdapterNotFoundError, BrokerInvalidRequestError
from apps.brokers.registry import BrokerRegistry


class BrokerRegistryTests(SimpleTestCase):
    def setUp(self):
        self.registry = BrokerRegistry()
        self.simulated = SimulatedBroker()
        self.zerodha = ZerodhaBroker()

    def test_register_and_list(self):
        self.registry.register(self.simulated)
        self.registry.register(self.zerodha)
        self.assertEqual(self.registry.ids(), ["simulated", "zerodha"])
        self.assertTrue(self.registry.has("simulated"))

    def test_duplicate_registration_rejected(self):
        self.registry.register(self.simulated)
        with self.assertRaises(BrokerInvalidRequestError):
            self.registry.register(SimulatedBroker())

    def test_get_missing_raises(self):
        with self.assertRaises(BrokerAdapterNotFoundError):
            self.registry.get("nope")

    def test_metadata_and_capabilities(self):
        self.registry.register(self.simulated)
        adapter = self.registry.get("simulated")
        self.assertTrue(adapter.metadata.is_simulated)
        self.assertFalse(adapter.metadata.is_operational)
        summary = adapter.metadata.capability_summary()
        self.assertIn("connect", summary["enabled"])
        self.assertFalse(summary["orders_enabled"])
        self.assertFalse(summary["market_data_enabled"])

    def test_zerodha_only_format_validation_enabled(self):
        self.registry.register(self.zerodha)
        adapter = self.registry.get("zerodha")
        enabled = {c.value for c in adapter.metadata.enabled_capabilities}
        self.assertEqual(enabled, {"validate_credentials"})
        self.assertIn(BrokerCapability.ORDER_PLACE, adapter.metadata.declared_capabilities)
        self.assertFalse(adapter.metadata.is_operational)
