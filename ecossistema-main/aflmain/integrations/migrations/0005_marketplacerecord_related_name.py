# Resolve a colisão de reverse accessor entre integrations.MarketplaceRecord e ltv.Marketplace.
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("integrations", "0004_issue12_per_account_oauth_tokens"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterField(
            model_name="marketplacerecord",
            name="user",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="integration_marketplace_records",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]
