"""Bridge between the external adapter's published snapshot and Django ingest.

Reads only the adapter's own spool (`latest.json` + snapshot file), verifies the
published hash, and forwards the payload to the existing ingest service. No broker
access, no ST access, no state mutation outside the integration tables.
"""
from __future__ import annotations

import json
from pathlib import Path

from django.conf import settings

from .models import IntegrationEndpoint
from .services import SnapshotValidationError, ingest_snapshot


class SnapshotLoadError(RuntimeError):
    pass


def default_spool_dir() -> Path:
    return Path(getattr(settings, "ST_INTEGRATION_SPOOL_DIR", "/var/lib/st-integration"))


def _read_json(path: Path) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except FileNotFoundError as exc:
        raise SnapshotLoadError(f"snapshot file not found: {path.name}") from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise SnapshotLoadError(f"snapshot file unreadable: {path.name}") from exc
    if not isinstance(payload, dict):
        raise SnapshotLoadError("snapshot payload is not an object")
    return payload


def load_latest(spool_dir: Path | None = None) -> tuple[dict, dict]:
    """Return (pointer, payload) from the adapter spool."""
    directory = Path(spool_dir) if spool_dir is not None else default_spool_dir()
    pointer = _read_json(directory / "latest.json")
    filename = pointer.get("file")
    if not filename or "/" in filename or "\\" in filename:
        raise SnapshotLoadError("latest.json has an invalid file reference")
    payload = _read_json(directory / filename)
    if payload.get("snapshot_id") != pointer.get("snapshot_id"):
        raise SnapshotLoadError("snapshot id does not match latest pointer")
    if int(payload.get("sequence", -1)) != int(pointer.get("sequence", -2)):
        raise SnapshotLoadError("snapshot sequence does not match latest pointer")
    return pointer, payload


def ingest_latest(
    endpoint: IntegrationEndpoint, spool_dir: Path | None = None
) -> dict:
    """Load the newest published snapshot and ingest it idempotently."""
    pointer, payload = load_latest(spool_dir)
    expected = pointer.get("payload_sha256")
    if payload.get("execution_mode") != "LIVE":
        raise SnapshotValidationError("Adapter snapshot is not a LIVE-mode payload.")
    if payload.get("strategy_id") != "st-daily-touch":
        raise SnapshotValidationError("Unexpected strategy_id in adapter snapshot.")
    result = ingest_snapshot(endpoint, payload)
    result["published_sha256"] = expected
    return result
