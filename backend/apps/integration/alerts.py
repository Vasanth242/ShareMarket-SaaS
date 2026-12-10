"""Sanitized alert helpers for integration failures."""
from __future__ import annotations

import hashlib

from apps.notifications.services import notify_once

from .models import ExternalService, IntegrationEndpoint


def notify_ingest_failure(endpoint: IntegrationEndpoint, error: Exception | str) -> int:
    """Notify each service owner once per distinct ingestion error.

    The message is the validation message (already safe); no payload, path or
    credential is included.
    """
    message = str(error)[:255]
    digest = hashlib.sha256(message.encode("utf-8")).hexdigest()[:16]
    services = ExternalService.objects.filter(endpoint=endpoint).select_related("owner")
    notified = 0
    for service in services:
        event = notify_once(
            event_type="integration.snapshot.ingest_failed",
            dedupe_key=f"{endpoint.pk}:{digest}",
            title=f"Snapshot ingestion failed: {endpoint.name}",
            body=message,
            severity="ERROR",
            user=service.owner,
            metadata={"endpoint": endpoint.name, "service_id": str(service.pk)},
        )
        if event is not None:
            notified += 1
    return notified
