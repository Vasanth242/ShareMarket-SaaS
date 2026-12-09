from __future__ import annotations

from apps.accounts.tests.base import AuthTestCase

PROFILE_URL = "/api/v1/profile/"
PASSWORD_URL = "/api/v1/profile/password/"


class ProfileTests(AuthTestCase):
    def test_profile_requires_authentication(self):
        self.assertEqual(self.client.get(PROFILE_URL).status_code, 401)

    def test_get_own_profile(self):
        self.create_user("p1@example.com")
        access = self.access_for("p1@example.com")
        resp = self.client.get(PROFILE_URL, **self.auth(access))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["email"], "p1@example.com")

    def test_patch_own_profile(self):
        self.create_user("p2@example.com")
        access = self.access_for("p2@example.com")
        resp = self.client.patch(
            PROFILE_URL,
            {"display_name": "Ace Trader", "timezone": "UTC"},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["display_name"], "Ace Trader")
        self.assertEqual(resp.json()["timezone"], "UTC")

    def test_cannot_access_another_users_profile_by_id(self):
        user_a = self.create_user("a@example.com")
        user_b = self.create_user("b@example.com")
        access_a = self.access_for("a@example.com")
        # User A fetching user B's profile -> 404 (no existence leak)
        resp = self.client.get(
            f"/api/v1/profiles/{user_b.profile.pk}/", **self.auth(access_a)
        )
        self.assertEqual(resp.status_code, 404)
        # Own profile by id is allowed
        own = self.client.get(
            f"/api/v1/profiles/{user_a.profile.pk}/", **self.auth(access_a)
        )
        self.assertEqual(own.status_code, 200)

    def test_object_id_manipulation_nonexistent(self):
        self.create_user("c@example.com")
        access = self.access_for("c@example.com")
        resp = self.client.get("/api/v1/profiles/999999/", **self.auth(access))
        self.assertEqual(resp.status_code, 404)

    def test_password_change_requires_correct_current_password(self):
        self.create_user("pw1@example.com")
        access = self.access_for("pw1@example.com")
        resp = self.client.post(
            PASSWORD_URL,
            {"current_password": "WrongPassword!123", "new_password": "BrandNewPass!123"},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 400)

    def test_password_change_updates_credentials(self):
        self.create_user("pw2@example.com")
        access = self.access_for("pw2@example.com")
        resp = self.client.post(
            PASSWORD_URL,
            {"current_password": self.PASSWORD, "new_password": "BrandNewPass!123"},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            self.login("pw2@example.com", self.PASSWORD).status_code, 401
        )
        self.assertEqual(
            self.login("pw2@example.com", "BrandNewPass!123").status_code, 200
        )

    def test_password_change_revokes_refresh_tokens_and_audits(self):
        from django.conf import settings
        from http.cookies import SimpleCookie

        from apps.audit.models import AuditRecord

        self.create_user("pw3@example.com")
        access = self.access_for("pw3@example.com")
        raw_refresh = self.client.cookies[settings.REFRESH_COOKIE_NAME].value
        resp = self.client.post(
            PASSWORD_URL,
            {"current_password": self.PASSWORD, "new_password": "BrandNewPass!123"},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.cookies[settings.REFRESH_COOKIE_NAME].value, "")

        holder = SimpleCookie()
        holder[settings.REFRESH_COOKIE_NAME] = raw_refresh
        self.client.cookies[settings.REFRESH_COOKIE_NAME] = holder[
            settings.REFRESH_COOKIE_NAME
        ]
        self.assertEqual(self.client.post("/api/v1/auth/refresh/").status_code, 401)
        self.assertTrue(
            AuditRecord.objects.filter(event="auth.password_changed").exists()
        )
