from decimal import Decimal

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import uuid


class Migration(migrations.Migration):
    dependencies = [
        ("risk", "0002_riskconfiguration_max_gross_exposure"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="DailyRiskSnapshot",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("trade_date", models.DateField()),
                ("start_realized", models.DecimalField(decimal_places=4, default=0, max_digits=20)),
                ("start_unrealized", models.DecimalField(decimal_places=4, default=0, max_digits=20)),
                ("baseline_complete", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="daily_risk_snapshots", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "ordering": ["-trade_date"],
                "constraints": [
                    models.UniqueConstraint(fields=("user", "trade_date"), name="uniq_user_daily_risk_date")
                ],
            },
        ),
    ]
