from __future__ import annotations

from apps.accounts.tests.base import AuthTestCase
from apps.catalog.models import Strategy

PLUGINS_URL = "/api/v1/plugins/"
STRATEGIES_URL = "/api/v1/strategies/"


class PluginApiTests(AuthTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.create_user("api@example.com")

    def _access(self):
        return self.access_for("api@example.com")

    def test_list_requires_auth(self):
        self.assertEqual(self.client.get(PLUGINS_URL).status_code, 401)

    def test_list_registered_plugins(self):
        resp = self.client.get(PLUGINS_URL, **self.auth(self._access()))
        self.assertEqual(resp.status_code, 200)
        ids = {p["plugin_id"] for p in resp.json()}
        self.assertIn("demo-momentum", ids)
        self.assertIn("demo-mean-reversion", ids)
        for plugin in resp.json():
            self.assertEqual(plugin["state"], "READY")
            self.assertTrue(plugin["contract_compatible"])
            self.assertNotIn("config_schema", plugin)  # schema served separately

    def test_detail_includes_health(self):
        resp = self.client.get(
            f"{PLUGINS_URL}demo-momentum/", **self.auth(self._access())
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["plugin_id"], "demo-momentum")
        self.assertIn("health", body)
        self.assertEqual(body["health"]["status"], "OK")

    def test_unknown_plugin_404(self):
        resp = self.client.get(
            f"{PLUGINS_URL}nope/", **self.auth(self._access())
        )
        self.assertEqual(resp.status_code, 404)

    def test_schema_endpoint(self):
        resp = self.client.get(
            f"{PLUGINS_URL}demo-momentum/schema/", **self.auth(self._access())
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertIn("symbol", body["config_schema"]["properties"])
        self.assertIn("symbol", body["required"])

    def test_validate_config_valid(self):
        resp = self.client.post(
            f"{PLUGINS_URL}demo-momentum/validate-config/",
            {"config": {"symbol": "X", "lookback": 10}},
            content_type="application/json",
            **self.auth(self._access()),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["valid"])
        self.assertEqual(resp.json()["errors"], [])

    def test_validate_config_missing_required(self):
        resp = self.client.post(
            f"{PLUGINS_URL}demo-momentum/validate-config/",
            {"config": {}},
            content_type="application/json",
            **self.auth(self._access()),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.json()["valid"])
        self.assertTrue(resp.json()["errors"])

    def test_validate_config_invalid_enum(self):
        resp = self.client.post(
            f"{PLUGINS_URL}demo-momentum/validate-config/",
            {"config": {"symbol": "X", "mode": "LIVE"}},
            content_type="application/json",
            **self.auth(self._access()),
        )
        self.assertFalse(resp.json()["valid"])

    def test_validate_config_non_object_rejected(self):
        resp = self.client.post(
            f"{PLUGINS_URL}demo-momentum/validate-config/",
            {"config": [1, 2, 3]},
            content_type="application/json",
            **self.auth(self._access()),
        )
        self.assertEqual(resp.status_code, 400)

    def test_health_endpoint(self):
        resp = self.client.get(
            f"{PLUGINS_URL}demo-momentum/health/", **self.auth(self._access())
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["health"]["status"], "OK")

    def test_validation_does_not_change_plugin_state(self):
        access = self._access()
        self.client.post(
            f"{PLUGINS_URL}demo-momentum/validate-config/",
            {"config": {}},
            content_type="application/json",
            **self.auth(access),
        )
        detail = self.client.get(f"{PLUGINS_URL}demo-momentum/", **self.auth(access))
        self.assertEqual(detail.json()["state"], "READY")


class CatalogueApiTests(AuthTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.create_user("cat@example.com")
        Strategy.objects.get_or_create(
            slug="demo-momentum", defaults={"name": "Demo Momentum (dummy)"}
        )
        Strategy.objects.get_or_create(
            slug="no-plugin", defaults={"name": "No Plugin Strategy"}
        )

    def _access(self):
        return self.access_for("cat@example.com")

    def test_catalogue_requires_auth(self):
        self.assertEqual(self.client.get(STRATEGIES_URL).status_code, 401)

    def test_catalogue_joins_plugin_info(self):
        resp = self.client.get(STRATEGIES_URL, **self.auth(self._access()))
        self.assertEqual(resp.status_code, 200)
        by_slug = {s["slug"]: s for s in resp.json()}
        self.assertIsNotNone(by_slug["demo-momentum"]["plugin"])
        self.assertEqual(by_slug["demo-momentum"]["plugin"]["plugin_id"], "demo-momentum")
        self.assertIsNone(by_slug["no-plugin"]["plugin"])

    def test_catalogue_detail(self):
        resp = self.client.get(
            f"{STRATEGIES_URL}demo-momentum/", **self.auth(self._access())
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIsNotNone(resp.json()["plugin"])

    def test_catalogue_unknown_404(self):
        resp = self.client.get(
            f"{STRATEGIES_URL}unknown/", **self.auth(self._access())
        )
        self.assertEqual(resp.status_code, 404)
