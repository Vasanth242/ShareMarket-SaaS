from __future__ import annotations

from apps.core.tests.phase8_base import Phase8TestCase
from apps.notifications.models import NotificationEvent
from apps.notifications.services import InMemoryNotificationChannel, notify


class NotificationServiceTests(Phase8TestCase):
    def test_notify_creates_event_and_dispatches(self):
        channel = InMemoryNotificationChannel()
        event = notify(
            event_type="test.event",
            title="Hello",
            body="World",
            severity="INFO",
            user=self.user,
            channels=[channel],
        )
        self.assertEqual(event.user_id, self.user.pk)
        self.assertEqual(len(channel.sent), 1)
        self.assertEqual(channel.sent[0].pk, event.pk)

    def test_api_scoped_and_mark_read(self):
        mine = notify(event_type="a", title="mine", user=self.user)
        notify(event_type="b", title="theirs", user=self.other)
        access = self.login_access("p8@example.com")
        listed = self.client.get("/api/v1/notifications/", **self.auth(access)).json()
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["title"], "mine")
        read = self.client.post(
            f"/api/v1/notifications/{mine.pk}/read/",
            {},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(read.status_code, 200)
        self.assertTrue(read.json()["is_read"])

    def test_cannot_read_other_users_notification(self):
        theirs = notify(event_type="b", title="theirs", user=self.other)
        access = self.login_access("p8@example.com")
        resp = self.client.post(
            f"/api/v1/notifications/{theirs.pk}/read/",
            {},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 404)

    def test_requires_auth(self):
        self.assertEqual(self.client.get("/api/v1/notifications/").status_code, 401)
