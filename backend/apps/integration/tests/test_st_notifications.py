"""ST telemetry -> durable outbox mapping tests."""
from __future__ import annotations

import uuid

from django.test import TestCase, override_settings
from django.utils import timezone

from apps.integration.st_telemetry_ingest import apply_event
from apps.notifications.models import NotificationOutbox


@override_settings(ST_NOTIFICATIONS_ENABLED=True)
class STNotificationTests(TestCase):
    def _event(self, event_type="ENTRY_FILLED"):
        now = timezone.now()
        return {
            "event_id": uuid.uuid4().hex,
            "event_type": event_type,
            "symbol": "NIFTY24DEC24050CE",
            "side": "LONG",
            "status": "CONFIRMED",
            "timestamp_utc": now.isoformat(),
            "trading_date": now.date().isoformat(),
            "provenance": "broker_confirmed",
            "payload": {"message": "entry confirmed", "filled_quantity": 50, "price": 175},
        }

    def test_entry_enqueues_one_outbox_record(self):
        event = self._event()
        with self.captureOnCommitCallbacks(execute=True):
            self.assertTrue(apply_event(event))
            self.assertFalse(apply_event(event))
        self.assertEqual(NotificationOutbox.objects.count(), 1)
        row = NotificationOutbox.objects.get()
        self.assertEqual(row.event.event_type, "st.entry_filled")

    def test_unmapped_heartbeat_is_not_enqueued(self):
        with self.captureOnCommitCallbacks(execute=True):
            apply_event(self._event("HEARTBEAT"))
        self.assertEqual(NotificationOutbox.objects.count(), 0)
