from __future__ import annotations

from apps.brokers import crypto, services
from apps.brokers.models import BrokerConnection
from apps.brokers.tests.base import BrokerTestCase

CONN_URL = "/api/v1/broker-connections/"


class BrokerSecurityTests(BrokerTestCase):
    def test_credentials_never_returned(self):
        access = self.access()
        created = self.client.post(
            CONN_URL,
            {"broker_id": "simulated", "credentials": self.SIM_CREDS},
            content_type="application/json",
            **self.auth(access),
        ).json()
        listing = self.client.get(CONN_URL, **self.auth(access)).json()
        detail = self.client.get(f"{CONN_URL}{created['id']}/", **self.auth(access)).json()
        for payload in (created, listing, detail):
            text = str(payload)
            self.assertNotIn("supersecret123", text)
            self.assertNotIn("abcd1234", text)
            self.assertNotIn("credentials_enc", text)

    def test_credentials_encrypted_at_rest(self):
        conn = services.create_connection(
            user=self.user, broker_id="simulated", credentials=self.SIM_CREDS
        )
        stored = BrokerConnection.objects.get(pk=conn.pk)
        self.assertNotIn("supersecret123", stored.credentials_enc)
        self.assertEqual(crypto.decrypt_credentials(stored.credentials_enc), self.SIM_CREDS)

    def test_validation_error_does_not_leak_values(self):
        resp = self.client.post(
            CONN_URL,
            {
                "broker_id": "simulated",
                "credentials": {
                    "username": "demo",
                    "api_key": "abcd1234",
                    "api_secret": "supersecret123",
                    "SECRETLEAKVALUE": "do-not-leak",
                },
            },
            content_type="application/json",
            **self.auth(self.access()),
        )
        self.assertEqual(resp.status_code, 400)
        self.assertNotIn("do-not-leak", str(resp.json()))

    def test_unauthenticated_access_denied(self):
        self.assertEqual(self.client.get(CONN_URL).status_code, 401)

    def test_cannot_access_other_users_connection(self):
        access_a = self.access("broker@example.com")
        created = self.client.post(
            CONN_URL,
            {"broker_id": "simulated", "credentials": self.SIM_CREDS},
            content_type="application/json",
            **self.auth(access_a),
        ).json()
        access_b = self.access("otherbroker@example.com")
        for method in (self.client.get, self.client.delete):
            resp = method(f"{CONN_URL}{created['id']}/", **self.auth(access_b))
            self.assertEqual(resp.status_code, 404)

    def test_disabled_trading_capabilities(self):
        from apps.brokers.registry import get_broker_registry

        zerodha = get_broker_registry().get("zerodha")
        summary = zerodha.metadata.capability_summary()
        self.assertFalse(summary["orders_enabled"])
        self.assertFalse(summary["market_data_enabled"])
