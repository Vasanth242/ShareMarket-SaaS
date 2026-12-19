"""Read-only market-data bridge service tests; no network or credentials."""
from __future__ import annotations

import json
import tempfile
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.marketdata.service import MarketDataService, load_access_token


class FakeStream:
    def __init__(self):
        self._listeners = []
        self._subs = []
        self._running = False

    def on_event(self, callback):
        self._listeners.append(callback)

    def subscribe(self, values):
        self._subs.extend(values)

    def subscriptions(self):
        return list(self._subs)

    def start(self):
        self._running = True

    def stop(self):
        self._running = False

    def health(self):
        return {
            "status": "OK" if self._running else "STOPPED",
            "connected": self._running,
            "last_error": "",
        }

    def emit(self, event):
        for listener in self._listeners:
            listener(event)


class MarketDataServiceTests(TestCase):
    def test_publishes_quotes_and_health(self):
        from apps.marketdata.contracts import StreamEvent

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "latest.json"
            stream = FakeStream()
            service = MarketDataService(stream=stream, state_path=path)
            service.start()
            stream.emit(
                StreamEvent(
                    instrument_id="NSE:NIFTY 50",
                    timestamp=datetime.now(timezone.utc),
                    last_price=Decimal("24000"),
                    best_bid=Decimal("23999.5"),
                    best_ask=Decimal("24000.5"),
                    source="kite",
                    is_synthetic=False,
                )
            )
            state = json.loads(path.read_text())
            self.assertIn("NSE:NIFTY 50", state["quotes"])
            self.assertTrue(state["health"]["connected"])
            service.stop()

    def test_load_token_does_not_return_file_contents_on_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "missing.json"
            with self.assertRaises(RuntimeError):
                load_access_token(path)


@override_settings(MARKETDATA_STATE_FILE="")
class LiveMarketDataViewTests(TestCase):
    def test_authenticated_read_and_missing_state(self):
        user = get_user_model().objects.create_user(
            username="market-user@example.com",
            email="market-user@example.com",
            password="StrongPassw0rd!123",
        )
        client = APIClient()
        client.force_authenticate(user)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "latest.json"
            path.write_text('{"quotes": {}, "health": {"status": "OK"}}')
            with override_settings(MARKETDATA_STATE_FILE=str(path)):
                response = client.get("/api/v1/marketdata/live/")
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json()["available"])
        with override_settings(MARKETDATA_STATE_FILE=str(Path(tmp) / "missing.json")):
            self.assertEqual(client.get("/api/v1/marketdata/live/").status_code, 503)
