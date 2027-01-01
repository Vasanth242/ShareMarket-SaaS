from django.db import migrations


def seed_index_st(apps, schema_editor):
    Strategy = apps.get_model("catalog", "Strategy")
    Strategy.objects.update_or_create(
        slug="index-st-paper",
        defaults={
            "name": "Index-ST - PAPER",
            "description": (
                "Multi-index Supertrend touch-and-bounce PAPER strategy with "
                "spot-breakout entries, two-lot sizing and T1/T2/T3 partial exits."
            ),
            "is_available": True,
        },
    )
    Strategy.objects.filter(slug__in=["index-avg", "index-avg-paper"]).update(
        is_available=False
    )


def unseed_index_st(apps, schema_editor):
    Strategy = apps.get_model("catalog", "Strategy")
    Strategy.objects.filter(slug="index-st-paper").delete()
    Strategy.objects.filter(slug__in=["index-avg", "index-avg-paper"]).update(
        is_available=True
    )


class Migration(migrations.Migration):
    dependencies = [
        ("strategy_index_st", "0001_initial"),
        ("catalog", "0001_initial"),
    ]

    operations = [migrations.RunPython(seed_index_st, unseed_index_st)]
