"""Read-only, defensive readers for allowlisted ST runtime files.

Never writes, never locks exclusively, never follows a path outside the allowlist.
A missing or unparsable file is reported, not fabricated.
"""
from __future__ import annotations

import json
import os
import stat
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class SourceRead:
    name: str
    ok: bool
    payload: dict | None
    sha256: str
    size: int
    mtime_utc: str | None
    error: str = ""


def _sha256(data: bytes) -> str:
    import hashlib

    return hashlib.sha256(data).hexdigest()


def read_source(path: Path, *, max_bytes: int) -> SourceRead:
    name = path.name
    try:
        info = path.stat()
    except FileNotFoundError:
        return SourceRead(name, False, None, "", 0, None, "missing")
    except OSError as exc:
        return SourceRead(name, False, None, "", 0, None, f"stat failed: {exc}")

    if not stat.S_ISREG(info.st_mode):
        return SourceRead(name, False, None, "", 0, None, "not a regular file")
    if info.st_size > max_bytes:
        return SourceRead(name, False, None, "", info.st_size, None, "exceeds size limit")

    try:
        # O_RDONLY only; never create, never truncate.
        fd = os.open(str(path), os.O_RDONLY)
        try:
            data = os.read(fd, max_bytes + 1)
        finally:
            os.close(fd)
    except OSError as exc:
        return SourceRead(name, False, None, "", info.st_size, None, f"read failed: {exc}")

    if len(data) > max_bytes:
        return SourceRead(name, False, None, "", len(data), None, "exceeds size limit")

    mtime = datetime.fromtimestamp(info.st_mtime, tz=timezone.utc).isoformat()
    try:
        payload = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return (
            SourceRead(name, False, None, _sha256(data), len(data), mtime, f"invalid json: {exc}")
        )

    if not isinstance(payload, dict):
        return SourceRead(name, False, None, _sha256(data), len(data), mtime, "not an object")

    return SourceRead(name, True, payload, _sha256(data), len(data), mtime)


def positions_from(payload: dict | None) -> dict[str, Any]:
    """Return the `positions` mapping from crontab-owned tool state, or empty."""
    if not isinstance(payload, dict):
        return {}
    positions = payload.get("positions")
    if not isinstance(positions, dict):
        return {}
    return {str(k): v for k, v in positions.items() if isinstance(v, dict)}


def symbols_from(payload: dict | None) -> list[str]:
    if not isinstance(payload, dict):
        return []
    positions = payload.get("positions")
    if isinstance(positions, dict):
        return sorted(str(k) for k in positions)
    return []


def trading_date_from(payload: dict | None) -> str | None:
    if isinstance(payload, dict):
        value = payload.get("trading_date")
        if isinstance(value, str) and value:
            return value
    return None
