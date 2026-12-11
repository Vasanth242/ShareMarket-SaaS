"""Ingest the ST telemetry JSONL spool into ShareMarket (read-only source)."""
from __future__ import annotations

import json

from django.core.management.base import BaseCommand, CommandError

from apps.integration.st_telemetry_ingest import IngestionLocked, ingest_spool


class Command(BaseCommand):
    help = "Incrementally ingest ST Daily Touch telemetry into ShareMarket."

    def add_arguments(self, parser):
        parser.add_argument("--spool", default=None, help="Override ST_TELEMETRY_DIR.")
        parser.add_argument("--file", default=None, help="Only ingest one spool file.")
        parser.add_argument("--json", action="store_true", help="Emit JSON summary.")

    def handle(self, *args, **options):
        try:
            result = ingest_spool(spool=options["spool"], file_name=options["file"])
        except (FileNotFoundError, IngestionLocked) as exc:
            raise CommandError(str(exc)) from exc

        if options["json"]:
            self.stdout.write(json.dumps(result, indent=2, sort_keys=True, default=str))
        else:
            for item in result["files"]:
                self.stdout.write(
                    "{file}: processed={processed} duplicates={duplicates} "
                    "quarantined={quarantined} offset={offset}/{size}".format(**item)
                )
