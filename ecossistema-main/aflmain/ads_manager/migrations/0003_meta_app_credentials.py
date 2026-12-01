import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("ads_manager", "0002_adaccount_last_campaign_sync_at"),
    ]

    operations = [
        migrations.CreateModel(
            name="MetaApplicationCredential",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("label", models.CharField(max_length=120)),
                ("credentials_ciphertext", models.TextField()),
                ("is_active", models.BooleanField(db_index=True, default=True)),
                ("last_used_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="meta_app_credentials", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-is_active", "label", "-created_at"]},
        ),
        migrations.AddConstraint(
            model_name="metaapplicationcredential",
            constraint=models.UniqueConstraint(fields=("user", "label"), name="uniq_meta_app_label_user"),
        ),
        migrations.AddField(
            model_name="connectedaccount",
            name="application_credential",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="connected_accounts", to="ads_manager.metaapplicationcredential"),
        ),
    ]
