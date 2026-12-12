"""Notification mapping from IndexPaper ingestion to the outbox."""
from __future__ import annotations

import json
import tempfile
import uuid
from pathlib import Path

from django.test import TestCase, override_settings
from django.utils import timezone

from apps.index_paper.ingest import apply_event
from apps.notifications.models import NotificationOutbox


@override_settings(INDEX_PAPER_NOTIFICATIONS_ENABLED=True)
class NotificationMappingTests(TestCase):
    def test_signal_enqueues_deduplicated_outbox(self):
        now = timezone.now()
        event = {
            "event_id": uuid.uuid4().hex,
            "event_type": "SIGNAL",
            "symbol": "NIFTY24DEC24050CE",
            "side": "CE",
            "status": "PENDING",
            "timestamp_utc": now.isoformat(),
            "trading_date": now.date().isoformat(),
            "provenance": "paper_simulated",
            "payload": {"message": "setup"},
        }
        with self.captureOnCommitCallbacks(execute=True):
            self.assertTrue(apply_event(event))
            self.assertFalse(apply_event(event))
        self.assertEqual(NotificationOutbox.objects.count(), 1)
