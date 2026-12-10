"""Capture a read-only snapshot of the ST daily entry-lock database.

Run this only on a host that can read the ST file. It opens the source with
SQLite read-only mode and copies it with the online backup API; it never writes
to the source and never alters ST state.
"""
from __future__ import annotations

import json

from django.core.management.base import BaseCommand, CommandError

from apps.integration.st_lock_db import StLockDbError, capture_snapshot


class Command(BaseCommand):
    help = (
        "Copy the ST Daily Touch operational database into a ShareMarket-owned "
        "read-only snapshot. The original database is never modified."
    )

    def handle(self, *args, **options):
        try:
            meta = capture_snapshot()
        except StLockDbError as exc:
            raise CommandError(str(exc)) from exc
        safe = {
            "captured_at": meta.get("captured_at"),
            "source_name": meta.get("source_name"),
            "rows": meta.get("schema", {}).get("row_count"),
            "tables": meta.get("schema", {}).get("tables"),
            "journal_mode": meta.get("schema", {}).get("journal_mode"),
            "snapshot_sha256": meta.get("snapshot_sha256"),
        }
        self.stdout.write(json.dumps(safe, indent=2, sort_keys=True))
