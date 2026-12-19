"""Runtime and manual-close API tests; no real process is launched."""
from __future__ import annotations

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from django.test import override_settings

from apps.accounts.tests.base import seed_rbac
from apps.audit.models import AuditRecord
from apps.index_paper.ingest import apply_event
from apps.index_paper.models import (
    IndexPaperManualCloseRequest,
)
from apps.index_paper.runtime import sync_manual_close_results
from apps.permissions.services import assign_role

User = get_user_model()


class RuntimeApiTests(TestCase):
    def setUp(self):
        cache.clear()
        seed_rbac()
        self.user = User.objects.create_user(
            username="paper-operator@example.com",
            email="paper-operator@example.com",
            password="StrongPassw0rd!123",
        )
        assign_role(self.user, "user")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_runtime_status(self):
        response = self.client.get("/api/v1/index-paper/runtime/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["name"], "index-avg-paper")

    def test_runtime_requires_authentication(self):
        response = APIClient().get("/api/v1/index-paper/runtime/")
        self.assertIn(response.status_code, (401, 403))

    def test_manual_close_requires_paper_permission(self):
        unauthorized = User.objects.create_user(
            username="no-paper@example.com", password="StrongPassw0rd!123"
        )
        client = APIClient()
        client.force_authenticate(unauthorized)
        response = client.post(
            "/api/v1/index-paper/positions/anything/manual-close/",
            {
                "confirm": "CLOSE PAPER POSITION",
                "price": 1,
                "reason": "test",
                "idempotency_key": "denied",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_start_requires_confirmation_and_is_blocked_without_command(self):
        self.assertEqual(
            self.client.post(
                "/api/v1/index-paper/runtime/start/", {}, format="json"
            ).status_code,
            400,
        )
        response = self.client.post(
            "/api/v1/index-paper/runtime/start/",
            {"confirm": "START INDEX-AVG PAPER"},
            format="json",
        )
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["status"], "BLOCKED")

    @override_settings(INDEX_AVG_MANAGED_BY_SYSTEMD=True)
    def test_systemd_managed_runtime_blocks_direct_popen_start(self):
        response = self.client.post(
            "/api/v1/index-paper/runtime/start/",
            {"confirm": "START INDEX-AVG PAPER"},
            format="json",
        )
        self.assertEqual(response.status_code, 503)
        self.assertIn("systemd-managed", response.json()["error"])

    def test_manual_close_is_audited_pending_runtime_and_idempotent(self):
        now = timezone.now()
        apply_event(
            {
                "event_id": "runtime-position-1",
                "event_type": "POSITION_SNAPSHOT",
                "symbol": "NIFTY24DEC24050CE",
                "side": "CE",
                "status": "OPEN",
                "timestamp_utc": now.isoformat(),
                "trading_date": now.date().isoformat(),
                "position_id": "indexavg:NIFTY:runtime-1",
                "provenance": "paper_simulated",
                "payload": {
                    "quantity": 50,
                    "remaining_quantity": 50,
                    "entry_price": 175,
                    "stop_price": 150,
                },
            },
            owner=self.user,
        )
        body = {
            "confirm": "CLOSE PAPER POSITION",
            "price": 180,
            "reason": "operator close",
            "idempotency_key": "manual-1",
        }
        response = self.client.post(
            "/api/v1/index-paper/positions/indexavg:NIFTY:runtime-1/manual-close/",
            body,
            format="json",
        )
        self.assertEqual(response.status_code, 202)
        self.assertFalse(response.json()["executed"])
        self.assertEqual(IndexPaperManualCloseRequest.objects.count(), 1)
        self.assertTrue(
            AuditRecord.objects.filter(event="index_paper.manual_close.requested").exists()
        )
        again = self.client.post(
            "/api/v1/index-paper/positions/indexavg:NIFTY:runtime-1/manual-close/",
            body,
            format="json",
        )
        self.assertEqual(again.status_code, 200)
        self.assertTrue(again.json()["idempotent"])
        self.assertEqual(IndexPaperManualCloseRequest.objects.count(), 1)

    @override_settings(INDEX_AVG_CONTROL_DIR="")
    def test_result_file_completes_request(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            request = IndexPaperManualCloseRequest.objects.create(
                position_id="indexavg:NIFTY:result-1",
                price=180,
                reason="operator",
                operator=self.user,
                idempotency_key="result-1",
                status=IndexPaperManualCloseRequest.Status.PENDING_RUNTIME,
            )
            Path(tmp, f"result-{request.id}.json").write_text(
                '{"request_id":"%s","status":"COMPLETED","trade_id":"t1"}'
                % request.id,
                encoding="utf-8",
            )
            with override_settings(INDEX_AVG_CONTROL_DIR=tmp):
                self.assertEqual(sync_manual_close_results(), 1)
            request.refresh_from_db()
            self.assertEqual(
                request.status, IndexPaperManualCloseRequest.Status.COMPLETED
            )
            self.assertTrue(
                AuditRecord.objects.filter(
                    event="index_paper.manual_close.completed"
                ).exists()
            )
