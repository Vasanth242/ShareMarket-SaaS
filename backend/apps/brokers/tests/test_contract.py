from __future__ import annotations

import sys

from django.test import SimpleTestCase

from apps.brokers.adapters.simulated import SimulatedBroker
from apps.brokers.adapters.zerodha import ZerodhaBroker
from apps.brokers.capabilities import BrokerCapability
from apps.brokers.errors import BrokerInvalidRequestError, BrokerUnsupportedOperationError
from apps.brokers.tests.base import BrokerTestCase


class CredentialStructureTests(SimpleTestCase):
    def setUp(self):
        self.sim = SimulatedBroker()

    def test_valid_structure(self):
        result = self.sim.validate_credentials_structure(
            {"username": "demo", "api_key": "abcd1234", "api_secret": "supersecret123"}
        )
        self.assertTrue(result.valid)
        self.assertEqual(result.errors, ())
        self.assertTrue(result.masked_hint.startswith("••••"))

    def test_missing_fields(self):
        result = self.sim.validate_credentials_structure({})
        self.assertFalse(result.valid)
        self.assertTrue(result.errors)

    def test_short_secret_does_not_leak_value(self):
        secret = "short"
        result = self.sim.validate_credentials_structure(
            {"username": "demo", "api_key": "abcd1234", "api_secret": secret}
        )
        self.assertFalse(result.valid)
        self.assertNotIn(secret, " ".join(result.errors))

    def test_additional_properties_rejected(self):
        result = self.sim.validate_credentials_structure(
            {
                "username": "demo",
                "api_key": "abcd1234",
                "api_secret": "supersecret123",
                "evil": "x",
            }
        )
        self.assertFalse(result.valid)


class CapabilityEnforcementTests(SimpleTestCase):
    def test_simulated_connection_ok(self):
        result = SimulatedBroker().test_connection({})
        self.assertTrue(result.ok)
        self.assertTrue(result.simulated)
        self.assertFalse(result.real)

    def test_disabled_operations_raise(self):
        sim = SimulatedBroker()
        with self.assertRaises(BrokerUnsupportedOperationError):
            sim.place_order(object())
        with self.assertRaises(BrokerUnsupportedOperationError):
            sim.get_quote("X")
        with self.assertRaises(BrokerUnsupportedOperationError):
            sim.get_positions()
        with self.assertRaises(BrokerUnsupportedOperationError):
            sim.get_holdings()
        with self.assertRaises(BrokerUnsupportedOperationError):
            sim.cancel_order("1")

    def test_zerodha_connect_not_implemented(self):
        with self.assertRaises(BrokerUnsupportedOperationError):
            ZerodhaBroker().test_connection({})

    def test_zerodha_no_network_imports(self):
        zerodha = ZerodhaBroker()
        with self.assertRaises(BrokerUnsupportedOperationError):
            zerodha.test_connection({"api_key": "abcd1234", "api_secret": "supersecret123"})
        self.assertNotIn("kiteconnect", sys.modules)


class MetadataValidationTests(SimpleTestCase):
    def test_enabled_capability_must_be_implemented(self):
        from apps.brokers.contracts import AdapterMetadata

        meta = AdapterMetadata(
            broker_id="bad-broker",
            name="Bad",
            description="",
            adapter_version="1.0.0",
            broker_version="1.0.0",
            is_simulated=False,
            is_operational=False,
            credential_schema={"type": "object", "properties": {}},
            declared_capabilities=(BrokerCapability.ORDER_PLACE,),
            implemented_capabilities=(),
            enabled_capabilities=(BrokerCapability.ORDER_PLACE,),
        )
        with self.assertRaises(BrokerInvalidRequestError):
            meta.validate()

    def test_orders_cannot_be_enabled_in_phase6(self):
        from apps.brokers.contracts import AdapterMetadata

        meta = AdapterMetadata(
            broker_id="bad-broker",
            name="Bad",
            description="",
            adapter_version="1.0.0",
            broker_version="1.0.0",
            is_simulated=False,
            is_operational=False,
            credential_schema={"type": "object", "properties": {}},
            declared_capabilities=(BrokerCapability.ORDER_PLACE,),
            implemented_capabilities=(BrokerCapability.ORDER_PLACE,),
            enabled_capabilities=(BrokerCapability.ORDER_PLACE,),
        )
        with self.assertRaises(BrokerInvalidRequestError):
            meta.validate()


class ErrorTaxonomyTests(BrokerTestCase):
    def test_error_codes(self):
        from apps.brokers.errors import (
            BrokerAuthenticationError,
            BrokerConnectionError,
            BrokerCredentialError,
            BrokerUnsupportedOperationError,
        )

        self.assertEqual(BrokerAuthenticationError().code, "AUTHENTICATION_FAILED")
        self.assertEqual(BrokerCredentialError().code, "CREDENTIAL_VALIDATION_FAILED")
        self.assertEqual(BrokerConnectionError().code, "CONNECTION_FAILED")
        self.assertEqual(BrokerUnsupportedOperationError().code, "UNSUPPORTED_OPERATION")
