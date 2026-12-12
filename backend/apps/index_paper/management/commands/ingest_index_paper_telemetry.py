"""Ingest the isolated Index-avg PAPER spool."""
from __future__ import annotations

import json

from django.core.management.base import BaseCommand, CommandError

from apps.index_paper.ingest import (
    IndexPaperLocked,
    IndexPaperOwnerMissing,
    ingest_spool,
)


class Command(BaseCommand):
    help = "Ingest Index-avg paper telemetry JSONL into separate paper tables."

    def add_arguments(self, parser):
        parser.add_argument("--spool", default=None)

    def handle(self, *args, **options):
        try:
            result = ingest_spool(options["spool"])
        except (FileNotFoundError, IndexPaperLocked, IndexPaperOwnerMissing) as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(json.dumps(result, indent=2, default=str))
