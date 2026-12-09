from __future__ import annotations

from apps.accounts.tests.base import AuthTestCase
from apps.permissions.services import assign_role


class ExposureTests(AuthTestCase):
    def test_login_body_contains_no_refresh_token(self):
        self.create_user("ex@example.com")
        resp = self.login("ex@example.com")
        body = resp.json()
        self.assertNotIn("refresh", body)
        self.assertNotIn("refresh_token", body)

    def test_me_response_excludes_internal_fields(self):
        self.create_user("ex2@example.com")
        access = self.access_for("ex2@example.com")
        body = self.client.get("/api/v1/auth/me/", **self.auth(access)).json()
        for forbidden in ("password", "last_login", "user_permissions", "groups"):
            self.assertNotIn(forbidden, body)

    def test_admin_user_list_excludes_passwords(self):
        root = self.create_user("root@example.com", is_superuser=True)
        self.create_user("other@example.com")
        access = self.access_for("root@example.com")
        data = self.client.get("/api/v1/admin/users/", **self.auth(access)).json()
        for user in data:
            self.assertNotIn("password", user)

    def test_admin_roles_response_has_no_secrets(self):
        root = self.create_user("root2@example.com", is_superuser=True)
        access = self.access_for("root2@example.com")
        resp = self.client.get("/api/v1/admin/roles/", **self.auth(access))
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn("password", str(resp.json()).lower())


class CorsTests(AuthTestCase):
    def test_allowed_origin_reflected(self):
        resp = self.client.get("/api/v1/", HTTP_ORIGIN="http://localhost:5173")
        self.assertEqual(
            resp.headers.get("Access-Control-Allow-Origin"), "http://localhost:5173"
        )

    def test_disallowed_origin_not_allowed(self):
        resp = self.client.get("/api/v1/", HTTP_ORIGIN="http://evil.example")
        self.assertIsNone(resp.headers.get("Access-Control-Allow-Origin"))


class ProtectedEndpointTests(AuthTestCase):
    def test_protected_endpoints_require_auth(self):
        for url in ("/api/v1/auth/me/", "/api/v1/profile/", "/api/v1/admin/users/"):
            self.assertEqual(self.client.get(url).status_code, 401, url)

    def test_security_headers_present(self):
        resp = self.client.get("/health/live/")
        self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(resp.headers.get("X-Frame-Options"), "DENY")
