from django.db import migrations


def update_v34_metadata(apps, schema_editor):
    Strategy = apps.get_model("catalog", "Strategy")
    Strategy.objects.filter(slug="index-st-paper").update(
        name="Index-ST V3.4 - PAPER",
        description=(
            "Index-ST V3.4 M11 multi-index Supertrend PAPER strategy. "
            "Runs as an independent paper application; live orders are absent."
        ),
        is_available=True,
    )


def restore_previous_metadata(apps, schema_editor):
    Strategy = apps.get_model("catalog", "Strategy")
    Strategy.objects.filter(slug="index-st-paper").update(
        name="Index-ST - PAPER",
        description=(
            "Multi-index Supertrend touch-and-bounce PAPER strategy with "
            "spot-breakout entries, two-lot sizing and T1/T2/T3 partial exits."
        ),
    )


class Migration(migrations.Migration):
    dependencies = [
        ("strategy_index_st", "0002_seed_strategy"),
    ]

    operations = [migrations.RunPython(update_v34_metadata, restore_previous_metadata)]
