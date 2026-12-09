from __future__ import annotations

from apps.brokers import crypto, services
from apps.brokers.errors import (
    BrokerAdapterNotFoundError,
    BrokerCredentialError,
    BrokerInvalidRequestError,
)
from apps.brokers.models import BrokerConnection
from apps.brokers.tests.base import BrokerTestCase


class ConnectionServiceTests(BrokerTestCase):
    def test_create_stores_encrypted_credentials(self):
        conn = services.create_connection(
            user=self.user, broker_id="simulated", credentials=self.SIM_CREDS
        )
        self.assertEqual(conn.status, BrokerConnection.Status.CONFIGURED)
        self.assertEqual(conn.credential_status, BrokerConnection.CredentialStatus.FORMAT_VALID)
        self.assertNotIn("supersecret123", conn.credentials_enc)
        self.assertEqual(crypto.decrypt_credentials(conn.credentials_enc), self.SIM_CREDS)
        self.assertTrue(conn.credential_hint.startswith("••••"))
        self.assertNotIn("abcd1234", conn.credential_hint)

    def test_create_invalid_structure_rejected(self):
        with self.assertRaises(BrokerCredentialError):
            services.create_connection(
                user=self.user, broker_id="simulated", credentials={"username": "x"}
            )
        self.assertEqual(BrokerConnection.objects.count(), 0)

    def test_unknown_broker_rejected(self):
        with self.assertRaises(BrokerAdapterNotFoundError):
            services.create_connection(
                user=self.user, broker_id="nope", credentials=self.SIM_CREDS
            )

    def test_validate_simulated(self):
        conn = services.create_connection(
            user=self.user, broker_id="simulated", credentials=self.SIM_CREDS
        )
        outcome = services.validate_connection(conn)
        conn.refresh_from_db()
        self.assertTrue(outcome.performed)
        self.assertTrue(outcome.simulated)
        self.assertFalse(outcome.real_implemented)
        self.assertEqual(conn.status, BrokerConnection.Status.VALIDATED)
        self.assertEqual(
            conn.credential_status, BrokerConnection.CredentialStatus.SIMULATED_VALIDATED
        )
        self.assertIsNotNone(conn.last_validated_at)

    def test_validate_zerodha_not_implemented(self):
        conn = services.create_connection(
            user=self.user, broker_id="zerodha", credentials=self.ZERODHA_CREDS
        )
        outcome = services.validate_connection(conn)
        conn.refresh_from_db()
        self.assertFalse(outcome.performed)
        self.assertEqual(conn.status, BrokerConnection.Status.CONFIGURED)
        self.assertEqual(
            conn.credential_status, BrokerConnection.CredentialStatus.FORMAT_VALID
        )

    def test_lifecycle_transitions(self):
        conn = services.create_connection(
            user=self.user, broker_id="simulated", credentials=self.SIM_CREDS
        )
        services.disconnect_connection(conn)
        conn.refresh_from_db()
        self.assertEqual(conn.status, BrokerConnection.Status.DISCONNECTED)
        services.disable_connection(conn)
        conn.refresh_from_db()
        self.assertEqual(conn.status, BrokerConnection.Status.DISABLED)
        services.enable_connection(conn)
        conn.refresh_from_db()
        self.assertEqual(conn.status, BrokerConnection.Status.CONFIGURED)

    def test_invalid_transition_rejected(self):
        conn = services.create_connection(
            user=self.user, broker_id="simulated", credentials=self.SIM_CREDS
        )
        services.disable_connection(conn)
        with self.assertRaises(BrokerInvalidRequestError):
            services.disconnect_connection(conn)

    def test_update_credentials_rotates_and_resets(self):
        conn = services.create_connection(
            user=self.user, broker_id="simulated", credentials=self.SIM_CREDS
        )
        new_creds = {"username": "demo2", "api_key": "efgh5678", "api_secret": "newsecret1234"}
        services.update_connection(conn, credentials=new_creds)
        conn.refresh_from_db()
        self.assertEqual(crypto.decrypt_credentials(conn.credentials_enc), new_creds)
        self.assertEqual(conn.status, BrokerConnection.Status.CONFIGURED)
        self.assertIsNone(conn.last_validated_at)

    def test_delete_removes_connection(self):
        conn = services.create_connection(
            user=self.user, broker_id="simulated", credentials=self.SIM_CREDS
        )
        services.delete_connection(conn)
        self.assertFalse(BrokerConnection.objects.filter(pk=conn.pk).exists())
