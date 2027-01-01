from __future__ import annotations

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.notifications.models import NotificationEvent


class NotificationCentreTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(
            username="centre@example.com",
            email="centre@example.com",
            password="StrongPassw0rd!123",
        )
        self.other = User.objects.create_user(
            username="other-centre@example.com",
            email="other-centre@example.com",
            password="StrongPassw0rd!123",
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        NotificationEvent.objects.create(
            user=self.user,
            event_type="index_st.entry",
            strategy_slug="index-st-paper",
            strategy_name="Index-ST",
            trading_mode="PAPER",
            severity="SUCCESS",
            title="Index ST entry",
        )
        NotificationEvent.objects.create(
            user=self.user,
            event_type="st.entry_filled",
            strategy_slug="st-daily-touch",
            strategy_name="ST Daily Touch",
            trading_mode="LIVE",
            severity="INFO",
            title="ST entry",
        )
        NotificationEvent.objects.create(
            user=self.other,
            event_type="index_st.entry",
            strategy_slug="index-st-paper",
            strategy_name="Index-ST",
            trading_mode="PAPER",
            title="Private other",
        )

    def test_strategy_mode_and_severity_filters(self):
        response = self.client.get(
            "/api/v1/notifications/?strategy=index-st-paper&mode=PAPER&severity=SUCCESS"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 1)
        self.assertEqual(response.json()[0]["strategy_name"], "Index-ST")

    def test_paged_response_and_unread_count_exclude_other_users(self):
        response = self.client.get("/api/v1/notifications/?page=1&page_size=1")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["count"], 2)
        self.assertEqual(body["unread_count"], 2)
        self.assertEqual(len(body["results"]), 1)
        unread = self.client.get("/api/v1/notifications/unread-count/")
        self.assertEqual(unread.json()["count"], 2)

    def test_mark_read_scoped_to_owner(self):
        event = NotificationEvent.objects.get(title="Index ST entry")
        response = self.client.post(
            f"/api/v1/notifications/{event.pk}/read/", {}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        event.refresh_from_db()
        self.assertTrue(event.is_read)
        other = NotificationEvent.objects.get(title="Private other")
        denied = self.client.post(
            f"/api/v1/notifications/{other.pk}/read/", {}, format="json"
        )
        self.assertEqual(denied.status_code, 404)
