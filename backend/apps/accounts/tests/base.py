"""Shared test fixtures for authentication/authorization tests."""
from __future__ import annotations

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase

from apps.permissions.models import Permission, Role, RolePermission
from apps.permissions.services import assign_role

User = get_user_model()

PERMISSION_CODES = [
    "admin.users.manage",
    "admin.roles.manage",
    "admin.settings.manage",
    "admin.audit.view",
    "strategies.view",
    "strategies.subscribe",
    "strategies.configure",
    "strategies.start",
    "paper.operate",
    "trades.view",
    "brokers.manage",
    "subscriptions.manage",
    "admin.plans.manage",
    "admin.subscriptions.manage",
    "integration.view",
    "integration.manage",
    "live.authorize",
]

ROLE_MATRIX = {
    "super_admin": PERMISSION_CODES,
    "platform_admin": [
        "admin.users.manage",
        "admin.roles.manage",
        "admin.audit.view",
        "strategies.view",
        "paper.operate",
        "trades.view",
        "brokers.manage",
        "subscriptions.manage",
        "admin.plans.manage",
        "admin.subscriptions.manage",
        "integration.view",
        "integration.manage",
    ],
    "user": [
        "strategies.view",
        "strategies.subscribe",
        "strategies.configure",
        "strategies.start",
        "paper.operate",
        "trades.view",
        "brokers.manage",
        "subscriptions.manage",
        "integration.view",
    ],
}


def seed_rbac() -> dict[str, Permission]:
    perms: dict[str, Permission] = {}
    for code in PERMISSION_CODES:
        perm, _ = Permission.objects.get_or_create(
            codename=code, defaults={"name": code}
        )
        perms[code] = perm
    for slug, codes in ROLE_MATRIX.items():
        role, _ = Role.objects.get_or_create(slug=slug, defaults={"name": slug})
        for code in codes:
            RolePermission.objects.get_or_create(role=role, permission=perms[code])
    return perms


class AuthTestCase(TestCase):
    PASSWORD = "StrongPassw0rd!123"

    def setUp(self) -> None:
        cache.clear()
        seed_rbac()

    def create_user(self, email: str = "user@example.com", **kwargs):
        if kwargs.get("is_superuser"):
            user = User.objects.create_superuser(
                username=email, email=email, password=self.PASSWORD, **kwargs
            )
        else:
            user = User.objects.create_user(
                username=email, email=email, password=self.PASSWORD, **kwargs
            )
        assign_role(user, "user")
        return user

    def login(self, email: str, password: str | None = None):
        return self.client.post(
            "/api/v1/auth/login/",
            {"email": email, "password": password or self.PASSWORD},
            content_type="application/json",
        )

    def access_for(self, email: str, password: str | None = None) -> str:
        response = self.login(email, password)
        assert response.status_code == 200, response.content
        return response.json()["access"]

    def auth(self, access: str) -> dict:
        return {"HTTP_AUTHORIZATION": f"Bearer {access}"}
