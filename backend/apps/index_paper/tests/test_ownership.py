"""Ownership and cross-user isolation for Index Paper APIs/controls."""
from __future__ import annotations

import uuid

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.tests.base import seed_rbac
from apps.index_paper.ingest import apply_event
from apps.index_paper.models import (
    IndexPaperPosition,
    IndexPaperRuntimeState,
)
from apps.permissions.services import assign_role

User = get_user_model()


def paper_event(position_id, trade_id=None, **overrides):
    now = timezone.now()
    event_type = "TRADE_CLOSED" if trade_id else "POSITION_SNAPSHOT"
    payload = {
        "quantity": 50,
        "remaining_quantity": 50,
        "entry_price": 175,
        "stop_price": 150,
    }
    if trade_id:
        payload.update(
            {
                "trade_id": trade_id,
                "exit_price": 185,
                "realized_pnl": 500,
                "exit_reason": "TRAILING_SL",
                "closed_at": now.isoformat(),
            }
        )
    data = {
        "event_id": uuid.uuid4().hex,
        "event_type": event_type,
        "symbol": "NIFTYTESTCE",
        "side": "CE",
        "status": "CLOSED" if trade_id else "OPEN",
        "timestamp_utc": now.isoformat(),
        "trading_date": now.date().isoformat(),
        "position_id": position_id,
        "provenance": "paper_simulated",
        "payload": payload,
    }
    data.update(overrides)
    return data


class IndexPaperOwnershipTests(TestCase):
    def setUp(self):
        cache.clear()
        seed_rbac()
        self.user_a = User.objects.create_user(
            username="owner-a@example.com",
            email="owner-a@example.com",
            password="StrongPassw0rd!123",
        )
        self.user_b = User.objects.create_user(
            username="owner-b@example.com",
            email="owner-b@example.com",
            password="StrongPassw0rd!123",
        )
        assign_role(self.user_a, "user")
        assign_role(self.user_b, "user")
        apply_event(
            paper_event("owner:A:open"),
            owner=self.user_a,
        )
        apply_event(
            paper_event("owner:B:open"),
            owner=self.user_b,
        )
        apply_event(
            paper_event("owner:A:closed", trade_id="trade-A"),
            owner=self.user_a,
        )
        apply_event(
            paper_event("owner:B:closed", trade_id="trade-B"),
            owner=self.user_b,
        )
        self.client_a = APIClient()
        self.client_a.force_authenticate(self.user_a)
        self.client_b = APIClient()
        self.client_b.force_authenticate(self.user_b)

    def test_positions_and_trades_are_scoped_to_owner(self):
        positions = self.client_a.get(
            "/api/v1/index-paper/positions/?include_closed=1"
        ).json()["results"]
        position_ids = {row["position_id"] for row in positions}
        self.assertIn("owner:A:open", position_ids)
        self.assertNotIn("owner:B:open", position_ids)
        self.assertTrue(all(value.startswith("owner:A:") for value in position_ids))
        trades = self.client_a.get("/api/v1/index-paper/trades/").json()["results"]
        self.assertEqual({row["trade_id"] for row in trades}, {"trade-A"})
        self.assertEqual(
            self.client_b.get("/api/v1/index-paper/trades/").json()["results"][0][
                "trade_id"
            ],
            "trade-B",
        )

    def test_overview_is_scoped(self):
        body = self.client_a.get("/api/v1/index-paper/overview/").json()
        self.assertEqual(body["open_positions"], 1)
        self.assertEqual(body["closed_trades_today"], 1)
        self.assertEqual(body["realized_pnl"], "500.0000")

    def test_cannot_manual_close_another_users_position(self):
        response = self.client_a.post(
            "/api/v1/index-paper/positions/owner:B:open/manual-close/",
            {
                "confirm": "CLOSE PAPER POSITION",
                "price": 180,
                "reason": "cross-user attempt",
                "idempotency_key": "cross-1",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 404)
        self.assertTrue(
            IndexPaperPosition.objects.filter(
                position_id="owner:B:open", status="OPEN"
            ).exists()
        )

    def test_runtime_controls_are_scoped_to_owner(self):
        state, _ = IndexPaperRuntimeState.objects.get_or_create(
            name="index-avg-paper"
        )
        state.owner = self.user_a
        state.save(update_fields=["owner"])
        self.assertEqual(
            self.client_a.get("/api/v1/index-paper/runtime/").status_code, 200
        )
        self.assertEqual(
            self.client_b.get("/api/v1/index-paper/runtime/").status_code, 403
        )
        response = self.client_b.post(
            "/api/v1/index-paper/runtime/stop/",
            {"confirm": "STOP INDEX-AVG PAPER"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
