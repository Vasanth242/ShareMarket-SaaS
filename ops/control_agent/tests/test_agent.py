"""Control protocol tests with a fake systemctl runner; no host action."""
from __future__ import annotations

import hashlib
import hmac
import json
import tempfile
import time
import unittest
from pathlib import Path

from control_agent.agent import (
    AgentConfig,
    ControlAgent,
    ControlError,
    NonceStore,
    PAPER_ACTIONS,
    ST_ACTIONS,
    canonical_json,
    sign_request,
    verify_request,
)


class FakeRunner:
    def __init__(self, config):
        self.config = config
        self.calls = []

    def status(self, unit):
        return {"ActiveState": "inactive", "MainPID": "0", "unit": unit}

    def action(self, action):
        self.calls.append(action)
        return {"status": "ok", "unit": self.config.actions[action]}


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = NonceStore(Path(self.tmp.name) / "nonce.db")
        self.key = b"test-key"
        self.config = AgentConfig("st", ST_ACTIONS)
        self.agent = ControlAgent(self.config, self.key, self.store, lambda c: FakeRunner(c))

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def request(self, action="start", payload=None, nonce="n1"):
        req = {
            "version": 1,
            "nonce": nonce,
            "expires_at": time.time() + 30,
            "correlation_id": "c1",
            "action": action,
            "payload": payload or {},
        }
        req["signature"] = sign_request(req, self.key, payload or {})
        return req

    def test_valid_request_runs_fixed_action(self):
        response = self.agent.handle(self.request("start"))
        self.assertEqual(response["status"], "ok")
        self.assertTrue(self.agent.runner.calls)

    def test_duplicate_nonce_rejected(self):
        req = self.request("start")
        self.agent.handle(req)
        with self.assertRaises(ControlError) as ctx:
            self.agent.handle(req)
        self.assertEqual(ctx.exception.code, "replay")

    def test_bad_signature_rejected(self):
        req = self.request("start")
        req["signature"] = "bad"
        with self.assertRaises(ControlError) as ctx:
            self.agent.handle(req)
        self.assertEqual(ctx.exception.code, "signature")

    def test_expired_rejected(self):
        req = self.request("start")
        req["expires_at"] = time.time() - 1
        req["signature"] = sign_request(req, self.key, {})
        with self.assertRaises(ControlError) as ctx:
            self.agent.handle(req)
        self.assertEqual(ctx.exception.code, "expired")

    def test_unknown_action_rejected(self):
        req = self.request("shell")
        req["signature"] = sign_request(req, self.key, {})
        with self.assertRaises(ControlError):
            self.agent.handle(req)

    def test_status_unit_allowlist(self):
        req = self.request("status", {"unit": "evil.service"})
        req["signature"] = sign_request(req, self.key, {"unit": "evil.service"})
        with self.assertRaises(ControlError) as ctx:
            self.agent.handle(req)
        self.assertEqual(ctx.exception.code, "unit_not_allowed")

    def test_paper_agent_has_no_st_actions(self):
        nonce2 = NonceStore(Path(self.tmp.name) / "nonce2.db")
        try:
            paper = ControlAgent(
                AgentConfig("paper", PAPER_ACTIONS),
                self.key,
                nonce2,
                lambda c: FakeRunner(c),
            )
            req = {
                "version": 1,
                "nonce": "n2",
                "expires_at": time.time() + 30,
                "correlation_id": "c2",
                "action": "stop_safe",
                "payload": {},
            }
            req["signature"] = sign_request(req, self.key, {})
            with self.assertRaises(ControlError):
                paper.handle(req)
        finally:
            nonce2.close()
