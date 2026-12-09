from __future__ import annotations

from apps.audit.models import AuditRecord
from apps.audit.services import record
from apps.core.audit import audit as core_audit
from apps.core.tests.phase8_base import Phase8TestCase


class AuditServiceTests(Phase8TestCase):
    def test_record_persists(self):
        rec = record(
            event="test.event",
            actor=self.user,
            user=self.user,
            resource_type="Thing",
            resource_id="42",
            correlation_id="corr-1",
            outcome="SUCCESS",
            reason="because",
            metadata={"k": "v"},
        )
        self.assertEqual(rec.event, "test.event")
        self.assertEqual(rec.actor_id, self.user.pk)
        self.assertEqual(rec.correlation_id, "corr-1")

    def test_sensitive_metadata_scrubbed(self):
        rec = record(
            event="test.secret",
            actor=self.user,
            metadata={
                "password": "hunter2",
                "api_secret": "topsecret",
                "access_token": "abc",
                "note": "ok",
            },
        )
        self.assertEqual(rec.metadata["password"], "***redacted***")
        self.assertEqual(rec.metadata["api_secret"], "***redacted***")
        self.assertEqual(rec.metadata["access_token"], "***redacted***")
        self.assertEqual(rec.metadata["note"], "ok")

    def test_core_audit_writes_persistent_record(self):
        core_audit("legacy.event", actor=self.user, target="123")
        self.assertTrue(AuditRecord.objects.filter(event="legacy.event").exists())


class AuditApiTests(Phase8TestCase):
    def test_requires_auth(self):
        self.assertEqual(self.client.get("/api/v1/audit/").status_code, 401)

    def test_normal_user_forbidden(self):
        access = self.login_access("p8@example.com")
        self.assertEqual(self.client.get("/api/v1/audit/", **self.auth(access)).status_code, 403)

    def test_admin_can_read(self):
        record(event="x.y", actor=self.user)
        access = self.login_access("p8admin@example.com")
        resp = self.client.get("/api/v1/audit/", **self.auth(access))
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json())

    def test_audit_read_only(self):
        access = self.login_access("p8admin@example.com")
        resp = self.client.patch(
            "/api/v1/audit/", {}, content_type="application/json", **self.auth(access)
        )
        self.assertEqual(resp.status_code, 405)
