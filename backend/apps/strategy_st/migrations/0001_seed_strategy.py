"""Seed the ST Daily Touch strategy catalogue entry (idempotent)."""
from django.db import migrations


SLUG = "st-daily-touch"


def seed(apps, schema_editor):
    Strategy = apps.get_model("catalog", "Strategy")
    Strategy.objects.get_or_create(
        slug=SLUG,
        defaults={
            "name": "ST Daily Touch (Reclaim/Breakout)",
            "description": (
                "Previous-day Supertrend touch, quality reclaim and 1-minute "
                "breakout strategy adapted from STdailytouchzerodha. Paper-only."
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
