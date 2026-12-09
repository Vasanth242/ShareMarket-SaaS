from decimal import Decimal

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("risk", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="riskconfiguration",
            name="max_gross_exposure",
            field=models.DecimalField(
                decimal_places=4, default=Decimal("1000000"), max_digits=18
            ),
        ),
    ]
