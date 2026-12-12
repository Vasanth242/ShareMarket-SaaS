"""Fixed-action ST/PAPER control protocol. No arbitrary shell commands."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import socket
import sqlite3
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, Optional

PROTOCOL_VERSION = 1
MAX_REQUEST_BYTES = 16_384
DEFAULT_TIMEOUT = 30

ST_ACTIONS = {
    "start": "st-trader.service",
    "stop_safe": "st-trader.service",
    "emergency_stop": "st-trader.service",
    "reconcile": "st-reconcile.service",
}
PAPER_ACTIONS = {
    "start": "index-paper.service",
    "stop": "index-paper.service",
    "start_feed": "index-paper-feed.service",
    "stop_feed": "index-paper-feed.service",
}

SHOW_ST = (
    "ActiveState,SubState,MainPID,ControlGroup,ActiveEnterTimestamp,"
    "ActiveExitTimestamp,Result,ExecMainStatus"
)
SHOW_PAPER = SHOW_ST


class ControlError(RuntimeError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def canonical_json(value: Dict) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


def request_signing_text(request: Dict, payload_hash: str) -> str:
    return "|".join(
        [
            str(request.get("version")),
            str(request.get("nonce")),
            str(request.get("expires_at")),
            str(request.get("correlation_id")),
            str(request.get("action")),
            payload_hash,
        ]
    )


def sign_request(request: Dict, key: bytes, payload: Optional[Dict] = None) -> str:
    payload_hash = hashlib.sha256(canonical_json(payload or {})).hexdigest()
    return hmac.new(
        key, request_signing_text(request, payload_hash).encode("utf-8"), hashlib.sha256
    ).hexdigest()


class NonceStore:
    def __init__(self, path: str | Path):
        self.conn = sqlite3.connect(str(path), timeout=5)
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS nonces (nonce TEXT PRIMARY KEY, expires_at REAL NOT NULL)"
        )
        self.conn.commit()

    def accept(self, nonce: str, expires_at: float, now: Optional[float] = None) -> bool:
        now = time.time() if now is None else now
        with self.conn:
            self.conn.execute("DELETE FROM nonces WHERE expires_at < ?", (now,))
            try:
                self.conn.execute(
                    "INSERT INTO nonces(nonce, expires_at) VALUES(?,?)",
                    (nonce, expires_at),
                )
            except sqlite3.IntegrityError:
                return False
        return True

    def close(self):
        self.conn.close()


@dataclass
class AgentConfig:
    name: str
    actions: Dict[str, str]
    systemctl: str = "/bin/systemctl"
    timeout: int = DEFAULT_TIMEOUT


class SystemctlRunner:
    def __init__(self, config: AgentConfig):
        self.config = config

    def _run(self, args, timeout=None):
        return subprocess.run(
            [self.config.systemctl, *args],
            capture_output=True,
            text=True,
            timeout=timeout or self.config.timeout,
            check=False,
        )

    def action(self, action: str) -> Dict:
        unit = self.config.actions.get(action)
        if not unit:
            raise ControlError("action_not_allowed")
        if action in ("start", "stop_safe", "emergency_stop", "reconcile"):
            args = ["start" if action in ("start", "reconcile") else "stop", unit]
        elif action == "stop":
            args = ["stop", unit]
        elif action in ("start_feed", "stop_feed"):
            args = ["start" if action == "start_feed" else "stop", unit]
        else:
            raise ControlError("unsupported_action")
        try:
            result = self._run(args)
        except subprocess.TimeoutExpired:
            # A killed client does not cancel the systemd job.
            return {
                "status": "timeout_unverified",
                "unit": unit,
                "state": self.status(unit),
            }
        state = self.status(unit)
        return {
            "status": "ok" if result.returncode == 0 else "failed",
            "unit": unit,
            "returncode": result.returncode,
            "state": state,
        }

    def status(self, unit: str) -> Dict:
        try:
            result = self._run(
                [
                    "show",
                    unit,
                    "--no-pager",
                    "--property=" + SHOW_ST if unit == "st-trader.service" else "--property=" + SHOW_PAPER,
                ]
            )
        except subprocess.TimeoutExpired:
            return {"error": "status_timeout"}
        values = {}
        for line in result.stdout.splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                values[key] = value
        return values

    def verify(self, action: str, unit: str) -> Dict:
        state = self.status(unit)
        return {"action": action, "unit": unit, "state": state}


def verify_request(
    request: Dict,
    *,
    key: bytes,
    nonce_store: NonceStore,
    now: Optional[float] = None,
) -> Dict:
    now = time.time() if now is None else now
    required = {"version", "nonce", "expires_at", "correlation_id", "action", "signature"}
    if set(request) - {"payload"} != required:
        raise ControlError("schema")
    if request["version"] != PROTOCOL_VERSION:
        raise ControlError("version")
    try:
        expires_at = float(request["expires_at"])
    except (TypeError, ValueError):
        raise ControlError("expiry")
    if expires_at < now or expires_at > now + 60:
        raise ControlError("expired")
    payload = request.get("payload") or {}
    payload_hash = hashlib.sha256(canonical_json(payload)).hexdigest()
    expected = hmac.new(
        key, request_signing_text(request, payload_hash).encode("utf-8"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(expected, str(request.get("signature", ""))):
        raise ControlError("signature")
    if not nonce_store.accept(str(request["nonce"]), expires_at, now):
        raise ControlError("replay")
    return payload


def parse_timestamp(value: str) -> Optional[datetime]:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


class ControlAgent:
    def __init__(
        self,
        config: AgentConfig,
        key: bytes,
        nonce_store: NonceStore,
        runner_factory: Callable[[AgentConfig], SystemctlRunner] = SystemctlRunner,
    ):
        self.config = config
        self.key = key
        self.nonce_store = nonce_store
        self.runner = runner_factory(config)

    def handle(self, request: Dict) -> Dict:
        payload = verify_request(
            request, key=self.key, nonce_store=self.nonce_store
        )
        action = request["action"]
        if action == "status":
            unit = payload.get("unit")
            if unit not in self.config.actions.values():
                raise ControlError("unit_not_allowed")
            return {"status": "ok", "action": action, "unit": unit, "state": self.runner.status(unit)}
        if action == "health_check":
            return {
                "status": "ok",
                "action": action,
                "units": {
                    unit: self.runner.status(unit)
                    for unit in sorted(set(self.config.actions.values()))
                },
            }
        if action not in self.config.actions:
            raise ControlError("action_not_allowed")
        result = self.runner.action(action)
        return {"action": action, **result}


def serve_unix_socket(agent: ControlAgent, socket_path: str, group_gid: Optional[int] = None):
    path = Path(socket_path)
    if path.exists():
        path.unlink()
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(str(path))
    if group_gid is not None:
        os.chown(path, -1, group_gid)
    os.chmod(path, 0o660)
    server.listen(16)
    while True:
        conn, _ = server.accept()
        try:
            raw = conn.recv(MAX_REQUEST_BYTES)
            request = json.loads(raw.decode("utf-8"))
            response = agent.handle(request)
        except Exception as exc:
            response = {"status": "error", "code": getattr(exc, "code", "invalid_request")}
        conn.sendall(canonical_json(response) + b"\n")
        conn.close()
