"""Central authorization service.

All permission checks go through here so behaviour is consistent and cacheable. Views and
future modules must not re-implement permission logic.
"""
from __future__ import annotations

from django.contrib.auth import get_user_model
from django.core.cache import cache

from .models import Permission, Role, RolePermission, UserRole

User = get_user_model()

_CACHE_TTL = 300


def _cache_key(user_id: int) -> str:
    return f"rbac:perms:{user_id}"


def all_permission_codenames() -> set[str]:
    return set(Permission.objects.values_list("codename", flat=True))


def user_role_slugs(user) -> list[str]:
    if not user or not user.is_authenticated:
        return []
    return list(
        Role.objects.filter(role_user_links__user=user)
        .values_list("slug", flat=True)
        .distinct()
    )


def user_permission_codenames(user) -> set[str]:
    """Effective permission codenames for a user (superusers implicitly hold all)."""
    if not user or not user.is_authenticated:
        return set()
    if user.is_superuser:
        return all_permission_codenames()

    key = _cache_key(user.pk)
    cached = cache.get(key)
    if cached is not None:
        return set(cached)

    codenames = set(
        RolePermission.objects.filter(role__role_user_links__user=user).values_list(
            "permission__codename", flat=True
        )
    )
    cache.set(key, list(codenames), _CACHE_TTL)
    return codenames


def user_has_permission(user, codename: str) -> bool:
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return codename in user_permission_codenames(user)


def invalidate_user_permissions(user_id: int | None = None) -> None:
    if user_id is None:
        cache.clear()
    else:
        cache.delete(_cache_key(user_id))


def assign_role(user, role_slug: str) -> None:
    role = Role.objects.get(slug=role_slug)
    UserRole.objects.get_or_create(user=user, role=role)
    invalidate_user_permissions(user.pk)


def revoke_role(user, role_slug: str) -> None:
    UserRole.objects.filter(user=user, role__slug=role_slug).delete()
    invalidate_user_permissions(user.pk)


def set_user_roles(user, role_slugs: list[str]) -> None:
    """Replace a user's roles with the given slugs."""
    roles = list(Role.objects.filter(slug__in=role_slugs))
    UserRole.objects.filter(user=user).delete()
    UserRole.objects.bulk_create(
        [UserRole(user=user, role=role) for role in roles], ignore_conflicts=True
    )
    invalidate_user_permissions(user.pk)


def invalidate_role_permissions(role: Role) -> None:
    user_ids = UserRole.objects.filter(role=role).values_list("user_id", flat=True)
    for user_id in user_ids:
        invalidate_user_permissions(user_id)
