from django.db import migrations


def seed(apps, schema_editor):
    Strategy = apps.get_model("catalog", "Strategy")
    Strategy.objects.get_or_create(
        slug="index-avg-paper",
        defaults={
            "name": "Index-avg — PAPER Trading",
            "description": "Original multi-index Supertrend PAPER strategy.",
        },
    )


def unseed(apps, schema_editor):
    Strategy = apps.get_model("catalog", "Strategy")
    Strategy.objects.filter(slug="index-avg-paper").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("index_paper", "0001_initial"),
        ("catalog", "0001_initial"),
    ]
    operations = [migrations.RunPython(seed, unseed)]
