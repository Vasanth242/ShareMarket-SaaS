"""Idempotent RBAC seeding: permissions, system roles, role mappings, superuser assignment."""
from __future__ import annotations

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.permissions.models import Permission, Role, RolePermission, UserRole

User = get_user_model()

PERMISSIONS = [
    ("admin.users.manage", "Manage users"),
    ("admin.roles.manage", "Manage roles and permissions"),
    ("admin.settings.manage", "Manage platform settings"),
    ("admin.audit.view", "View audit logs"),
    ("strategies.view", "View strategies"),
    ("strategies.subscribe", "Subscribe to strategies"),
    ("strategies.configure", "Manage strategy configurations"),
    ("strategies.start", "Start and stop strategy instances"),
    ("paper.operate", "Operate PAPER strategy runtimes"),
    ("trades.view", "View trades and orders"),
    ("brokers.manage", "Manage broker connections"),
    ("subscriptions.manage", "Manage subscriptions"),
    ("admin.plans.manage", "Manage subscription plans"),
    ("admin.subscriptions.manage", "Manage user subscriptions"),
    ("integration.view", "View integration and external-service status"),
    ("integration.manage", "Request and approve external-service commands"),
    ("live.authorize", "Grant or revoke LIVE execution authorization"),
]

ROLES: dict[str, dict] = {
    "super_admin": {
        "name": "Super Administrator",
        "description": "Full platform control.",
        "is_system": True,
        "permissions": [code for code, _ in PERMISSIONS],
    },
    "platform_admin": {
        "name": "Platform Administrator",
        "description": "Operational administration (excluding platform settings).",
        "is_system": True,
        "permissions": [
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
    },
    "user": {
        "name": "Standard User",
        "description": "Self-service trader.",
        "is_system": True,
        "permissions": [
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
    },
}


class Command(BaseCommand):
    help = "Seed permissions, system roles and role-permission mappings (idempotent)."

    @transaction.atomic
    def handle(self, *args, **options):
        perms_by_code: dict[str, Permission] = {}
        for code, name in PERMISSIONS:
            perm, _ = Permission.objects.get_or_create(
                codename=code, defaults={"name": name, "is_system": True}
            )
            perms_by_code[code] = perm

        for slug, spec in ROLES.items():
            role, _ = Role.objects.get_or_create(
                slug=slug,
                defaults={
                    "name": spec["name"],
                    "description": spec["description"],
                    "is_system": spec["is_system"],
                },
            )
            wanted = {perms_by_code[c] for c in spec["permissions"]}
            existing = {
                rp.permission_id
                for rp in RolePermission.objects.filter(role=role)
            }
            for perm in wanted:
                if perm.pk not in existing:
                    RolePermission.objects.get_or_create(role=role, permission=perm)

        super_role = Role.objects.get(slug="super_admin")
        assigned = 0
        for user in User.objects.filter(is_superuser=True):
            _, created = UserRole.objects.get_or_create(user=user, role=super_role)
            assigned += int(created)

        self.stdout.write(
            self.style.SUCCESS(
                f"RBAC seeded: {len(PERMISSIONS)} permissions, {len(ROLES)} roles, "
                f"{assigned} superuser assignment(s) created."
            )
        )
