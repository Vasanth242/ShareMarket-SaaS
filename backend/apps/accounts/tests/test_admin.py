from __future__ import annotations

from apps.accounts.tests.base import AuthTestCase
from apps.permissions.models import Permission, Role, RolePermission
from apps.permissions.services import assign_role

USERS_URL = "/api/v1/admin/users/"
ROLES_URL = "/api/v1/admin/roles/"


def _grant(role_slug: str, codename: str) -> None:
    role, _ = Role.objects.get_or_create(slug=role_slug, defaults={"name": role_slug})
    perm = Permission.objects.get(codename=codename)
    RolePermission.objects.get_or_create(role=role, permission=perm)


class AdminAccessTests(AuthTestCase):
    def test_normal_user_cannot_list_users(self):
        self.create_user("normal@example.com")
        access = self.access_for("normal@example.com")
        resp = self.client.get(USERS_URL, **self.auth(access))
        self.assertEqual(resp.status_code, 403)

    def test_admin_with_permission_can_list_users(self):
        admin = self.create_user("admin@example.com")
        assign_role(admin, "platform_admin")
        access = self.access_for("admin@example.com")
        resp = self.client.get(USERS_URL, **self.auth(access))
        self.assertEqual(resp.status_code, 200)
        self.assertIsInstance(resp.json(), list)

    def test_roles_endpoint_requires_roles_permission(self):
        normal = self.create_user("n2@example.com")
        access = self.access_for("n2@example.com")
        self.assertEqual(self.client.get(ROLES_URL, **self.auth(access)).status_code, 403)

        admin = self.create_user("admin2@example.com")
        assign_role(admin, "platform_admin")
        access = self.access_for("admin2@example.com")
        self.assertEqual(self.client.get(ROLES_URL, **self.auth(access)).status_code, 200)

    def test_role_assignment_requires_roles_permission(self):
        manager = self.create_user("manager@example.com")
        _grant("user_manager", "admin.users.manage")
        assign_role(manager, "user_manager")
        target = self.create_user("target@example.com")
        access = self.access_for("manager@example.com")
        resp = self.client.patch(
            f"{USERS_URL}{target.pk}/",
            {"roles": ["user"]},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 403)


class AdminEscalationTests(AuthTestCase):
    def test_normal_user_cannot_modify_own_roles(self):
        user = self.create_user("self@example.com")
        access = self.access_for("self@example.com")
        resp = self.client.patch(
            f"{USERS_URL}{user.pk}/",
            {"roles": ["super_admin"]},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 403)

    def test_non_superuser_cannot_grant_super_admin(self):
        admin = self.create_user("padmin@example.com")
        assign_role(admin, "platform_admin")
        target = self.create_user("victim@example.com")
        access = self.access_for("padmin@example.com")
        resp = self.client.patch(
            f"{USERS_URL}{target.pk}/",
            {"roles": ["super_admin"]},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 403)

    def test_superuser_can_grant_super_admin(self):
        root = self.create_user("root@example.com", is_superuser=True)
        target = self.create_user("promote@example.com")
        access = self.access_for("root@example.com")
        resp = self.client.patch(
            f"{USERS_URL}{target.pk}/",
            {"roles": ["super_admin"]},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("super_admin", resp.json()["roles"])

    def test_admin_cannot_deactivate_self(self):
        root = self.create_user("root2@example.com", is_superuser=True)
        access = self.access_for("root2@example.com")
        resp = self.client.patch(
            f"{USERS_URL}{root.pk}/",
            {"is_active": False},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 403)

    def test_admin_can_suspend_another_user(self):
        admin = self.create_user("padmin2@example.com")
        assign_role(admin, "platform_admin")
        target = self.create_user("suspend@example.com")
        access = self.access_for("padmin2@example.com")
        resp = self.client.patch(
            f"{USERS_URL}{target.pk}/",
            {"is_active": False},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.json()["is_active"])
        # suspended account cannot log in
        self.assertEqual(self.login("suspend@example.com").status_code, 401)

    def test_non_superuser_cannot_modify_superuser(self):
        admin = self.create_user("padmin3@example.com")
        assign_role(admin, "platform_admin")
        root = self.create_user("root3@example.com", is_superuser=True)
        access = self.access_for("padmin3@example.com")
        resp = self.client.patch(
            f"{USERS_URL}{root.pk}/",
            {"is_active": False},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 403)
