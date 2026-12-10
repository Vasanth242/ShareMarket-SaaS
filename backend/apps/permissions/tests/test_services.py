from __future__ import annotations

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.http import Http404
from django.test import TestCase

from apps.accounts.models import UserProfile
from apps.accounts.tests.base import seed_rbac
from apps.permissions.management.commands.seed_rbac import PERMISSIONS as SEEDED_PERMISSIONS
from apps.permissions.models import Permission, Role
from apps.permissions.ownership import get_owned_object_or_404, user_owns
from apps.permissions.services import (
    assign_role,
    revoke_role,
    user_has_permission,
    user_permission_codenames,
)

User = get_user_model()
PASSWORD = "StrongPassw0rd!123"


class PermissionServiceTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        seed_rbac()

    def _user(self, email: str):
        return User.objects.create_user(username=email, email=email, password=PASSWORD)

    def test_user_without_role_has_no_permissions(self):
        user = self._user("norole@example.com")
        self.assertFalse(user_has_permission(user, "strategies.view"))
        self.assertEqual(user_permission_codenames(user), set())

    def test_role_grants_permission(self):
        user = self._user("role@example.com")
        assign_role(user, "user")
        self.assertTrue(user_has_permission(user, "strategies.view"))
        self.assertFalse(user_has_permission(user, "admin.users.manage"))

    def test_superuser_has_wildcard_permission(self):
        root = User.objects.create_superuser(
            username="root@example.com", email="root@example.com", password=PASSWORD
        )
        self.assertTrue(user_has_permission(root, "anything.at.all"))

    def test_revoke_role_removes_permission(self):
        user = self._user("revoke@example.com")
        assign_role(user, "user")
        self.assertTrue(user_has_permission(user, "strategies.view"))
        revoke_role(user, "user")
        self.assertFalse(user_has_permission(user, "strategies.view"))

    def test_anonymous_has_no_permissions(self):
        from django.contrib.auth.models import AnonymousUser

        self.assertFalse(user_has_permission(AnonymousUser(), "strategies.view"))

    def test_ownership_helpers(self):
        a = self._user("a@example.com")
        b = self._user("b@example.com")
        self.assertTrue(user_owns(a, a.profile))
        self.assertFalse(user_owns(a, b.profile))
        with self.assertRaises(Http404):
            get_owned_object_or_404(UserProfile, a, owner_field="user", pk=b.profile.pk)
        self.assertEqual(
            get_owned_object_or_404(UserProfile, a, owner_field="user", pk=a.profile.pk),
            a.profile,
        )


class SeedCommandTests(TestCase):
    def test_seed_is_idempotent(self):
        call_command("seed_rbac")
        perm_count = Permission.objects.count()
        role_count = Role.objects.count()
        call_command("seed_rbac")
        self.assertEqual(Permission.objects.count(), perm_count)
        self.assertEqual(Role.objects.count(), role_count)
        self.assertEqual(perm_count, len(SEEDED_PERMISSIONS))
        self.assertTrue(Role.objects.filter(slug="super_admin").exists())
