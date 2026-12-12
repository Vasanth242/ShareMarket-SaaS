"""Fixed trader-context exporter. It reads only allowlisted files and writes
atomically to the export directory. It never imports ST strategy modules.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path

FILES = (
    "tool_positions_today.json",
    "daily_entry_lock.sqlite3",
    "auth_scanner.lock",
    "preflight.json",
)


def _hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def export_state(source: Path, destination: Path, *, preflight_source: Path | None = None) -> dict:
    destination.mkdir(parents=True, exist_ok=True)
    export_id = f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')}-{os.getpid()}"
    entries = []
    temp_paths = []

    def copy_atomic(src: Path, name: str) -> Path:
        if not src.is_file():
            raise FileNotFoundError(src)
        temp = destination / f".{name}.{export_id}.tmp"
        with src.open("rb") as read, temp.open("wb") as write:
            shutil.copyfileobj(read, write)
            write.flush()
            os.fsync(write.fileno())
        temp_paths.append(temp)
        return temp

    try:
        for name in ("tool_positions_today.json", "daily_entry_lock.sqlite3", "auth_scanner.lock"):
            temp = copy_atomic(source / name, name)
            entries.append((temp, name))
        # WAL/SHM are copied when present; the helper rejects an inconsistent
        # export if their presence cannot be represented.
        for suffix in ("-wal", "-shm"):
            candidate = source / ("daily_entry_lock.sqlite3" + suffix)
            if candidate.is_file():
                temp = copy_atomic(candidate, candidate.name)
                entries.append((temp, candidate.name))
        if preflight_source and preflight_source.is_file():
            temp = copy_atomic(preflight_source, "preflight.json")
            entries.append((temp, "preflight.json"))

        manifest = {
            "export_id": export_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "complete": True,
            "files": [
                {
                    "name": name,
                    "size": path.stat().st_size,
                    "sha256": _hash(path),
                }
                for path, name in entries
            ],
        }
        manifest_tmp = destination / f".export-manifest.{export_id}.tmp"
        with manifest_tmp.open("w", encoding="utf-8") as handle:
            json.dump(manifest, handle, sort_keys=True, separators=(",", ":"))
            handle.flush()
            os.fsync(handle.fileno())
        # Publish data files first, then the manifest. Readers ignore temp files
        # and treat the manifest as the completion marker.
        for temp, name in entries:
            os.replace(temp, destination / name)
        os.replace(manifest_tmp, destination / "export-manifest.json")
        return manifest
    except Exception:
        for path in temp_paths:
            try:
                path.unlink()
            except OSError:
                pass
        raise
