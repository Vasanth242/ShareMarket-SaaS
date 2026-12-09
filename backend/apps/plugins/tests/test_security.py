from __future__ import annotations

from apps.accounts.tests.base import AuthTestCase

PLUGINS_URL = "/api/v1/plugins/"


class PluginSecurityTests(AuthTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.create_user("sec@example.com")

    def test_metadata_contains_no_secret_material(self):
        access = self.access_for("sec@example.com")
        data = self.client.get(PLUGINS_URL, **self.auth(access)).json()
        text = str(data).lower()
        for forbidden in (
            "password",
            "secret",
            "api_key",
            "apikey",
            "credential",
            "private_key",
        ):
            self.assertNotIn(forbidden, text)

    def test_metadata_exposes_no_filesystem_paths(self):
        access = self.access_for("sec@example.com")
        data = self.client.get(PLUGINS_URL, **self.auth(access)).json()
        text = str(data).lower()
        for forbidden in ("c:\\", "/home/", "/usr/", ".py"):
            self.assertNotIn(forbidden, text)

    def test_validate_config_requires_auth(self):
        resp = self.client.post(
            f"{PLUGINS_URL}demo-momentum/validate-config/",
            {"config": {"symbol": "X"}},
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 401)

    def test_plugin_detail_requires_auth(self):
        self.assertEqual(self.client.get(f"{PLUGINS_URL}demo-momentum/").status_code, 401)
