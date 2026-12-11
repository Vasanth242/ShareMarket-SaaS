"""Import historical ST scanner CSV rows as strategy-reported events.

The CSV is not a broker ledger. Day_PnL is preserved as reported strategy data
and never converted into a broker-confirmed execution.
"""
from __future__ import annotations

import csv
import hashlib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.integration.models import STEvent

IST = ZoneInfo("Asia/Kolkata")


def _event_type(state: str, event: str) -> str:
    state = (state or "").upper()
    event = (event or "").upper()
    if state == "EXIT":
        return "EXIT"
    if event in (
        "WATCHLIST",
        "RECLAIM",
        "PARTIAL",
        "CRITICAL_PROTECTION",
        "RISK_FILTER",
        "BROKER_MARGIN_SIZING_FAILED",
        "BROKER_MARGIN_SIZING_INVALID",
    ):
        return event
    if event in ("ENTRY", "IMMEDIATE_RECLAIM_ENTRY", "FAST_RECOVERY_ENTRY", "BREAKOUT_ENTRY"):
        return "ENTRY_SIGNAL"
    if event == "PRE_ENTRY_SL" or state == "INVALIDATED":
        return "INVALIDATED"
    return "SCANNER_EVENT"


class Command(BaseCommand):
    help = "Import historical ST scanner CSV rows (strategy-reported only)."

    def add_arguments(self, parser):
        parser.add_argument("--file", required=True)
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        path = Path(options["file"])
        if not path.is_file():
            raise CommandError(f"CSV not found: {path}")

        created = 0
        skipped = 0
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames or "Time IST" not in reader.fieldnames:
                raise CommandError("unexpected CSV schema: missing 'Time IST'")

            with transaction.atomic():
                for line_number, row in enumerate(reader, start=2):
                    timestamp_text = (row.get("Time IST") or "").strip()
                    try:
                        local = datetime.strptime(timestamp_text, "%Y-%m-%d %H:%M:%S")
                    except ValueError:
                        skipped += 1
                        continue
                    local = local.replace(tzinfo=IST)
                    utc = local.astimezone(ZoneInfo("UTC"))

                    raw_identity = (
                        f"{path.name}|{line_number}|"
                        + "|".join(
                            str(row.get(key, "")) for key in reader.fieldnames
                        )
                    )
                    digest = hashlib.sha256(
                        raw_identity.encode("utf-8")
                    ).hexdigest()
                    if STEvent.objects.filter(event_id=digest).exists():
                        skipped += 1
                        continue

                    state = (row.get("State") or "").strip()
                    event = (row.get("Event") or "").strip()
                    payload = {
                        "historical": True,
                        "original_columns": row,
                        "reported_day_pnl": row.get("Day_PnL"),
                        "pnl_provenance": "strategy_reported",
                        "source_file": path.name,
                    }
                    if not options["dry_run"]:
                        STEvent.objects.create(
                            event_id=digest,
                            event_type=_event_type(state, event),
                            source="st_scanner_csv",
                            strategy_id="st-daily-touch",
                            symbol=(row.get("Symbol") or "").strip()[:100],
                            side=(row.get("Side") or "").strip()[:8],
                            status=state[:32],
                            timestamp_utc=utc,
                            timestamp_ist=local.isoformat(),
                            trading_date=local.date(),
                            payload=payload,
                            provenance=STEvent.Provenance.HISTORICAL_STRATEGY,
                        )
                    created += 1

        self.stdout.write(
            f"imported={created} skipped={skipped} dry_run={bool(options['dry_run'])}"
        )
