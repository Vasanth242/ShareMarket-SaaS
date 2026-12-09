"""DRF permission classes backed by the central RBAC service."""
from __future__ import annotations

from rest_framework.permissions import BasePermission

from .services import user_has_permission


class HasRequiredPermissions(BasePermission):
    """Require every codename in ``view.required_permissions`` (server-side)."""

    def has_permission(self, request, view) -> bool:
        required = getattr(view, "required_permissions", ())
        user = request.user
        if not (user and user.is_authenticated):
            return False
        return all(user_has_permission(user, code) for code in required)
