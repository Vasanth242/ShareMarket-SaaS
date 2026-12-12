"""Outbox lease, fencing and Telegram classification tests."""
from __future__ import annotations

from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone
from unittest.mock import patch

from apps.notifications.channels.telegram import (
    NotificationSendError,
    TelegramNotificationChannel,
)
from apps.notifications.models import (
    NotificationAttempt,
    NotificationOutbox,
)
from apps.notifications.outbox import (
    claim_outbox,
    dispatch_one,
    enqueue_notification,
    finish_attempt,
    mark_request_started,
    recover_expired,
)


class OutboxTests(TestCase):
    def enqueue(self, key="event-1"):
        row, created = enqueue_notification(
            event_type="index.entry",
            title="Index entry",
            body="NIFTY",
            dedupe_key=key,
        )
        self.assertTrue(created)
        return row

    def test_enqueue_is_idempotent(self):
        first = self.enqueue()
        second, created = enqueue_notification(
            event_type="index.entry",
            title="Index entry",
            body="NIFTY",
            dedupe_key="event-1",
        )
        self.assertFalse(created)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(NotificationOutbox.objects.count(), 1)

    def test_claim_records_attempt_and_lease(self):
        row = self.enqueue()
        claimed = claim_outbox(worker="worker-a")
        self.assertIsNotNone(claimed)
        outbox, attempt = claimed
        self.assertEqual(outbox.status, NotificationOutbox.Status.SENDING)
        self.assertEqual(outbox.attempts, 1)
        self.assertEqual(outbox.current_attempt_id, attempt.id)
        self.assertEqual(NotificationAttempt.objects.count(), 1)

    def test_result_fences_stale_worker_after_newer_attempt(self):
        row = self.enqueue()
        first, first_attempt = claim_outbox(worker="worker-a")
        finish_attempt(
            outbox_id=first.pk,
            attempt_id=first_attempt.id,
            status=NotificationOutbox.Status.FAILED,
            error_code="retryable",
            retryable=True,
            next_attempt_at=timezone.now(),
        )
        second, second_attempt = claim_outbox(worker="worker-b")
        self.assertEqual(second.current_attempt_id, second_attempt.id)
        self.assertFalse(
            finish_attempt(
                outbox_id=first.pk,
                attempt_id=first_attempt.id,
                status=NotificationOutbox.Status.SENT,
                provider_message_id="late",
            )
        )
        self.assertEqual(
            NotificationOutbox.objects.get(pk=row.pk).current_attempt_id,
            second_attempt.id,
        )
        self.assertEqual(
            NotificationAttempt.objects.get(pk=first_attempt.id).status,
            NotificationAttempt.Status.LATE_RESPONSE_IGNORED,
        )

    def test_stale_lease_without_request_is_retryable(self):
        row = self.enqueue()
        claimed = claim_outbox(worker="worker-a")
        outbox, attempt = claimed
        NotificationOutbox.objects.filter(pk=outbox.pk).update(
            lease_expires_at=timezone.now() - timedelta(seconds=120)
        )
        self.assertEqual(recover_expired(), 1)
        refreshed = NotificationOutbox.objects.get(pk=row.pk)
        self.assertEqual(refreshed.status, NotificationOutbox.Status.FAILED)
        self.assertTrue(refreshed.retryable)

    def test_stale_lease_after_request_is_uncertain(self):
        row = self.enqueue()
        outbox, attempt = claim_outbox(worker="worker-a")
        mark_request_started(outbox_id=outbox.pk, attempt_id=attempt.id)
        NotificationOutbox.objects.filter(pk=outbox.pk).update(
            lease_expires_at=timezone.now() - timedelta(seconds=120)
        )
        self.assertEqual(recover_expired(), 1)
        refreshed = NotificationOutbox.objects.get(pk=row.pk)
        self.assertEqual(
            refreshed.status, NotificationOutbox.Status.DELIVERY_UNCERTAIN
        )
        self.assertFalse(refreshed.retryable)


@override_settings(TELEGRAM_BOT_TOKEN="test-token", TELEGRAM_CHAT_ID="test-chat")
class TelegramClassificationTests(TestCase):
    def event(self):
        return enqueue_notification(
            event_type="index.entry", title="T", dedupe_key="tg-1"
        )[0].event

    def channel(self, result):
        def transport(token, chat_id, text):
            if isinstance(result, Exception):
                raise result
            return result

        return TelegramNotificationChannel(transport=transport)

    def test_success_message_id(self):
        channel = self.channel({"result": {"message_id": 42}})
        self.assertEqual(channel.send(self.event()), "42")

    def test_5xx_is_uncertain(self):
        channel = self.channel(
            NotificationSendError("http_502", http_status=502, uncertain=True)
        )
        with self.assertRaises(NotificationSendError) as ctx:
            channel.send(self.event())
        self.assertTrue(ctx.exception.uncertain)

    def test_4xx_is_permanent(self):
        channel = self.channel(
            NotificationSendError("http_401", http_status=401, permanent=True)
        )
        with self.assertRaises(NotificationSendError) as ctx:
            channel.send(self.event())
        self.assertTrue(ctx.exception.permanent)

    def test_429_is_retryable(self):
        channel = self.channel(
            NotificationSendError("rate_limited_5", http_status=429)
        )
        with self.assertRaises(NotificationSendError) as ctx:
            channel.send(self.event())
        self.assertFalse(ctx.exception.uncertain)
        self.assertFalse(ctx.exception.permanent)


@override_settings(
    TELEGRAM_NOTIFICATIONS_ENABLED=True,
    TELEGRAM_BOT_TOKEN="test-token",
    TELEGRAM_CHAT_ID="test-chat",
)
class OutboxDispatchTests(TestCase):
    def setUp(self):
        self.row, _ = enqueue_notification(
            event_type="index.entry", title="Index entry", dedupe_key="dispatch-1"
        )

    def dispatch_with(self, result):
        class FakeChannel:
            def __init__(self, *args, **kwargs):
                pass

            def send(self, event):
                if isinstance(result, Exception):
                    raise result
                return result

        with patch("apps.notifications.outbox.TelegramNotificationChannel", FakeChannel):
            return dispatch_one(worker="fake")

    def test_success_marks_sent(self):
        self.assertTrue(self.dispatch_with("msg-1"))
        row = NotificationOutbox.objects.get(pk=self.row.pk)
        self.assertEqual(row.status, NotificationOutbox.Status.SENT)
        self.assertEqual(row.provider_message_id, "msg-1")
        self.assertFalse(row.retryable)

    def test_retryable_failure_stays_retryable(self):
        self.dispatch_with(NotificationSendError("connect_timeout"))
        row = NotificationOutbox.objects.get(pk=self.row.pk)
        self.assertEqual(row.status, NotificationOutbox.Status.FAILED)
        self.assertTrue(row.retryable)
        self.assertGreater(row.next_attempt_at, timezone.now())

    def test_permanent_failure_is_not_retried(self):
        self.dispatch_with(
            NotificationSendError("http_401", http_status=401, permanent=True)
        )
        row = NotificationOutbox.objects.get(pk=self.row.pk)
        self.assertEqual(row.status, NotificationOutbox.Status.FAILED)
        self.assertFalse(row.retryable)

    def test_rate_limit_is_retryable(self):
        self.dispatch_with(NotificationSendError("rate_limited_7", http_status=429))
        row = NotificationOutbox.objects.get(pk=self.row.pk)
        self.assertEqual(row.status, NotificationOutbox.Status.FAILED)
        self.assertTrue(row.retryable)

    def test_uncertain_is_not_retried(self):
        self.dispatch_with(
            NotificationSendError("http_502", http_status=502, uncertain=True)
        )
        row = NotificationOutbox.objects.get(pk=self.row.pk)
        self.assertEqual(row.status, NotificationOutbox.Status.DELIVERY_UNCERTAIN)
        self.assertFalse(row.retryable)

    def test_duplicate_dispatch_does_not_create_second_send(self):
        self.dispatch_with("msg-1")
        self.assertFalse(self.dispatch_with("msg-2"))
        self.assertEqual(NotificationOutbox.objects.count(), 1)
        self.assertEqual(
            NotificationAttempt.objects.filter(
                status=NotificationAttempt.Status.SENT
            ).count(),
            1,
        )

    def test_late_success_resolves_same_attempt(self):
        outbox, attempt = claim_outbox(worker="worker-a")
        mark_request_started(outbox_id=outbox.pk, attempt_id=attempt.id)
        finish_attempt(
            outbox_id=outbox.pk,
            attempt_id=attempt.id,
            status=NotificationOutbox.Status.DELIVERY_UNCERTAIN,
            error_code="response_timeout",
            retryable=False,
        )
        self.assertTrue(
            finish_attempt(
                outbox_id=outbox.pk,
                attempt_id=attempt.id,
                status=NotificationOutbox.Status.SENT,
                provider_message_id="late-1",
            )
        )
        row = NotificationOutbox.objects.get(pk=outbox.pk)
        self.assertEqual(row.status, NotificationOutbox.Status.SENT)
        self.assertEqual(row.provider_message_id, "late-1")
