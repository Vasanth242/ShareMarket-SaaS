from __future__ import annotations

from django.test import SimpleTestCase, override_settings

from apps.brokers import crypto
from apps.brokers.errors import BrokerConfigurationError, BrokerCredentialError


class CryptoTests(SimpleTestCase):
    DATA = {"api_key": "abcd1234", "api_secret": "supersecret123"}

    def test_roundtrip(self):
        token = crypto.encrypt_credentials(self.DATA)
        self.assertEqual(crypto.decrypt_credentials(token), self.DATA)

    def test_ciphertext_hides_plaintext(self):
        token = crypto.encrypt_credentials(self.DATA)
        self.assertNotIn("supersecret123", token)
        self.assertNotIn("abcd1234", token)

    def test_tampered_token_rejected(self):
        with self.assertRaises(BrokerCredentialError):
            crypto.decrypt_credentials("not-a-valid-token")

    def test_missing_key_raises(self):
        with override_settings(BROKER_ENCRYPTION_KEY=""):
            with self.assertRaises(BrokerConfigurationError):
                crypto.encrypt_credentials(self.DATA)

    def test_invalid_key_raises(self):
        with override_settings(BROKER_ENCRYPTION_KEY="not-a-valid-fernet-key"):
            with self.assertRaises(BrokerConfigurationError):
                crypto.encrypt_credentials(self.DATA)
