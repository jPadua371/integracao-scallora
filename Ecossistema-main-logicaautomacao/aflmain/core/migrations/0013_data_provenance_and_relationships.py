from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):
    dependencies = [
        ("contenttypes", "0002_remove_content_type_name"),
        ("core", "0012_user_onboarding_and_tutorials"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="DataProvenance",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("source_system", models.SlugField(help_text="Código estável da origem que forneceu o registro.", max_length=80)),
                ("platform", models.SlugField(blank=True, default="", help_text="Marketplace ou plataforma, quando identificável.", max_length=80)),
                ("entity_type", models.SlugField(help_text="Tipo do objeto na origem, por exemplo product ou commission.", max_length=60)),
                ("object_id", models.PositiveBigIntegerField()),
                ("external_id", models.CharField(blank=True, default="", max_length=180)),
                ("deduplication_key", models.CharField(blank=True, default="", help_text="SHA-256 de uma identidade estável fornecida explicitamente.", max_length=64)),
                ("import_batch_reference", models.CharField(blank=True, default="", max_length=100)),
                ("source_reference", models.CharField(blank=True, default="", max_length=500)),
                ("payload_sha256", models.CharField(blank=True, default="", max_length=64)),
                ("quality_status", models.CharField(choices=[("imported", "Importado, ainda não confirmado"), ("confirmed", "Confirmado"), ("pending", "Pendente de validação"), ("invalid", "Inválido"), ("duplicate", "Duplicado")], db_index=True, default="imported", max_length=16)),
                ("quality_note", models.TextField(blank=True, default="")),
                ("first_seen_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("last_seen_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("content_type", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="contenttypes.contenttype")),
                ("duplicate_of", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="duplicates", to="core.dataprovenance")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="data_provenance", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "verbose_name": "proveniência de dado",
                "verbose_name_plural": "proveniências de dados",
                "ordering": ["-last_seen_at", "-pk"],
            },
        ),
        migrations.AddIndex(
            model_name="dataprovenance",
            index=models.Index(fields=["user", "source_system", "entity_type"], name="core_dp_user_source_idx"),
        ),
        migrations.AddIndex(
            model_name="dataprovenance",
            index=models.Index(fields=["user", "quality_status"], name="core_dp_user_quality_idx"),
        ),
        migrations.AddIndex(
            model_name="dataprovenance",
            index=models.Index(fields=["content_type", "object_id"], name="core_dp_object_ref_idx"),
        ),
        migrations.AddConstraint(
            model_name="dataprovenance",
            constraint=models.UniqueConstraint(condition=~models.Q(external_id=""), fields=("user", "source_system", "platform", "entity_type", "external_id"), name="core_dp_extid_uniq"),
        ),
        migrations.AddConstraint(
            model_name="dataprovenance",
            constraint=models.UniqueConstraint(condition=~models.Q(deduplication_key=""), fields=("user", "source_system", "platform", "entity_type", "deduplication_key"), name="core_dp_dedupe_uniq"),
        ),
        migrations.CreateModel(
            name="DataRelationship",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("source_object_id", models.PositiveBigIntegerField()),
                ("target_object_id", models.PositiveBigIntegerField()),
                ("relationship_type", models.CharField(choices=[("product_link", "Produto → link de afiliado"), ("product_click", "Produto → clique"), ("click_visitor", "Clique → visitante"), ("click_conversion", "Clique → conversão"), ("visitor_conversion", "Visitante → conversão"), ("conversion_sale", "Conversão → venda"), ("sale_commission", "Venda → comissão"), ("product_sale", "Produto → venda"), ("product_commission", "Produto → comissão"), ("acquisition_commission", "Aquisição → comissão"), ("campaign_performance", "Campanha → agregado de desempenho"), ("account_campaign", "Conta de anúncios → campanha"), ("campaign_conversion", "Campanha → conversão"), ("campaign_commission", "Campanha → comissão"), ("other", "Outro vínculo documentado")], max_length=32)),
                ("match_method", models.CharField(choices=[("external_id", "Identificador externo exato"), ("tracking_code", "Código de rastreamento exato"), ("campaign_id", "Identificador de campanha comprovado"), ("internal_fk", "Chave estrangeira interna persistida"), ("manual_documented", "Atribuição manual documentada")], max_length=24)),
                ("evidence_reference", models.CharField(help_text="ID, tracking ou referência documental que sustenta o vínculo.", max_length=500)),
                ("confidence", models.DecimalField(blank=True, decimal_places=2, max_digits=5, null=True, validators=[MinValueValidator(0), MaxValueValidator(100)])),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("source_content_type", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="data_relationship_sources", to="contenttypes.contenttype")),
                ("target_content_type", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="data_relationship_targets", to="contenttypes.contenttype")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="data_relationships", to=settings.AUTH_USER_MODEL)),
            ],
            options={"verbose_name": "vínculo entre dados", "verbose_name_plural": "vínculos entre dados", "ordering": ["-created_at", "-pk"]},
        ),
        migrations.AddIndex(
            model_name="datarelationship",
            index=models.Index(fields=["user", "relationship_type"], name="core_dr_user_type_idx"),
        ),
        migrations.AddIndex(
            model_name="datarelationship",
            index=models.Index(fields=["source_content_type", "source_object_id"], name="core_dr_source_ref_idx"),
        ),
        migrations.AddIndex(
            model_name="datarelationship",
            index=models.Index(fields=["target_content_type", "target_object_id"], name="core_dr_target_ref_idx"),
        ),
        migrations.AddConstraint(
            model_name="datarelationship",
            constraint=models.UniqueConstraint(fields=("user", "source_content_type", "source_object_id", "target_content_type", "target_object_id", "relationship_type"), name="core_dr_edge_identity_uniq"),
        ),
        migrations.AddConstraint(
            model_name="datarelationship",
            constraint=models.CheckConstraint(condition=~models.Q(source_content_type=models.F("target_content_type"), source_object_id=models.F("target_object_id")), name="core_dr_no_self_link"),
        ),
    ]
