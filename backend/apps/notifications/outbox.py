"""Persistent external-delivery outbox with SQLite-safe leases.

No PostgreSQL-only row locks are used. A worker claims a row with a conditional
UPDATE, records an immutable attempt, and fences every result by attempt_id.
"""
from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Optional, Tuple

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from .channels.telegram import (
    NotificationSendError,
    TelegramNotificationChannel,
)
from .delivery import delivery_key
from .models import NotificationAttempt, NotificationEvent, NotificationOutbox

LEASE_SECONDS = 60
MAX_RETRYABLE_ATTEMPTS = 5


def _key(*, channel: str, event_type: str, dedupe_key: str) -> str:
    raw = delivery_key(channel=channel, event_type=event_type, dedupe_key=dedupe_key)
    # Preserve a hash suffix so silent truncation cannot collide two events.
    import hashlib

    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:7]
    return f"{raw[:120]}:{digest}"


def enqueue_notification(
    *,
    event_type: str,
    title: str,
    body: str = "",
    severity: str = NotificationEvent.Severity.INFO,
    dedupe_key: str,
    channel: str = "telegram",
    payload: Optional[dict] = None,
    user=None,
    metadata: Optional[dict] = None,
    strategy_slug: str = "",
    strategy_name: str = "",
    trading_mode: str = "",
) -> Tuple[NotificationOutbox, bool]:
    """Create the in-app event and outbox row in one transaction."""
    key = _key(channel=channel, event_type=event_type, dedupe_key=dedupe_key)
    with transaction.atomic():
        existing = NotificationOutbox.objects.filter(dedupe_key=key).first()
        if existing is not None:
            return existing, False
        event = NotificationEvent.objects.create(
            user=user if getattr(user, "is_authenticated", False) else None,
            event_type=str(event_type)[:100],
            strategy_slug=str(strategy_slug or "")[:64],
            strategy_name=str(strategy_name or "")[:100],
            trading_mode=str(trading_mode or "")[:8],
            severity=str(severity),
            title=str(title)[:200],
            body=str(body or ""),
            metadata=metadata or {},
        )
        try:
            row = NotificationOutbox.objects.create(
                event=event,
                channel=channel[:32],
                dedupe_key=key,
                payload=payload or {},
                next_attempt_at=timezone.now(),
            )
        except IntegrityError:
            return NotificationOutbox.objects.get(dedupe_key=key), False
        return row, True


def claim_outbox(
    *, worker: str, now=None, lease_seconds: int = LEASE_SECONDS
) -> Optional[Tuple[NotificationOutbox, NotificationAttempt]]:
    """Atomically claim one due row, or return None.

    The conditional UPDATE is the concurrency guard. Two workers may select the
    same candidate, but only one can update it while it is still PENDING/FAILED.
    """
    now = now or timezone.now()
    for _ in range(6):
        with transaction.atomic():
            candidate = (
                NotificationOutbox.objects.filter(
                    status__in=[
                        NotificationOutbox.Status.PENDING,
                        NotificationOutbox.Status.FAILED,
                    ],
                    retryable=True,
                    attempts__lt=MAX_RETRYABLE_ATTEMPTS,
                    next_attempt_at__lte=now,
                )
                .order_by("next_attempt_at", "created_at")
                .first()
            )
            if candidate is None:
                return None
            attempt_id = uuid.uuid4()
            updated = NotificationOutbox.objects.filter(
                pk=candidate.pk,
                status__in=[
                    NotificationOutbox.Status.PENDING,
                    NotificationOutbox.Status.FAILED,
                ],
                retryable=True,
                attempts__lt=MAX_RETRYABLE_ATTEMPTS,
                next_attempt_at__lte=now,
            ).update(
                status=NotificationOutbox.Status.SENDING,
                current_attempt_id=attempt_id,
                attempts=F("attempts") + 1,
                lease_owner=worker[:100],
                lease_expires_at=now + timedelta(seconds=lease_seconds),
                request_started_at=None,
                last_error_code="",
                updated_at=now,
            )
            if not updated:
                continue
            attempt = NotificationAttempt.objects.create(
                id=attempt_id,
                outbox_id=candidate.pk,
                worker=worker[:100],
                status=NotificationAttempt.Status.SENDING,
            )
            return (
                NotificationOutbox.objects.get(pk=candidate.pk),
                attempt,
            )
    return None


def mark_request_started(*, outbox_id, attempt_id, now=None) -> bool:
    now = now or timezone.now()
    return bool(
        NotificationOutbox.objects.filter(
            pk=outbox_id,
            current_attempt_id=attempt_id,
            status=NotificationOutbox.Status.SENDING,
        ).update(request_started_at=now, updated_at=now)
    )


def finish_attempt(
    *,
    outbox_id,
    attempt_id,
    status: str,
    provider_message_id: str = "",
    error_code: str = "",
    retryable: bool = True,
    next_attempt_at=None,
    http_status: Optional[int] = None,
    outcome: str = "",
    now=None,
) -> bool:
    """Fence a result to the owning attempt.

    A success may resolve a DELIVERY_UNCERTAIN row only when it is still the
    current attempt. A newer manual retry has a different attempt_id and cannot
    be overwritten by the stale worker.
    """
    now = now or timezone.now()
    with transaction.atomic():
        current = NotificationOutbox.objects.filter(pk=outbox_id).first()
        if current is None or current.current_attempt_id != attempt_id:
            NotificationAttempt.objects.filter(pk=attempt_id).update(
                status=NotificationAttempt.Status.LATE_RESPONSE_IGNORED,
                outcome="late_response_ignored",
                http_status=http_status,
                error_code=error_code[:64],
                finished_at=now,
            )
            return False
        allowed = [NotificationOutbox.Status.SENDING]
        if status == NotificationOutbox.Status.SENT:
            allowed.append(NotificationOutbox.Status.DELIVERY_UNCERTAIN)
        if current.status not in allowed:
            NotificationAttempt.objects.filter(pk=attempt_id).update(
                status=NotificationAttempt.Status.LATE_RESPONSE_IGNORED,
                outcome="late_response_ignored",
                http_status=http_status,
                error_code=error_code[:64],
                finished_at=now,
            )
            return False

        values = {
            "status": status,
            "last_error_code": error_code[:64],
            "retryable": retryable,
            "updated_at": now,
        }
        if provider_message_id:
            values["provider_message_id"] = provider_message_id[:128]
        if status == NotificationOutbox.Status.SENT:
            values["sent_at"] = now
            values["lease_owner"] = ""
            values["lease_expires_at"] = None
        if next_attempt_at is not None:
            values["next_attempt_at"] = next_attempt_at
        updated = NotificationOutbox.objects.filter(
            pk=outbox_id,
            current_attempt_id=attempt_id,
        ).filter(status__in=allowed).update(**values)
        if not updated:
            NotificationAttempt.objects.filter(pk=attempt_id).update(
                status=NotificationAttempt.Status.LATE_RESPONSE_IGNORED,
                outcome="late_response_ignored",
                http_status=http_status,
                error_code=error_code[:64],
                finished_at=now,
            )
            return False
        NotificationAttempt.objects.filter(pk=attempt_id).update(
            status=status,
            http_status=http_status,
            outcome=outcome[:64],
            error_code=error_code[:64],
            finished_at=now,
        )
        return True


def recover_expired(*, now=None, lease_seconds: int = LEASE_SECONDS) -> int:
    """Recover SENDING rows whose lease expired.

    No request marker means the request never began and may be retried. A
    started request is conservatively uncertain and is never auto-retried.
    """
    now = now or timezone.now()
    cutoff = now - timedelta(seconds=lease_seconds)
    recovered = 0
    with transaction.atomic():
        rows = list(
            NotificationOutbox.objects.filter(
                status=NotificationOutbox.Status.SENDING,
                lease_expires_at__lt=cutoff,
            )
        )
        for row in rows:
            if row.request_started_at is None:
                if row.attempts >= MAX_RETRYABLE_ATTEMPTS:
                    status = NotificationOutbox.Status.FAILED
                    retryable = False
                else:
                    status = NotificationOutbox.Status.FAILED
                    retryable = True
                next_at = now
                error = "stale_lease_no_request"
            else:
                status = NotificationOutbox.Status.DELIVERY_UNCERTAIN
                retryable = False
                next_at = row.next_attempt_at
                error = "stale_lease_request_started"
            NotificationOutbox.objects.filter(
                pk=row.pk,
                current_attempt_id=row.current_attempt_id,
                status=NotificationOutbox.Status.SENDING,
            ).update(
                status=status,
                retryable=retryable,
                next_attempt_at=next_at,
                last_error_code=error,
                lease_owner="",
                lease_expires_at=None,
                updated_at=now,
            )
            if row.current_attempt_id:
                NotificationAttempt.objects.filter(
                    pk=row.current_attempt_id
                ).update(
                    status=(
                        NotificationAttempt.Status.FAILED
                        if status == NotificationOutbox.Status.FAILED
                        else NotificationAttempt.Status.DELIVERY_UNCERTAIN
                    ),
                    outcome=error,
                    error_code=error,
                    finished_at=now,
                )
            recovered += 1
    return recovered


def dispatch_one(*, worker: str) -> bool:
    """Claim and send one due row. Returns False when no work was due."""
    if not getattr(settings, "TELEGRAM_NOTIFICATIONS_ENABLED", False):
        return False
    claimed = claim_outbox(worker=worker)
    if claimed is None:
        return False
    outbox, attempt = claimed
    if not mark_request_started(outbox_id=outbox.pk, attempt_id=attempt.id):
        finish_attempt(
            outbox_id=outbox.pk,
            attempt_id=attempt.id,
            status=NotificationOutbox.Status.FAILED,
            error_code="lease_lost_before_request",
            retryable=True,
            next_attempt_at=timezone.now(),
        )
        return True

    channel = TelegramNotificationChannel()
    try:
        message_id = channel.send(outbox.event)
    except NotificationSendError as exc:
        if exc.uncertain:
            finish_attempt(
                outbox_id=outbox.pk,
                attempt_id=attempt.id,
                status=NotificationOutbox.Status.DELIVERY_UNCERTAIN,
                error_code=exc.code,
                retryable=False,
                http_status=exc.http_status,
                outcome="uncertain",
            )
        elif exc.permanent:
            finish_attempt(
                outbox_id=outbox.pk,
                attempt_id=attempt.id,
                status=NotificationOutbox.Status.FAILED,
                error_code=exc.code,
                retryable=False,
                http_status=exc.http_status,
                outcome="permanent_failure",
            )
        else:
            finish_attempt(
                outbox_id=outbox.pk,
                attempt_id=attempt.id,
                status=NotificationOutbox.Status.FAILED,
                error_code=exc.code,
                retryable=True,
                next_attempt_at=timezone.now()
                + timedelta(seconds=min(300, 2 ** outbox.attempts)),
                http_status=exc.http_status,
                outcome="retryable_failure",
            )
    except Exception:
        # Unknown local exception before a confirmed response: do not claim sent.
        finish_attempt(
            outbox_id=outbox.pk,
            attempt_id=attempt.id,
            status=NotificationOutbox.Status.DELIVERY_UNCERTAIN,
            error_code="local_exception",
            retryable=False,
            outcome="uncertain",
        )
    else:
        finish_attempt(
            outbox_id=outbox.pk,
            attempt_id=attempt.id,
            status=NotificationOutbox.Status.SENT,
            provider_message_id=message_id or "",
            retryable=False,
            outcome="sent",
        )
    return True
