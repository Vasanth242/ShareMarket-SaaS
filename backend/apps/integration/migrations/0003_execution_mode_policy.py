"""Backfill declared execution-mode policy for existing strategies.

ST Daily Touch is the external LIVE engine; everything else is PAPER-only until a
separate approval says otherwise. New strategies get a policy lazily via
``apps.integration.authorization.execution_mode_for``.
"""
from django.db import migrations

EXTERNAL_LIVE = "st-daily-touch"
EXTERNAL_MODE = "LIVE"
PAPER = "PAPER"


def backfill(apps, schema_editor):
    Strategy = apps.get_model("catalog", "Strategy")
    Policy = apps.get_model("integration", "StrategyExecutionMode")
    for strategy in Strategy.objects.all():
        if strategy.slug == EXTERNAL_LIVE:
            defaults = {
                "mode": EXTERNAL_MODE,
                "supports_live": True,
                "execution_location": "EXTERNAL",
                "reason": "Existing external ST service; read-only integration.",
            }
        else:
            defaults = {
                "mode": PAPER,
                "supports_live": False,
                "execution_location": "INTERNAL",
                "reason": "Paper-only strategy.",
            }
        Policy.objects.get_or_create(strategy_id=strategy.pk, defaults=defaults)


def unbackfill(apps, schema_editor):
    apps.get_model("integration", "StrategyExecutionMode").objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [
        ("integration", "0002_strategyexecutionmode_tradingaccount_and_more"),
        ("catalog", "0001_initial"),
    ]

    operations = [migrations.RunPython(backfill, unbackfill)]
