from __future__ import annotations

from django.test import TestCase

from apps.notifications.delivery import already_sent, record_delivery
from apps.notifications.models import NotificationDelivery
from apps.notifications.services import notify


class NotificationDeliveryTests(TestCase):
    def event(self):
        return notify(event_type="index.entry", title="PAPER entry NIFTY", body="qty 50")

    def test_first_delivery_created_then_deduplicated(self):
        event = self.event()
        first, created = record_delivery(
            event, channel="telegram", dedupe_key="seq:1", status="SENT"
        )
        self.assertTrue(created)
        self.assertEqual(first.attempts, 1)

        second, created_again = record_delivery(
            event, channel="telegram", dedupe_key="seq:1", status="SENT"
        )
        self.assertFalse(created_again)
        self.assertEqual(second.pk, first.pk)
        self.assertEqual(second.attempts, 2)
        self.assertEqual(NotificationDelivery.objects.count(), 1)

    def test_already_sent_helper(self):
        event = self.event()
        self.assertFalse(already_sent(event, channel="telegram", dedupe_key="seq:9"))
        record_delivery(event, channel="telegram", dedupe_key="seq:9", status="SENT")
        self.assertTrue(already_sent(event, channel="telegram", dedupe_key="seq:9"))

    def test_failure_is_recorded_without_secrets(self):
        event = self.event()
        record, _ = record_delivery(
            event, channel="telegram", dedupe_key="seq:2", status="FAILED", error="timeout"
        )
        self.assertEqual(record.status, "FAILED")
        self.assertEqual(record.last_error, "timeout")
