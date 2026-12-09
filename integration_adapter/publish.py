"""Atomic snapshot publication with integrity metadata.

Writes only inside the adapter's own spool directory. Never touches ST files.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path


class PublicationError(RuntimeError):
    pass


def canonical_sha256(payload: dict) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def next_sequence(spool_dir: Path) -> int:
    """Derive the next monotonic sequence from existing spool files."""
    highest = 0
    try:
        for entry in os.scandir(spool_dir):
            name = entry.name
            if not name.startswith("snapshot-") or not name.endswith(".json"):
                continue
            try:
                highest = max(highest, int(name[len("snapshot-") : -len(".json")]))
            except ValueError:
                continue
    except FileNotFoundError:
        return 1
    return highest + 1


def publish(spool_dir: Path, payload: dict) -> tuple[Path, str]:
    """Atomically publish a snapshot and update `latest.json`.

    Returns (path, sha256). Raises PublicationError on failure.
    """
    spool_dir.mkdir(parents=True, exist_ok=True)
    digest = canonical_sha256(payload)
    body = json.dumps(payload, indent=2, sort_keys=True, default=str)

    sequence = int(payload["sequence"])
    target = spool_dir / f"snapshot-{sequence:012d}.json"
    temp = spool_dir / f".snapshot-{sequence:012d}.json.tmp"

    try:
        with open(temp, "w", encoding="utf-8") as handle:
            handle.write(body)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, target)
    except OSError as exc:
        try:
            temp.unlink(missing_ok=True)
        except OSError:
            pass
        raise PublicationError(f"snapshot write failed: {exc}") from exc

    latest = spool_dir / "latest.json"
    latest_temp = spool_dir / ".latest.json.tmp"
    pointer = {
        "sequence": sequence,
        "snapshot_id": payload.get("snapshot_id"),
        "schema_version": payload.get("schema_version"),
        "captured_at_utc": payload.get("captured_at_utc"),
        "payload_sha256": digest,
        "file": target.name,
        "source_instance": payload.get("source_instance"),
        "execution_mode": payload.get("execution_mode"),
    }
    try:
        with open(latest_temp, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(pointer, indent=2, sort_keys=True))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(latest_temp, latest)
    except OSError as exc:
        raise PublicationError(f"latest pointer write failed: {exc}") from exc

    return target, digest


def prune(spool_dir: Path, retain: int) -> int:
    """Delete oldest snapshots beyond `retain`. Returns count removed."""
    if retain <= 0:
        return 0
    entries: list[tuple[int, Path]] = []
    try:
        for entry in os.scandir(spool_dir):
            name = entry.name
            if not name.startswith("snapshot-") or not name.endswith(".json"):
                continue
            try:
                entries.append((int(name[len("snapshot-") : -len(".json")]), Path(entry.path)))
            except ValueError:
                continue
    except FileNotFoundError:
        return 0
    entries.sort()
    removed = 0
    for _sequence, path in entries[: max(0, len(entries) - retain)]:
        try:
            path.unlink()
            removed += 1
        except OSError:
            continue
    return removed
