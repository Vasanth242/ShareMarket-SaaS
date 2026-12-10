"""Inspect the captured snapshot's schema without printing row contents.

This is the host-side discovery command for the ST operational database. It
reads only the ShareMarket snapshot, never the ST source.
"""
from __future__ import annotations

import json

from django.core.management.base import BaseCommand, CommandError

from apps.integration.st_lock_db import (
    StLockDbError,
    inspect_snapshot,
    snapshot_path,
)


class Command(BaseCommand):
    help = (
        "Print tables, columns, indexes, journal mode and row counts of the "
        "captured ST operational database snapshot (no record values)."
    )

    def handle(self, *args, **options):
        path = snapshot_path()
        if not path.is_file():
            raise CommandError(
                "No snapshot found. Run capture_st_lock_snapshot first."
            )
        try:
            schema = inspect_snapshot(path)
        except StLockDbError as exc:
            raise CommandError(str(exc)) from exc

        self.stdout.write(
            json.dumps(
                {
                    "tables": schema["tables"],
                    "columns": schema["columns"],
                    "indexes": schema["indexes"],
                    "row_count": schema["row_count"],
                    "latest_trading_date": schema["latest_trading_date"],
                    "journal_mode": schema["journal_mode"],
                },
                indent=2,
                sort_keys=True,
            )
        )
