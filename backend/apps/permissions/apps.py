"""RBAC application: roles, permissions, assignments and authorization services."""
from django.apps import AppConfig


class PermissionsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.permissions"
    verbose_name = "Permissions & RBAC"
