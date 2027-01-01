"""Append-only JSONL telemetry export for the Index-ST PAPER runtime.

The strategy database is the durable source of truth. Records are marked
exported only after the append and fsync succeed. A crash between append and
mark leaves ``exported=0``; the next call re-exports it, and ShareMarket
deduplicates by ``event_id``.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)


class TelemetryExporter:
    def __init__(self, path):
        self.path = Path(path) if path else None

    @property
    def enabled(self) -> bool:
        return self.path is not None

    def append(self, record: dict) -> bool:
        if self.path is None:
            return False
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        line = json.dumps(record, ensure_ascii=False, sort_keys=True, default=str)
        fd = os.open(
            str(self.path),
            os.O_CREAT | os.O_APPEND | os.O_WRONLY,
            0o600,
        )
        try:
            os.write(fd, (line + "\n").encode("utf-8"))
            os.fsync(fd)
        finally:
            os.close(fd)
        return True
