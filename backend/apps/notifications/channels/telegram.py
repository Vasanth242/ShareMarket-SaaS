"""Telegram Bot API channel.

The token is read from settings/environment and is never included in errors,
logs or model fields. HTTP 5xx and ambiguous post-request failures are marked
uncertain so the outbox does not blindly retry a message that may have arrived.
"""
from __future__ import annotations

import http.client
import json
import socket
import ssl
import time
from dataclasses import dataclass
from typing import Optional

from django.conf import settings


@dataclass
class NotificationSendError(Exception):
    code: str
    http_status: Optional[int] = None
    uncertain: bool = False
    permanent: bool = False

    def __str__(self) -> str:
        return self.code


class TelegramNotificationChannel:
    def __init__(self, transport=None):
        self._transport = transport

    def _text(self, event) -> str:
        body = event.body.strip()
        return f"{event.title}\n\n{body}" if body else event.title

    def send(self, event) -> Optional[str]:
        token = getattr(settings, "TELEGRAM_BOT_TOKEN", "")
        chat_id = getattr(settings, "TELEGRAM_CHAT_ID", "")
        if not token or not chat_id:
            raise NotificationSendError("not_configured", permanent=True)
        text = self._text(event)
        if self._transport is not None:
            result = self._transport(token, chat_id, text)
            return self._message_id(result)

        timeout = getattr(settings, "TELEGRAM_TOTAL_TIMEOUT", 10)
        connect_timeout = getattr(settings, "TELEGRAM_CONNECT_TIMEOUT", 3)
        read_timeout = getattr(settings, "TELEGRAM_READ_TIMEOUT", 7)
        deadline = time.monotonic() + timeout
        connection = http.client.HTTPSConnection(
            "api.telegram.org",
            timeout=connect_timeout,
            context=ssl.create_default_context(),
        )
        try:
            try:
                connection.connect()
            except (socket.timeout, TimeoutError):
                raise NotificationSendError("connect_timeout")
            except OSError:
                raise NotificationSendError("connect_failure")
            remaining = max(0.1, min(read_timeout, deadline - time.monotonic()))
            connection.sock.settimeout(remaining)
            payload = json.dumps(
                {"chat_id": chat_id, "text": text, "disable_web_page_preview": True}
            ).encode("utf-8")
            try:
                connection.request(
                    "POST",
                    f"/bot{token}/sendMessage",
                    body=payload,
                    headers={"Content-Type": "application/json"},
                )
                response = connection.getresponse()
                raw = response.read()
            except (socket.timeout, TimeoutError):
                raise NotificationSendError("response_timeout", uncertain=True)
            except (ConnectionError, OSError):
                raise NotificationSendError("connection_reset", uncertain=True)

            status = response.status
            if 200 <= status < 300:
                try:
                    data = json.loads(raw.decode("utf-8"))
                    return str(data["result"]["message_id"])
                except (KeyError, TypeError, ValueError):
                    raise NotificationSendError("invalid_success_response", uncertain=True)
            if status == 429:
                try:
                    retry_after = int(
                        json.loads(raw.decode("utf-8"))["parameters"]["retry_after"]
                    )
                except Exception:
                    retry_after = 5
                raise NotificationSendError(
                    f"rate_limited_{min(retry_after, 3600)}", http_status=status
                )
            if 400 <= status < 500:
                raise NotificationSendError(
                    f"http_{status}", http_status=status, permanent=True
                )
            # 5xx: the provider may have accepted before erroring. Never retry
            # automatically.
            raise NotificationSendError(
                f"http_{status}", http_status=status, uncertain=True
            )
        finally:
            try:
                connection.close()
            except Exception:
                pass

    @staticmethod
    def _message_id(result) -> Optional[str]:
        if isinstance(result, dict):
            value = result.get("result", {}).get("message_id")
            return str(value) if value is not None else None
        return None
