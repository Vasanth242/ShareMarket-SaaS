"""Ingest the Index-ST V3.4 read-only journal into ShareMarket."""
from __future__ import annotations

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.strategy_index_st.ingest import (
    IndexSTOwnerMissing,
    ingest_v34_event,
)
from apps.strategy_index_st.models import (
    IndexSTIngestionState,
    IndexSTQuarantine,
)
from apps.strategy_index_st.v34_reader import V34Reader


class Command(BaseCommand):
    help = "Ingest M11 events from the read-only Index-ST V3.4 SQLite journal."

    def add_arguments(self, parser):
        parser.add_argument(
            "--database",
            default=None,
            help="V3.4 journal path (defaults to settings.INDEX_ST_RUNTIME_DB).",
        )
        parser.add_argument(
            "--limit",
            type=int,
            default=500,
            help="Maximum new M11 events to process in this run.",
        )

    def handle(self, *args, **options):
        path = Path(options["database"] or settings.INDEX_ST_RUNTIME_DB)
        reader = V34Reader(path)
        state_name = f"v34:{path.name}"[:255]
        state, _ = IndexSTIngestionState.objects.get_or_create(file_name=state_name)
        max_seq = reader.latest_seq()
        if state.offset > max_seq:
            state.offset = 0
            state.save(update_fields=["offset", "updated_at"])
        read = reader.read_events(after_seq=state.offset, limit=options["limit"])
        info = read["database"]

        if not info.get("available"):
            state.health = IndexSTIngestionState.Health.UNKNOWN
            state.last_error = str(info.get("error") or "database unavailable")[:255]
            state.save(update_fields=["health", "last_error", "updated_at"])
            self.stdout.write(
                json.dumps(
                    {
                        "available": False,
                        "database": str(path),
                        "error": info.get("error"),
                        "processed": 0,
                        "duplicates": 0,
                        "quarantined": 0,
                        "offset": state.offset,
                        "latest_seq": max_seq,
                    },
                    indent=2,
                )
            )
            return

        processed = 0
        duplicates = 0
        quarantined = 0
        last_seq = state.offset
        try:
            for event in read["events"]:
                created = ingest_v34_event(event)
                processed += int(created)
                duplicates += int(not created)
                last_seq = max(last_seq, int(event["seq"]))
            for bad in read["malformed"]:
                quarantined += 1
                last_seq = max(last_seq, int(bad["seq"]))
                IndexSTQuarantine.objects.create(
                    file_name=path.name,
                    byte_offset=int(bad["seq"]),
                    raw_line=str(bad.get("raw_payload") or "")[:4000],
                    error=str(bad.get("error") or "malformed payload")[:255],
                )
        except IndexSTOwnerMissing as exc:
            raise CommandError(str(exc)) from exc
        except Exception as exc:
            state.health = IndexSTIngestionState.Health.DEGRADED
            state.last_error = f"{type(exc).__name__}: {exc}"[:255]
            state.save(update_fields=["health", "last_error", "updated_at"])
            raise CommandError(f"V3.4 ingestion failed: {exc}") from exc

        state.offset = last_seq
        state.file_size = max_seq
        state.events_processed += processed
        state.events_quarantined += quarantined
        state.last_success_at = timezone.now()
        state.last_error = (
            "" if not quarantined else f"{quarantined} malformed record(s)"
        )
        state.health = (
            IndexSTIngestionState.Health.OK
            if not quarantined
            else IndexSTIngestionState.Health.DEGRADED
        )
        state.save()
        self.stdout.write(
            json.dumps(
                {
                    "available": True,
                    "database": str(path),
                    "wal_mode": info.get("wal_mode"),
                    "missing_tables": info.get("missing_tables", []),
                    "processed": processed,
                    "duplicates": duplicates,
                    "quarantined": quarantined,
                    "offset": state.offset,
                    "latest_seq": max_seq,
                },
                indent=2,
            )
        )
