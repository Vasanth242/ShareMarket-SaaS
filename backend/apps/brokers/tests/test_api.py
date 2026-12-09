from __future__ import annotations

from apps.brokers.tests.base import BrokerTestCase

BROKERS_URL = "/api/v1/brokers/"
CONN_URL = "/api/v1/broker-connections/"


class BrokerAdapterApiTests(BrokerTestCase):
    def test_requires_auth(self):
        self.assertEqual(self.client.get(BROKERS_URL).status_code, 401)

    def test_catalogue(self):
        resp = self.client.get(BROKERS_URL, **self.auth(self.access()))
        self.assertEqual(resp.status_code, 200)
        by_id = {b["broker_id"]: b for b in resp.json()}
        self.assertIn("simulated", by_id)
        self.assertIn("zerodha", by_id)
        self.assertTrue(by_id["simulated"]["is_simulated"])
        self.assertFalse(by_id["zerodha"]["is_operational"])
        self.assertFalse(by_id["zerodha"]["orders_enabled"])
        self.assertFalse(by_id["zerodha"]["market_data_enabled"])

    def test_detail_and_unknown(self):
        access = self.access()
        self.assertEqual(
            self.client.get(f"{BROKERS_URL}simulated/", **self.auth(access)).status_code, 200
        )
        self.assertEqual(
            self.client.get(f"{BROKERS_URL}nope/", **self.auth(access)).status_code, 404
        )


class BrokerConnectionApiTests(BrokerTestCase):
    def _create(self, access, broker_id="simulated", creds=None, name="My Broker"):
        return self.client.post(
            CONN_URL,
            {"broker_id": broker_id, "display_name": name, "credentials": creds or self.SIM_CREDS},
            content_type="application/json",
            **self.auth(access),
        )

    def test_create_simulated_no_credentials_returned(self):
        access = self.access()
        resp = self._create(access)
        self.assertEqual(resp.status_code, 201)
        body = resp.json()
        self.assertEqual(body["broker_id"], "simulated")
        self.assertEqual(body["status"], "CONFIGURED")
        self.assertTrue(body["is_simulated"])
        self.assertFalse(body["real_validation_implemented"])
        text = str(body)
        self.assertNotIn("supersecret123", text)
        self.assertNotIn("abcd1234", text)
        self.assertNotIn("credentials_enc", text)

    def test_create_zerodha_skeleton(self):
        access = self.access()
        resp = self._create(access, "zerodha", self.ZERODHA_CREDS, "Zerodha")
        self.assertEqual(resp.status_code, 201)
        self.assertFalse(resp.json()["is_simulated"])
        self.assertFalse(resp.json()["real_validation_implemented"])

    def test_invalid_structure_400(self):
        resp = self._create(self.access(), creds={"username": "x"})
        self.assertEqual(resp.status_code, 400)

    def test_unknown_broker_400(self):
        resp = self._create(self.access(), "nope")
        self.assertEqual(resp.status_code, 400)

    def test_list_scoped_to_user(self):
        self._create(self.access("broker@example.com"))
        self._create(self.access("otherbroker@example.com"), name="Other")
        data = self.client.get(CONN_URL, **self.auth(self.access("broker@example.com"))).json()
        self.assertEqual(len(data), 1)

    def test_idor_other_connection_404(self):
        access_a = self.access("broker@example.com")
        created = self._create(access_a).json()
        access_b = self.access("otherbroker@example.com")
        resp = self.client.get(f"{CONN_URL}{created['id']}/", **self.auth(access_b))
        self.assertEqual(resp.status_code, 404)

    def test_patch_own_and_other(self):
        access = self.access()
        created = self._create(access).json()
        resp = self.client.patch(
            f"{CONN_URL}{created['id']}/",
            {"display_name": "Renamed"},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["display_name"], "Renamed")

        access_b = self.access("otherbroker@example.com")
        resp = self.client.patch(
            f"{CONN_URL}{created['id']}/",
            {"display_name": "Hacked"},
            content_type="application/json",
            **self.auth(access_b),
        )
        self.assertEqual(resp.status_code, 404)

    def test_validate_simulated(self):
        access = self.access()
        created = self._create(access).json()
        resp = self.client.post(
            f"{CONN_URL}{created['id']}/validate/",
            {},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["connection"]["status"], "VALIDATED")
        self.assertTrue(body["validation"]["simulated"])
        self.assertFalse(body["validation"]["real_implemented"])

    def test_validate_zerodha_not_implemented(self):
        access = self.access()
        created = self._create(access, "zerodha", self.ZERODHA_CREDS).json()
        resp = self.client.post(
            f"{CONN_URL}{created['id']}/validate/",
            {},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.json()["validation"]["performed"])
        self.assertEqual(resp.json()["connection"]["status"], "CONFIGURED")

    def test_disconnect_disable_enable(self):
        access = self.access()
        cid = self._create(access).json()["id"]
        for action, expected in (
            ("disconnect", "DISCONNECTED"),
            ("disable", "DISABLED"),
            ("enable", "CONFIGURED"),
        ):
            resp = self.client.post(
                f"{CONN_URL}{cid}/{action}/",
                {},
                content_type="application/json",
                **self.auth(access),
            )
            self.assertEqual(resp.status_code, 200, action)
            self.assertEqual(resp.json()["status"], expected)

    def test_delete(self):
        access = self.access()
        cid = self._create(access).json()["id"]
        resp = self.client.delete(f"{CONN_URL}{cid}/", **self.auth(access))
        self.assertEqual(resp.status_code, 204)
        self.assertEqual(self.client.get(f"{CONN_URL}{cid}/", **self.auth(access)).status_code, 404)

    def test_create_requires_auth(self):
        resp = self.client.post(
            CONN_URL,
            {"broker_id": "simulated", "credentials": self.SIM_CREDS},
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 401)
