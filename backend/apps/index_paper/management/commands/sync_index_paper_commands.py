"""Sync manual PAPER close results from the restricted runner queue."""
from django.core.management.base import BaseCommand

from apps.index_paper.runtime import sync_manual_close_results


class Command(BaseCommand):
    help = "Apply Index-avg PAPER manual-close result files and audit them."

    def handle(self, *args, **options):
        count = sync_manual_close_results()
        self.stdout.write(f"manual_close_results={count}")
