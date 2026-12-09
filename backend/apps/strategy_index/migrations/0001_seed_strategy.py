"""Seed the Index-avg strategy catalogue entry (idempotent)."""
from django.db import migrations

SLUG = "index-avg"


def seed(apps, schema_editor):
    Strategy = apps.get_model("catalog", "Strategy")
    Strategy.objects.get_or_create(
        slug=SLUG,
        defaults={
            "name": "Index-avg (NIFTY Options)",
            "description": (
                "Tick-driven NIFTY 50 option strategy using previous-session strike and "
                "CE/PE reference range, fixed-point SL and trailing exits. Adapted from "
                "Index-avg; paper-only."
            ),
            "is_available": True,
        },
    )


def unseed(apps, schema_editor):
    Strategy = apps.get_model("catalog", "Strategy")
    Strategy.objects.filter(slug=SLUG).delete()


class Migration(migrations.Migration):
    dependencies = [("catalog", "0001_initial")]
    operations = [migrations.RunPython(seed, unseed)]
