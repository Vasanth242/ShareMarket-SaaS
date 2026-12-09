"""Read-only strategy-state / ledger reconciliation command."""
from __future__ import annotations

import json

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from apps.portfolio.reconciliation import reconcile_user


class Command(BaseCommand):
    help = "Report strategy-state vs paper-ledger discrepancies (read-only)."

    def add_arguments(self, parser):
        parser.add_argument("--user", help="Email/username to reconcile; default all users")

    def handle(self, *args, **options):
        User = get_user_model()
        email = options.get("user")
        if email:
            user = User.objects.filter(username__iexact=email).first() or User.objects.filter(
                email__iexact=email
            ).first()
            if user is None:
                raise CommandError("User not found.")
            users = [user]
        else:
            users = list(User.objects.all())
        results = [reconcile_user(user) for user in users]
        self.stdout.write(json.dumps(results, indent=2))
