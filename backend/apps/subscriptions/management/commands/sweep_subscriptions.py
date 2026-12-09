"""Optional housekeeping: sync stored status for time-expired subscriptions.

Correctness does not depend on this command — the entitlement service computes
validity from dates. Run manually or via an external scheduler if desired.
"""
from django.core.management.base import BaseCommand

from apps.subscriptions.services import sweep_expired


class Command(BaseCommand):
    help = "Mark time-expired subscriptions as EXPIRED and sync entitlements."

    def handle(self, *args, **options):
        count = sweep_expired()
        self.stdout.write(self.style.SUCCESS(f"Swept {count} expired subscription(s)."))
