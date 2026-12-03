from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("integrations", "0003_issue12_per_user_multi_accounts")]

    operations = [
        migrations.AddField(
            model_name="marketplaceconnection",
            name="access_token_ciphertext",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="marketplaceconnection",
            name="refresh_token_ciphertext",
            field=models.TextField(blank=True, default=""),
        ),
    ]
