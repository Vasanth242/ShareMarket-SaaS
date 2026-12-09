"""Audit integration point.

Phase 8 adds a persistent AuditRecord store. This helper now logs AND best-effort
persists (never letting an audit failure break the primary operation). Callers keep
the same signature used in earlier phases.
"""
from __future__ import annotations

import logging

logger = logging.getLogger("apps.audit")


def audit(event: str, *, actor=None, target: str = "", **meta) -> None:
    actor_id = getattr(actor, "pk", None)
    logger.info(
        "audit event=%s actor=%s target=%s meta=%s",
        event,
        actor_id,
        target or "-",
        meta or "-",
    )
    try:
        from apps.audit.services import record

        record(
            event=event,
            actor=actor,
            resource_type=str(meta.pop("resource_type", "")) if isinstance(meta, dict) else "",
            resource_id=str(target or ""),
            metadata=dict(meta),
            outcome=str(meta.get("outcome", "SUCCESS")) if isinstance(meta, dict) else "SUCCESS",
        )
    except Exception:  # audit must never break the operation
        logger.exception("Persistent audit write failed for event=%s", event)
