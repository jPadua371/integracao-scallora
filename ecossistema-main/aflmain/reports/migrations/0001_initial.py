# Generated manually for Issue 10. Keep in sync with reports.models.PDFReport.
import django.db.models.deletion
import reports.storage
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="PDFReport",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="pdf_reports", to=settings.AUTH_USER_MODEL)),
                ("period_type", models.CharField(choices=[("day", "Dia"), ("week", "Semana"), ("month", "Mês"), ("year", "Ano")], max_length=8)),
                ("start_date", models.DateField()),
                ("end_date", models.DateField()),
                ("platform", models.CharField(blank=True, max_length=120)),
                ("niche", models.CharField(blank=True, max_length=120)),
                ("metric_keys", models.JSONField(default=list)),
                ("status", models.CharField(choices=[("queued", "Na fila"), ("processing", "Em geração"), ("ready", "Disponível"), ("failed", "Falhou")], db_index=True, default="queued", max_length=12)),
                ("file", models.FileField(blank=True, storage=reports.storage.PrivateReportStorage(), upload_to="pdf_reports/")),
                ("attempt_count", models.PositiveSmallIntegerField(default=0)),
                ("error_message", models.CharField(blank=True, max_length=500)),
                ("requested_at", models.DateTimeField(auto_now_add=True)),
                ("generated_at", models.DateTimeField(blank=True, null=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "ordering": ["-requested_at", "-pk"],
            },
        ),
        migrations.AddIndex(
            model_name="pdfreport",
            index=models.Index(fields=["user", "status", "requested_at"], name="reports_user_st_dt_idx"),
        ),
    ]
