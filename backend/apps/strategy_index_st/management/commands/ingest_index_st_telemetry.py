"""Ingest the Index-ST append-only telemetry spool."""
from __future__ import annotations

import json

from django.core.management.base import BaseCommand, CommandError

from apps.strategy_index_st.ingest import (
    IndexSTLocked,
    IndexSTOwnerMissing,
    ingest_spool,
)


class Command(BaseCommand):
    help = "Ingest Index-ST PAPER telemetry JSONL into the notification pipeline."

    def add_arguments(self, parser):
        parser.add_argument("--spool", default=None)

    def handle(self, *args, **options):
        try:
            result = ingest_spool(options["spool"])
        except (FileNotFoundError, IndexSTLocked, IndexSTOwnerMissing) as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(json.dumps(result, indent=2, default=str))
