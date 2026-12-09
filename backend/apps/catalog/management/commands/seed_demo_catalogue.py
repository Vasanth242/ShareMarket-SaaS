"""Seed demo catalogue rows matching the built-in dummy plugins.

Development/demo data only — these are NOT the real strategies. Never seeds
subscriptions or entitlements.
"""
from django.core.management.base import BaseCommand

from apps.catalog.models import Strategy

DEMO = [
    ("demo-momentum", "Demo Momentum (dummy)", "Catalogue entry for the dummy momentum plugin."),
    (
        "demo-mean-reversion",
        "Demo Mean Reversion (dummy)",
        "Catalogue entry for the dummy mean-reversion plugin.",
    ),
]


class Command(BaseCommand):
    help = "Create demo Strategy catalogue rows for the built-in dummy plugins."

    def handle(self, *args, **options):
        created = 0
        for slug, name, description in DEMO:
            _, was_created = Strategy.objects.get_or_create(
                slug=slug,
                defaults={"name": name, "description": description, "is_available": True},
            )
            created += int(was_created)
        self.stdout.write(
            self.style.SUCCESS(f"Demo catalogue seeded ({created} created).")
        )
