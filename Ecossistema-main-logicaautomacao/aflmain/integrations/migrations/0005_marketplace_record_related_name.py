"""Give integration snapshots a User reverse name unique to this app.

The LTV Marketplace model already owns User.marketplace_records. This migration
changes only Django's relation metadata; it does not rename a database column
or modify existing MarketplaceRecord rows.
"""

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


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
