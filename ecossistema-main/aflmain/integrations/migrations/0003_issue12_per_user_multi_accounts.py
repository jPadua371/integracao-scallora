from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("integrations", "0002_integration_tutorials")]

    operations = [
        migrations.RemoveConstraint(
            model_name="marketplaceconnection",
            name="uniq_marketplace_connection_user_provider",
        ),
        migrations.AddField(
            model_name="marketplaceconnection",
            name="credentials_ciphertext",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="marketplaceconnection",
            name="is_active",
            field=models.BooleanField(db_index=True, default=True),
        ),
        migrations.AddField(
            model_name="marketplaceconnection",
            name="last_used_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddIndex(
            model_name="marketplaceconnection",
            index=models.Index(fields=["user", "provider", "status", "is_active"], name="market_conn_rotation_idx"),
        ),
    ]
