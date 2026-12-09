"""Strategy product registry.

Intentionally minimal: an identity/availability record only. No signals, execution,
broker or market-data behavior lives here.
"""
from __future__ import annotations

import uuid

from django.db import models


class Strategy(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    slug = models.SlugField(max_length=100, unique=True)
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    is_available = models.BooleanField(
        default=True, help_text="Whether the strategy is offered to users."
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:  # pragma: no cover
        return self.slug
