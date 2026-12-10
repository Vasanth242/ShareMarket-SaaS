"""Expire overdue service commands (no execution is attempted)."""
from __future__ import annotations

from django.core.management.base import BaseCommand

from apps.integration.commands import expire_overdue_commands


class Command(BaseCommand):
    help = "Mark PENDING/APPROVED service commands as EXPIRED once past expiry."

    def handle(self, *args, **options):
        count = expire_overdue_commands()
        self.stdout.write(self.style.SUCCESS(f"Expired {count} service command(s)."))
