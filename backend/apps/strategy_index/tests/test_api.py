from __future__ import annotations

from apps.execution.models import PaperOrder
from apps.instances import services as instance_services
from apps.strategy_index.provider import CE_ID
from apps.strategy_index.tests.base import IndexTestCase
from apps.strategy_index.tests.factories import at, ce


class IndexApiTests(IndexTestCase):
    def payload(self, events, clock=None):
        return {
            "events": [
                {
                    "instrument_id": e.instrument_id,
                    "timestamp": e.timestamp.isoformat(),
                    "last_price": str(e.last_price),
                    "best_ask": str(e.best_ask) if e.best_ask is not None else None,
                    "sequence": e.sequence,
                }
                for e in events
            ],
            "at": clock.isoformat() if clock else None,
            "flush": True,
        }

    def test_replay_and_snapshot(self):
        instance = self.make_instance()
        instance_services.start_instance(instance)
        access = self.login_access("p8@example.com")
        response = self.client.post(
            f"/api/v1/strategy-index/instances/{instance.pk}/replay/",
            self.payload([ce(at(9, 16, 5), "171", ask="175")], clock=at(9, 16, 10)),
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertIn("ENTRY", [a["type"] for a in data["actions"]])
        self.assertEqual(data["strike"], "24050")
        self.assertEqual(data["reference"], "170")
        self.assertEqual(data["position"]["instrument_id"], CE_ID)
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 1)

        snapshot = self.client.get(
            f"/api/v1/strategy-index/instances/{instance.pk}/snapshot/",
            **self.auth(access),
        )
        self.assertEqual(snapshot.status_code, 200)
        self.assertIn("active_position", snapshot.json()["state"])

    def test_replay_requires_running_instance(self):
        instance = self.make_instance()
        access = self.login_access("p8@example.com")
        response = self.client.post(
            f"/api/v1/strategy-index/instances/{instance.pk}/replay/",
            self.payload([ce(at(9, 16, 5), "171", ask="175")], clock=at(9, 16, 10)),
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(response.status_code, 400)

    def test_replay_rejects_invalid_event(self):
        instance = self.make_instance()
        instance_services.start_instance(instance)
        access = self.login_access("p8@example.com")
        response = self.client.post(
            f"/api/v1/strategy-index/instances/{instance.pk}/replay/",
            {
                "events": [
                    {
                        "instrument_id": CE_ID,
                        "timestamp": at(9, 16).isoformat(),
                        "last_price": "0",
                    }
                ]
            },
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(PaperOrder.objects.filter(user=self.user).exists())

    def test_empty_events_with_clock_forces_exit(self):
        instance = self.make_instance()
        instance_services.start_instance(instance)
        access = self.login_access("p8@example.com")
        self.client.post(
            f"/api/v1/strategy-index/instances/{instance.pk}/replay/",
            self.payload([ce(at(9, 16, 5), "171", ask="175")], clock=at(9, 16, 10)),
            content_type="application/json",
            **self.auth(access),
        )
        response = self.client.post(
            f"/api/v1/strategy-index/instances/{instance.pk}/replay/",
            {"events": [], "at": at(15, 35).isoformat(), "flush": True},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn("EXIT", [a["type"] for a in response.json()["actions"]])

    def test_other_user_cannot_replay_or_snapshot(self):
        instance = self.make_instance()
        instance_services.start_instance(instance)
        access = self.login_access("p8other@example.com")
        replay = self.client.post(
            f"/api/v1/strategy-index/instances/{instance.pk}/replay/",
            self.payload([ce(at(9, 16, 5), "171", ask="175")], clock=at(9, 16, 10)),
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(replay.status_code, 404)
        snapshot = self.client.get(
            f"/api/v1/strategy-index/instances/{instance.pk}/snapshot/",
            **self.auth(access),
        )
        self.assertEqual(snapshot.status_code, 404)
