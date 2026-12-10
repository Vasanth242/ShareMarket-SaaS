"""Ingest the newest adapter snapshot (read-only; no broker, no ST access)."""
from __future__ import annotations

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.integration.adapter_bridge import SnapshotLoadError, ingest_latest
from apps.integration.alerts import notify_ingest_failure
from apps.integration.models import IntegrationEndpoint
from apps.integration.services import SnapshotValidationError


class Command(BaseCommand):
    help = "Ingest the latest read-only ST adapter snapshot into ShareMarket."

    def add_arguments(self, parser):
        parser.add_argument("--endpoint", default="st-local")
        parser.add_argument(
            "--spool",
            default=None,
            help="Adapter spool directory (defaults to ST_INTEGRATION_SPOOL_DIR).",
        )
        parser.add_argument("--create-endpoint", action="store_true")

    def handle(self, *args, **options):
        endpoint, _created = IntegrationEndpoint.objects.get_or_create(
            name=options["endpoint"]
        )
        spool = (
            Path(options["spool"])
            if options["spool"]
            else Path(getattr(settings, "ST_INTEGRATION_SPOOL_DIR", "/var/lib/st-integration"))
        )
        try:
            result = ingest_latest(endpoint, spool)
        except (SnapshotLoadError, SnapshotValidationError) as exc:
            notify_ingest_failure(endpoint, exc)
            raise CommandError(str(exc)) from exc
        self.stdout.write(json.dumps(result, indent=2, sort_keys=True))
