"""Notification service and safe channels (log + optional in-memory test channel)."""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod

from .delivery import delivery_key, record_delivery
from .models import NotificationDelivery, NotificationEvent

logger = logging.getLogger("apps.notifications")


class NotificationChannel(ABC):
    @abstractmethod
    def send(self, event: NotificationEvent) -> None:
        raise NotImplementedError


class LogNotificationChannel(NotificationChannel):
    def send(self, event: NotificationEvent) -> None:
        logger.info(
            "notification type=%s severity=%s user=%s title=%s",
            event.event_type,
            event.severity,
            event.user_id,
            event.title,
        )


class InMemoryNotificationChannel(NotificationChannel):
    """Test helper. Never used in production paths by default."""

    def __init__(self) -> None:
        self.sent: list[NotificationEvent] = []

    def send(self, event: NotificationEvent) -> None:
        self.sent.append(event)


_default_channels: list[NotificationChannel] = [LogNotificationChannel()]


def get_default_channels() -> list[NotificationChannel]:
    return list(_default_channels)


def notify(
    *,
    event_type: str,
    title: str,
    body: str = "",
    severity: str = NotificationEvent.Severity.INFO,
    user=None,
    metadata: dict | None = None,
    channels: list[NotificationChannel] | None = None,
) -> NotificationEvent:
    event = NotificationEvent.objects.create(
        user=user if getattr(user, "is_authenticated", False) else None,
        event_type=str(event_type)[:100],
        severity=str(severity),
        title=str(title)[:200],
        body=str(body or ""),
        metadata=metadata or {},
    )
    for channel in channels if channels is not None else get_default_channels():
        try:
            channel.send(event)
        except Exception:  # notifications must never break the operation
            logger.exception("Notification channel failed: %s", type(channel).__name__)
    return event


def notify_once(
    *,
    event_type: str,
    dedupe_key: str,
    title: str,
    body: str = "",
    severity: str = NotificationEvent.Severity.INFO,
    user=None,
    metadata: dict | None = None,
    channel: str = "in_app",
) -> NotificationEvent | None:
    """Create a notification at most once per dedupe key.

    Reuses the existing delivery ledger so a retried operation cannot emit a
    duplicate message. A previously failed delivery is retried.
    """
    key = delivery_key(channel=channel, event_type=event_type, dedupe_key=dedupe_key)
    existing = NotificationDelivery.objects.filter(dedupe_key=key).first()
    if existing is not None and existing.status == NotificationDelivery.Status.SENT:
        return None
    event = notify(
        event_type=event_type,
        title=title,
        body=body,
        severity=severity,
        user=user,
        metadata=metadata,
    )
    record_delivery(
        event,
        channel=channel,
        dedupe_key=dedupe_key,
        status=NotificationDelivery.Status.SENT,
    )
    return event
