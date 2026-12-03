# Generated for Scallora affiliate capture module.
import core.fields
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
import django.utils.timezone


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL), ("core", "0015_issue12_theme_preference")]

    operations = [
        migrations.CreateModel(
            name="AffiliateCaptureSettings",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("telegram_api_id", models.CharField(blank=True, default="", max_length=32)),
                ("telegram_api_hash", core.fields.EncryptedTextField(blank=True, default="")),
                ("telegram_phone", models.CharField(blank=True, default="", max_length=32)),
                ("session_name", models.CharField(default="scallora_affiliate_reader", max_length=100)),
                ("conversion_enabled", models.BooleanField(default=True)),
                ("auto_backfill", models.BooleanField(default=True)),
                ("backfill_limit", models.PositiveIntegerField(default=100)),
                ("delay_mode", models.CharField(choices=[("random", "Aleatório entre 5 e 17 segundos"), ("none", "Sem delay artificial")], default="random", max_length=12)),
                ("delay_min_seconds", models.PositiveSmallIntegerField(default=5)),
                ("delay_max_seconds", models.PositiveSmallIntegerField(default=17)),
                ("shopee_app_id", models.CharField(blank=True, default="", max_length=128)),
                ("shopee_secret", core.fields.EncryptedTextField(blank=True, default="")),
                ("shopee_sub_ids", models.JSONField(blank=True, default=list)),
                ("amazon_tracking_tag", models.CharField(blank=True, default="", max_length=160)),
                ("created_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("owner", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="affiliate_capture_settings", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="AffiliateCategory",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("slug", models.SlugField(max_length=60)),
                ("name", models.CharField(max_length=100)),
                ("is_native", models.BooleanField(default=False)),
                ("enabled", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="affiliate_categories", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["name"]},
        ),
        migrations.CreateModel(
            name="AffiliateDestination",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=160)),
                ("chat_id", models.CharField(max_length=255)),
                ("enabled", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="affiliate_destinations", to=settings.AUTH_USER_MODEL)),
                ("categories", models.ManyToManyField(blank=True, related_name="destinations", to="affiliate_capture.affiliatecategory")),
            ],
            options={"ordering": ["name", "chat_id"]},
        ),
        migrations.CreateModel(
            name="AffiliateOfferTemplate",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=120)),
                ("body", models.TextField(max_length=3500)),
                ("is_native", models.BooleanField(default=False)),
                ("active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("category", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="templates", to="affiliate_capture.affiliatecategory")),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="affiliate_offer_templates", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["category__name", "name"]},
        ),
        migrations.CreateModel(
            name="AffiliateProcessedMessage",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("event_key", models.CharField(max_length=255)),
                ("source_chat", models.CharField(max_length=255)),
                ("message_ids", models.JSONField(blank=True, default=list)),
                ("status", models.CharField(db_index=True, default="PROCESSING", max_length=40)),
                ("error", models.TextField(blank=True, default="")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="affiliate_processed_messages", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="AffiliateReference",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("marketplace", models.CharField(choices=[("shopee", "Shopee"), ("amazon", "Amazon"), ("mercadolivre", "Mercado Livre"), ("aliexpress", "AliExpress"), ("magalu", "Magalu"), ("shein", "Shein"), ("temu", "Temu"), ("casas_bahia", "Casas Bahia"), ("ponto", "Ponto"), ("extra", "Extra"), ("carrefour", "Carrefour"), ("kabum", "KaBuM"), ("americanas", "Americanas"), ("netshoes", "Netshoes"), ("fastshop", "Fast Shop")], max_length=32)),
                ("product_key", models.CharField(max_length=255)),
                ("source_url", models.URLField(max_length=3000)),
                ("affiliate_url", models.URLField(max_length=3000)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="affiliate_capture_references", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at", "-pk"]},
        ),
        migrations.CreateModel(
            name="AffiliateRuntimeState",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("status", models.CharField(choices=[("STOPPED", "Parado"), ("STARTING", "Iniciando"), ("WAITING_CODE", "Aguardando código"), ("WAITING_PASSWORD", "Aguardando senha 2FA"), ("RUNNING", "Monitorando"), ("STOPPING", "Parando"), ("ERROR", "Erro")], db_index=True, default="STOPPED", max_length=24)),
                ("pid", models.PositiveIntegerField(blank=True, null=True)),
                ("stop_requested", models.BooleanField(default=False)),
                ("replay_requested", models.BooleanField(default=False)),
                ("replay_limit", models.PositiveIntegerField(default=100)),
                ("auth_kind", models.CharField(blank=True, default="", max_length=16)),
                ("auth_delivery", models.CharField(blank=True, default="", max_length=500)),
                ("auth_input", core.fields.EncryptedTextField(blank=True, default="")),
                ("last_error", models.TextField(blank=True, default="")),
                ("last_heartbeat", models.DateTimeField(blank=True, null=True)),
                ("started_at", models.DateTimeField(blank=True, null=True)),
                ("stopped_at", models.DateTimeField(blank=True, null=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("owner", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="affiliate_runtime_state", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="AffiliateCaptureLog",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("level", models.CharField(choices=[("INFO", "Info"), ("SUCCESS", "Sucesso"), ("WARNING", "Aviso"), ("ERROR", "Erro")], default="INFO", max_length=12)),
                ("message", models.CharField(max_length=2000)),
                ("created_at", models.DateTimeField(db_index=True, default=django.utils.timezone.now)),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="affiliate_capture_logs", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at", "-pk"]},
        ),
        migrations.CreateModel(
            name="AffiliateTemplateRotation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("category", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="template_rotations", to="affiliate_capture.affiliatecategory")),
                ("last_template", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to="affiliate_capture.affiliateoffertemplate")),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="affiliate_template_rotations", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="AffiliateSource",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("chat_ref", models.CharField(max_length=255)),
                ("display_name", models.CharField(blank=True, default="", max_length=160)),
                ("enabled", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("category", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="sources", to="affiliate_capture.affiliatecategory")),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="affiliate_sources", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["category__name", "display_name", "chat_ref"]},
        ),
        migrations.CreateModel(
            name="AffiliateDestinationReceipt",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("message_ids", models.JSONField(blank=True, default=list)),
                ("status", models.CharField(default="SENT", max_length=24)),
                ("error", models.TextField(blank=True, default="")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("destination", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="receipts", to="affiliate_capture.affiliatedestination")),
                ("event", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="receipts", to="affiliate_capture.affiliateprocessedmessage")),
            ],
        ),
        migrations.CreateModel(
            name="AffiliateConversionLog",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("source_chat", models.CharField(blank=True, default="", max_length=255)),
                ("marketplace", models.CharField(choices=[("shopee", "Shopee"), ("amazon", "Amazon"), ("mercadolivre", "Mercado Livre"), ("aliexpress", "AliExpress"), ("magalu", "Magalu"), ("shein", "Shein"), ("temu", "Temu"), ("casas_bahia", "Casas Bahia"), ("ponto", "Ponto"), ("extra", "Extra"), ("carrefour", "Carrefour"), ("kabum", "KaBuM"), ("americanas", "Americanas"), ("netshoes", "Netshoes"), ("fastshop", "Fast Shop")], max_length=32)),
                ("original_url", models.URLField(max_length=3000)),
                ("affiliate_url", models.URLField(blank=True, default="", max_length=3000)),
                ("success", models.BooleanField(default=False)),
                ("status", models.CharField(db_index=True, max_length=48)),
                ("reason", models.TextField(blank=True, default="")),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("event", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="conversion_logs", to="affiliate_capture.affiliateprocessedmessage")),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="affiliate_conversion_logs", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at", "-pk"]},
        ),
        migrations.AddConstraint(
            model_name="affiliatecategory",
            constraint=models.UniqueConstraint(fields=("owner", "slug"), name="uniq_affcat_owner_slug"),
        ),
        migrations.AddConstraint(
            model_name="affiliatedestination",
            constraint=models.UniqueConstraint(fields=("owner", "chat_id"), name="uniq_affdst_owner_chat"),
        ),
        migrations.AddConstraint(
            model_name="affiliateprocessedmessage",
            constraint=models.UniqueConstraint(fields=("owner", "event_key"), name="uniq_affevt_owner_key"),
        ),
        migrations.AddConstraint(
            model_name="affiliatereference",
            constraint=models.UniqueConstraint(fields=("owner", "marketplace", "product_key"), name="uniq_affref_owner_market_key"),
        ),
        migrations.AddIndex(
            model_name="affiliatereference",
            index=models.Index(fields=["owner", "marketplace", "product_key"], name="affref_owner_market_key_idx"),
        ),
        migrations.AddConstraint(
            model_name="affiliatetemplaterotation",
            constraint=models.UniqueConstraint(fields=("owner", "category"), name="uniq_affrot_owner_category"),
        ),
        migrations.AddConstraint(
            model_name="affiliatesource",
            constraint=models.UniqueConstraint(fields=("owner", "chat_ref"), name="uniq_affsrc_owner_chat"),
        ),
        migrations.AddConstraint(
            model_name="affiliatedestinationreceipt",
            constraint=models.UniqueConstraint(fields=("event", "destination"), name="uniq_affreceipt_event_dest"),
        ),
        migrations.AddIndex(
            model_name="affiliateprocessedmessage",
            index=models.Index(fields=["owner", "created_at"], name="affevt_owner_date_idx"),
        ),
        migrations.AddIndex(
            model_name="affiliateconversionlog",
            index=models.Index(fields=["owner", "created_at"], name="affconv_owner_date_idx"),
        ),
    ]
