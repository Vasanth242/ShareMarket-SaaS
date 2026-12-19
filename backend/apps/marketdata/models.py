"""User-owned market-data subscriptions (no credentials)."""
from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models


class MarketWatchlist(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="market_watchlist",
    )
    instrument_id = models.CharField(max_length=120)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["instrument_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "instrument_id"], name="uniq_user_market_instrument"
            )
        ]

    def __str__(self) -> str:  # pragma: no cover
        return f"MarketWatchlist<{self.user_id}:{self.instrument_id}>"
