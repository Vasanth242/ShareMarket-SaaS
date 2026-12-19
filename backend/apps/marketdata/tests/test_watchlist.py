"""Watchlist ownership and API tests."""
from __future__ import annotations

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.marketdata.models import MarketWatchlist


class WatchlistTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.a = User.objects.create_user(username="watch-a@example.com", email="watch-a@example.com")
        self.b = User.objects.create_user(username="watch-b@example.com", email="watch-b@example.com")
        self.client = APIClient()
        self.client.force_authenticate(self.a)

    def test_add_list_and_remove(self):
        response = self.client.post(
            "/api/v1/marketdata/watchlist/",
            {"instrument_id": "NSE:DEMO-EQ"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.client.get("/api/v1/marketdata/watchlist/").json()[0]["instrument_id"], "NSE:DEMO-EQ")
        again = self.client.post(
            "/api/v1/marketdata/watchlist/",
            {"instrument_id": "NSE:DEMO-EQ"},
            format="json",
        )
        self.assertEqual(again.status_code, 200)
        self.assertEqual(MarketWatchlist.objects.count(), 1)
        pk = response.json()["id"]
        self.assertEqual(self.client.delete(f"/api/v1/marketdata/watchlist/{pk}/").status_code, 204)

    def test_other_user_cannot_remove(self):
        row = MarketWatchlist.objects.create(user=self.a, instrument_id="NSE:DEMO-EQ")
        other = APIClient()
        other.force_authenticate(self.b)
        self.assertEqual(
            other.delete(f"/api/v1/marketdata/watchlist/{row.id}/").status_code,
            404,
        )
