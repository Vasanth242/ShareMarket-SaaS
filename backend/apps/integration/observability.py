"""Read-only observability for the externally executed ST strategy.

The ST plugin's LIVE runtime does not trade. It only reports integration health and
what the adapter has published. All command capabilities remain disabled.
"""
from __future__ import annotations

from pathlib import Path

from .adapter_bridge import SnapshotLoadError, load_latest
from .services import freshness


def _default_endpoint():
    from .models import IntegrationEndpoint

    return (
        IntegrationEndpoint.objects.filter(is_enabled=True).order_by("name").first()
    )


def integration_status(endpoint=None, spool_dir: Path | None = None) -> dict:
    """Return a safe, read-only status summary for the LIVE external strategy."""
    from .models import ExternalOrder, ExternalPosition, IntegrationSnapshot

    endpoint = endpoint or _default_endpoint()
    if endpoint is None:
        return {
            "strategy_id": "st-daily-touch",
            "execution_mode": "LIVE",
            "integration": "NOT_CONFIGURED",
            "freshness": "UNKNOWN",
            "last_snapshot_at_utc": None,
            "positions": 0,
            "open_positions": 0,
            "orders": 0,
            "unprotected_positions": 0,
            "commands_enabled": False,
        }

    snapshot = (
        IntegrationSnapshot.objects.filter(endpoint=endpoint, accepted=True)
        .order_by("-sequence")
        .first()
    )
    positions = ExternalPosition.objects.filter(endpoint=endpoint)
    open_positions = positions.filter(position_status="OPEN")
    return {
        "strategy_id": "st-daily-touch",
        "execution_mode": "LIVE",
        "integration": "OK" if snapshot is not None else "NEVER_RECEIVED",
        "freshness": freshness(snapshot),
        "last_snapshot_at_utc": snapshot.captured_at.isoformat() if snapshot else None,
        "sequence": snapshot.sequence if snapshot else None,
        "positions": positions.count(),
        "open_positions": open_positions.count(),
        "orders": ExternalOrder.objects.filter(endpoint=endpoint).count(),
        "unprotected_positions": positions.filter(protection_state="UNPROTECTED").count(),
        "commands_enabled": False,
    }


def spool_status(spool_dir: Path | None = None) -> dict:
    """Report whether the adapter has published a readable snapshot."""
    try:
        pointer, payload = load_latest(spool_dir)
    except SnapshotLoadError as exc:
        return {"available": False, "reason": str(exc)}
    return {
        "available": True,
        "sequence": pointer.get("sequence"),
        "snapshot_id": pointer.get("snapshot_id"),
        "captured_at_utc": payload.get("captured_at_utc"),
        "positions": len(payload.get("positions") or []),
        "degraded": payload.get("degraded") or [],
    }
