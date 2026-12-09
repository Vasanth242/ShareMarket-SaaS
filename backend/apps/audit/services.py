"""Audit service: persists events, scrubs sensitive metadata keys."""
from __future__ import annotations

from typing import Any

from .models import AuditRecord

_SENSITIVE_KEY_FRAGMENTS = (
    "password",
    "secret",
    "token",
    "api_key",
    "apikey",
    "credential",
    "private_key",
)


def _scrub(value: Any) -> Any:
    if isinstance(value, dict):
        cleaned = {}
        for key, item in value.items():
            key_lower = str(key).lower()
            if any(frag in key_lower for frag in _SENSITIVE_KEY_FRAGMENTS):
                cleaned[key] = "***redacted***"
            else:
                cleaned[key] = _scrub(item)
        return cleaned
    if isinstance(value, (list, tuple)):
        return [_scrub(item) for item in value]
    return value


def record(
    *,
    event: str,
    actor=None,
    user=None,
    resource_type: str = "",
    resource_id: str = "",
    outcome: str = "SUCCESS",
    reason: str = "",
    correlation_id: str = "",
    metadata: dict | None = None,
) -> AuditRecord:
    actor_user = actor if getattr(actor, "is_authenticated", False) else None
    target_user = user if getattr(user, "is_authenticated", False) else None
    return AuditRecord.objects.create(
        actor=actor_user,
        user=target_user,
        event=str(event)[:100],
        resource_type=str(resource_type)[:64],
        resource_id=str(resource_id)[:64],
        outcome=str(outcome)[:20],
        reason=str(reason),
        correlation_id=str(correlation_id or "")[:64],
        metadata=_scrub(metadata or {}),
    )
