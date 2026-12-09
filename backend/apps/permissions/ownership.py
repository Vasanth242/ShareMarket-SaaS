"""Reusable object-level authorization helpers.

Future owned resources should subclass ``OwnedModel`` and use ``get_owned_object_or_404``
so users can never read or mutate another user's objects via manipulated IDs.
"""
from __future__ import annotations

from typing import Any, Type, TypeVar

from django.conf import settings
from django.db import models
from django.http import Http404
from rest_framework.permissions import BasePermission

T = TypeVar("T", bound=models.Model)


class OwnedModel(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="+",
    )

    class Meta:
        abstract = True


def _owner_id(obj) -> Any:
    owner_id = getattr(obj, "owner_id", None)
    if owner_id is None:
        owner_id = getattr(obj, "user_id", None)
    return owner_id


def user_owns(user, obj) -> bool:
    if not getattr(user, "is_authenticated", False):
        return False
    return _owner_id(obj) == getattr(user, "pk", None)


def get_owned_object_or_404(model: Type[T], user, owner_field: str = "owner", **lookup: Any) -> T:
    """Fetch an object scoped to its owner, or raise 404 (avoids existence leaks)."""
    try:
        return model.objects.get(**{owner_field: user}, **lookup)
    except model.DoesNotExist as exc:  # type: ignore[attr-defined]
        raise Http404("Object not found") from exc


def assert_owns(user, obj) -> None:
    if not user_owns(user, obj):
        raise Http404("Object not found")


class IsOwner(BasePermission):
    """Object-level permission: request.user must own the object."""

    def has_object_permission(self, request, view, obj) -> bool:
        return user_owns(request.user, obj)
