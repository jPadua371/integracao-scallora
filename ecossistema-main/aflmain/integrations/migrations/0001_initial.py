# Generated for Scallora Issue 05.
import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models
import core.fields


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("core", "0013_data_provenance_and_relationships"),
    ]
    operations = [
        migrations.CreateModel(
            name="MarketplaceConnection",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("provider", models.CharField(choices=[("amazon", "Amazon Associates / Creators API"), ("magalu", "Magalu"), ("mercado_livre", "Mercado Livre"), ("shopee", "Shopee")], max_length=32)),
                ("status", models.CharField(choices=[("not_connected", "Não conectada"), ("pending", "Aguardando autorização"), ("connected", "Conectada"), ("reauth_required", "Reconexão necessária"), ("error", "Erro de conexão"), ("revoked", "Revogada")], db_index=True, default="not_connected", max_length=24)),
                ("external_account_id", models.CharField(blank=True, max_length=180)),
                ("account_label", models.CharField(blank=True, max_length=180)),
                ("scopes", models.TextField(blank=True)),
                ("access_token", core.fields.EncryptedTextField(blank=True, default="")),
                ("refresh_token", core.fields.EncryptedTextField(blank=True, default="")),
                ("credential_payload", core.fields.EncryptedTextField(blank=True, default="")),
                ("token_expires_at", models.DateTimeField(blank=True, null=True)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("last_validated_at", models.DateTimeField(blank=True, null=True)),
                ("last_sync_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="marketplace_connections", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["provider", "created_at"]},
        ),
        migrations.CreateModel(
            name="IntegrationSyncRun",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("provider", models.CharField(choices=[("amazon", "Amazon Associates / Creators API"), ("magalu", "Magalu"), ("mercado_livre", "Mercado Livre"), ("shopee", "Shopee")], max_length=32)),
                ("source", models.CharField(choices=[("api", "API"), ("file", "Arquivo"), ("manual", "Manual")], max_length=12)),
                ("operation", models.CharField(choices=[("oauth", "Autorização"), ("validate", "Validação de conexão"), ("catalog_search", "Busca de produtos"), ("affiliate_link", "Geração de link afiliado"), ("history_import", "Importação histórica"), ("marketplace_sync", "Sincronização de marketplace")], max_length=24)),
                ("status", models.CharField(choices=[("running", "Em execução"), ("preview", "Aguardando confirmação"), ("success", "Concluída"), ("warning", "Concluída com alertas"), ("failed", "Falhou"), ("cancelled", "Cancelada")], db_index=True, default="running", max_length=16)),
                ("idempotency_key", models.CharField(blank=True, default="", max_length=64)),
                ("started_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("finished_at", models.DateTimeField(blank=True, null=True)),
                ("total_items", models.PositiveIntegerField(default=0)),
                ("created_items", models.PositiveIntegerField(default=0)),
                ("updated_items", models.PositiveIntegerField(default=0)),
                ("skipped_items", models.PositiveIntegerField(default=0)),
                ("error_items", models.PositiveIntegerField(default=0)),
                ("checkpoint", models.JSONField(blank=True, default=dict)),
                ("summary", models.JSONField(blank=True, default=dict)),
                ("error_message", models.TextField(blank=True)),
                ("connection", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="runs", to="integrations.marketplaceconnection")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="integration_runs", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-started_at"]},
        ),
        migrations.CreateModel(
            name="AffiliateLinkAction",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("provider", models.CharField(choices=[("amazon", "Amazon Associates / Creators API"), ("magalu", "Magalu"), ("mercado_livre", "Mercado Livre"), ("shopee", "Shopee")], max_length=32)),
                ("state", models.CharField(choices=[("product_found", "Produto encontrado"), ("eligibility_unknown", "Elegibilidade desconhecida"), ("eligible", "Elegível"), ("request_sent", "Solicitação enviada"), ("link_generated", "Link gerado"), ("link_validated", "Link validado"), ("rejected", "Rejeitado"), ("manual_action_required", "Ação manual necessária")], db_index=True, default="product_found", max_length=32)),
                ("external_reference", models.CharField(blank=True, max_length=180)),
                ("link_url", models.URLField(blank=True, max_length=3000)),
                ("validation_note", models.CharField(blank=True, max_length=500)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("connection", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="affiliate_actions", to="integrations.marketplaceconnection")),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="affiliate_link_actions", to="core.produto")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="affiliate_link_actions", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="MarketplaceRecord",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("entity_type", models.CharField(max_length=40)),
                ("external_id", models.CharField(max_length=180)),
                ("occurred_at", models.DateTimeField(blank=True, null=True)),
                ("status", models.CharField(blank=True, max_length=80)),
                ("amount", models.DecimalField(blank=True, decimal_places=2, max_digits=16, null=True)),
                ("currency", models.CharField(blank=True, max_length=3)),
                ("summary", models.JSONField(blank=True, default=dict)),
                ("source_hash", models.CharField(blank=True, max_length=64)),
                ("first_seen_at", models.DateTimeField(auto_now_add=True)),
                ("last_seen_at", models.DateTimeField(auto_now=True)),
                ("connection", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="records", to="integrations.marketplaceconnection")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="marketplace_records", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-occurred_at", "-last_seen_at"]},
        ),
        migrations.AddConstraint(
            model_name="marketplaceconnection",
            constraint=models.UniqueConstraint(fields=("user", "provider"), name="uniq_marketplace_connection_user_provider"),
        ),
        migrations.AddIndex(
            model_name="integrationsyncrun",
            index=models.Index(fields=["user", "provider", "started_at"], name="integr_run_user_prov_date_idx"),
        ),
        migrations.AddConstraint(
            model_name="marketplacerecord",
            constraint=models.UniqueConstraint(fields=("connection", "entity_type", "external_id"), name="uniq_marketplace_record_external"),
        ),
        migrations.AddIndex(
            model_name="marketplacerecord",
            index=models.Index(fields=["user", "entity_type", "occurred_at"], name="market_rec_user_type_date_idx"),
        ),
        migrations.AddConstraint(
            model_name="integrationsyncrun",
            constraint=models.UniqueConstraint(condition=models.Q(("idempotency_key", ""), _negated=True), fields=("user", "idempotency_key"), name="uniq_integration_import_idem"),
        ),
    ]
