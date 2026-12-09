from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.test import Client, override_settings
from django.utils import timezone

from apps.accounts.tests.base import AuthTestCase
from rest_framework_simplejwt.tokens import AccessToken

LOGIN_URL = "/api/v1/auth/login/"
REFRESH_URL = "/api/v1/auth/refresh/"
LOGOUT_URL = "/api/v1/auth/logout/"
REGISTER_URL = "/api/v1/auth/register/"
ME_URL = "/api/v1/auth/me/"


class RegistrationTests(AuthTestCase):
    def test_register_success_and_default_role(self):
        resp = self.client.post(
            REGISTER_URL,
            {
                "email": "New.User@Example.com",
                "password": "An0therStrongPass!",
                "full_name": "New User",
            },
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201)
        body = resp.json()
        self.assertEqual(body["email"], "new.user@example.com")
        self.assertIn("user", body["roles"])
        self.assertNotIn("password", body)

    def test_register_weak_password_rejected(self):
        resp = self.client.post(
            REGISTER_URL,
            {"email": "weak@example.com", "password": "short"},
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 400)

    def test_register_duplicate_is_generic(self):
        self.create_user("dup@example.com")
        resp = self.client.post(
            REGISTER_URL,
            {"email": "dup@example.com", "password": "An0therStrongPass!"},
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 400)
        self.assertNotIn("already", str(resp.json()).lower())

    def test_registration_can_be_disabled(self):
        with override_settings(REGISTRATION_ENABLED=False):
            resp = self.client.post(
                REGISTER_URL,
                {"email": "off@example.com", "password": "An0therStrongPass!"},
                content_type="application/json",
            )
        self.assertEqual(resp.status_code, 403)


class LoginTests(AuthTestCase):
    def test_login_success_returns_access_and_sets_httponly_cookie(self):
        self.create_user("a@example.com")
        resp = self.login("a@example.com")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertIn("access", body)
        self.assertNotIn("refresh", body)
        self.assertNotIn("refresh_token", body)
        self.assertIn(settings.REFRESH_COOKIE_NAME, resp.cookies)
        self.assertTrue(resp.cookies[settings.REFRESH_COOKIE_NAME]["httponly"])

    def test_login_invalid_password_generic(self):
        self.create_user("b@example.com")
        resp = self.login("b@example.com", "WrongPassword!123")
        self.assertEqual(resp.status_code, 401)
        self.assertIn("Invalid credentials", resp.json()["error"]["message"])

    def test_login_unknown_user_same_message(self):
        resp = self.login("nobody@example.com", "WhateverPass!123")
        self.assertEqual(resp.status_code, 401)
        self.assertIn("Invalid credentials", resp.json()["error"]["message"])

    def test_inactive_user_cannot_login(self):
        user = self.create_user("inactive@example.com")
        user.is_active = False
        user.save(update_fields=["is_active"])
        resp = self.login("inactive@example.com")
        self.assertEqual(resp.status_code, 401)

    def test_login_is_rate_limited(self):
        cache.clear()
        self.create_user("rl@example.com")
        statuses = []
        for _ in range(12):
            resp = self.login("rl@example.com", "WrongPassword!123")
            statuses.append(resp.status_code)
        self.assertIn(429, statuses)


class MeTests(AuthTestCase):
    def test_me_requires_authentication(self):
        resp = self.client.get(ME_URL)
        self.assertEqual(resp.status_code, 401)

    def test_me_returns_current_user(self):
        self.create_user("me@example.com")
        access = self.access_for("me@example.com")
        resp = self.client.get(ME_URL, **self.auth(access))
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["email"], "me@example.com")
        self.assertIn("strategies.view", body["permissions"])
        self.assertNotIn("password", body)

    def test_invalid_token_rejected(self):
        resp = self.client.get(ME_URL, HTTP_AUTHORIZATION="Bearer not-a-token")
        self.assertEqual(resp.status_code, 401)


class RefreshAndLogoutTests(AuthTestCase):
    def test_refresh_rotates_refresh_token(self):
        self.create_user("r@example.com")
        self.login("r@example.com")
        old = self.client.cookies[settings.REFRESH_COOKIE_NAME].value
        resp = self.client.post(REFRESH_URL)
        self.assertEqual(resp.status_code, 200)
        self.assertIn("access", resp.json())
        new = self.client.cookies[settings.REFRESH_COOKIE_NAME].value
        self.assertNotEqual(old, new)

    def test_old_refresh_token_rejected_after_rotation(self):
        from http.cookies import SimpleCookie

        self.create_user("r2@example.com")
        self.login("r2@example.com")
        name = settings.REFRESH_COOKIE_NAME
        old = self.client.cookies[name].value
        self.client.post(REFRESH_URL)  # rotate
        holder = SimpleCookie()
        holder[name] = old
        self.client.cookies[name] = holder[name]
        resp = self.client.post(REFRESH_URL)
        self.assertEqual(resp.status_code, 401)

    def test_refresh_without_cookie_rejected(self):
        resp = self.client.post(REFRESH_URL)
        self.assertEqual(resp.status_code, 401)

    def test_logout_clears_refresh_cookie(self):
        self.create_user("lo@example.com")
        self.login("lo@example.com")
        resp = self.client.post(LOGOUT_URL)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.cookies[settings.REFRESH_COOKIE_NAME].value, "")
        # cookie cleared -> refresh fails
        self.assertEqual(self.client.post(REFRESH_URL).status_code, 401)

    def test_expired_access_token_rejected(self):
        user = self.create_user("exp@example.com")
        token = AccessToken.for_user(user)
        # Force an expiry in the past.
        token.set_exp(
            from_time=timezone.now() - timedelta(hours=1),
            lifetime=timedelta(seconds=1),
        )
        resp = self.client.get(ME_URL, **self.auth(str(token)))
        self.assertEqual(resp.status_code, 401)


class CsrfTests(AuthTestCase):
    """CSRF enforcement for cookie-based refresh/logout requires a strict client."""

    def test_refresh_without_csrf_header_forbidden(self):
        self.create_user("csrf@example.com")
        client = Client(enforce_csrf_checks=True)
        resp = client.post(
            LOGIN_URL,
            {"email": "csrf@example.com", "password": self.PASSWORD},
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("csrftoken", client.cookies)
        resp = client.post(REFRESH_URL)
        self.assertEqual(resp.status_code, 403)

    def test_refresh_with_csrf_header_allowed(self):
        self.create_user("csrf2@example.com")
        client = Client(enforce_csrf_checks=True)
        client.post(
            LOGIN_URL,
            {"email": "csrf2@example.com", "password": self.PASSWORD},
            content_type="application/json",
        )
        token = client.cookies["csrftoken"].value
        resp = client.post(REFRESH_URL, HTTP_X_CSRFTOKEN=token)
        self.assertEqual(resp.status_code, 200)

    @override_settings(CSRF_TRUSTED_ORIGINS=["http://localhost:5173"])
    def test_refresh_with_trusted_dev_origin_allowed(self):
        self.create_user("csrf3@example.com")
        client = Client(enforce_csrf_checks=True)
        client.post(
            LOGIN_URL,
            {"email": "csrf3@example.com", "password": self.PASSWORD},
            content_type="application/json",
        )
        token = client.cookies["csrftoken"].value
        resp = client.post(
            REFRESH_URL,
            HTTP_X_CSRFTOKEN=token,
            HTTP_ORIGIN="http://localhost:5173",
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
