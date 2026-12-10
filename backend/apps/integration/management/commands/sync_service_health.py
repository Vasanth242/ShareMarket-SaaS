"""Derive service health and record transitions (safe, idempotent)."""
from __future__ import annotations

from django.core.management.base import BaseCommand

from apps.integration.lifecycle import sync_service_state
from apps.integration.models import ExternalService


class Command(BaseCommand):
    help = (
        "Recompute external-service status and record transition events for any "
        "service whose derived state changed. Does not contact the service."
    )

    def handle(self, *args, **options):
        checked = 0
        for service in ExternalService.objects.filter(is_enabled=True):
            sync_service_state(service)
            checked += 1
        self.stdout.write(
            self.style.SUCCESS(f"Checked {checked} external service(s).")
        )
