"""Dispatch due external notifications and recover expired sending leases."""
from __future__ import annotations

import os
import socket

from django.core.management.base import BaseCommand

from apps.notifications.outbox import (
    dispatch_one,
    recover_expired,
)


class Command(BaseCommand):
    help = "Send due Telegram notifications and recover expired outbox leases."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=50)
        parser.add_argument("--worker", default="")

    def handle(self, *args, **options):
        worker = options["worker"] or f"{socket.gethostname()}:{os.getpid()}"
        recovered = recover_expired()
        sent = 0
        for _ in range(max(1, options["limit"])):
            if not dispatch_one(worker=worker):
                break
            sent += 1
        self.stdout.write(f"recovered={recovered} attempted={sent} worker={worker}")
