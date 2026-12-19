"""Run the isolated read-only Kite market-data bridge."""
from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError

from apps.marketdata.service import run_from_env


class Command(BaseCommand):
    help = "Run the isolated KiteTicker market-data bridge (no order capability)."

    def handle(self, *args, **options):
        try:
            run_from_env()
        except RuntimeError as exc:
            raise CommandError(str(exc)) from exc
