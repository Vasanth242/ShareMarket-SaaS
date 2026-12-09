"""Deduplicated notification delivery tracking.

Channels record delivery attempts here so duplicate events cannot produce duplicate
external messages. Credentials are never stored in this model.
"""
from __future__ import annotations

from django.db import IntegrityError, transaction

from .models import NotificationDelivery


def delivery_key(*, channel: str, event_type: str, dedupe_key: str) -> str:
    return f"{channel}:{event_type}:{dedupe_key}"[:128]


@transaction.atomic
def record_delivery(
    event,
    *,
    channel: str,
    dedupe_key: str,
    status: str = NotificationDelivery.Status.PENDING,
    provider_message_id: str = "",
    error: str = "",
) -> tuple[NotificationDelivery, bool]:
    """Create or update a delivery record. Returns (record, created)."""
    key = delivery_key(channel=channel, event_type=event.event_type, dedupe_key=dedupe_key)
    existing = NotificationDelivery.objects.filter(dedupe_key=key).first()
    if existing is not None:
        existing.attempts += 1
        existing.status = status
        if provider_message_id:
            existing.provider_message_id = provider_message_id[:128]
        existing.last_error = (error or "")[:255]
        existing.save(
            update_fields=[
                "attempts",
                "status",
                "provider_message_id",
                "last_error",
                "updated_at",
            ]
        )
        return existing, False
    try:
        return (
            NotificationDelivery.objects.create(
                event=event,
                channel=channel[:32],
                dedupe_key=key,
                status=status,
                attempts=1,
                provider_message_id=provider_message_id[:128],
                last_error=(error or "")[:255],
            ),
            True,
        )
    except IntegrityError:
        return NotificationDelivery.objects.get(dedupe_key=key), False


def already_sent(event, *, channel: str, dedupe_key: str) -> bool:
    key = delivery_key(channel=channel, event_type=event.event_type, dedupe_key=dedupe_key)
    return NotificationDelivery.objects.filter(
        dedupe_key=key, status=NotificationDelivery.Status.SENT
    ).exists()
