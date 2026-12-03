from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("core", "0013_data_provenance_and_relationships"),
        ("financeiro", "0001_initial"),
        ("integrations", "0002_integration_tutorials"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Notification",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kind", models.CharField(choices=[("financial_loss", "Alerta de prejuízo"), ("monthly_goal", "Meta mensal alcançada"), ("integration_failure", "Falha de integração")], db_index=True, max_length=32)),
                ("event_key", models.CharField(max_length=200)),
                ("title", models.CharField(max_length=180)),
                ("message", models.TextField()),
                ("severity", models.CharField(choices=[("info", "Informação"), ("warning", "Atenção"), ("danger", "Crítico")], default="info", max_length=12)),
                ("payload", models.JSONField(blank=True, default=dict)),
                ("source_provider", models.CharField(blank=True, default="", max_length=40)),
                ("source_operation", models.CharField(blank=True, default="", max_length=48)),
                ("is_read", models.BooleanField(default=False)),
                ("read_at", models.DateTimeField(blank=True, null=True)),
                ("is_resolved", models.BooleanField(default=False)),
                ("resolved_at", models.DateTimeField(blank=True, null=True)),
                ("occurred_at", models.DateTimeField(db_index=True, default=django.utils.timezone.now)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="scallora_notifications", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "ordering": ["-occurred_at", "-pk"],
                "indexes": [
                    models.Index(fields=["user", "is_read", "occurred_at"], name="notif_user_read_date_idx"),
                    models.Index(fields=["user", "is_resolved", "kind"], name="notif_user_res_kind_idx"),
                ],
                "constraints": [
                    models.UniqueConstraint(fields=("user", "event_key"), name="notif_user_event_key_uniq"),
                ],
            },
        ),
        migrations.CreateModel(
            name="NotificationEmailQuota",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("last_sent_at", models.DateTimeField(blank=True, null=True)),
                ("reserved_until", models.DateTimeField(blank=True, null=True)),
                ("reserved_token", models.CharField(blank=True, default="", max_length=64)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("user", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="notification_email_quota", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="NotificationEmailOutbox",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("status", models.CharField(choices=[("pending", "Pendente"), ("sending", "Em envio"), ("sent", "Enviado"), ("failed", "Falha definitiva")], db_index=True, default="pending", max_length=12)),
                ("attempts", models.PositiveSmallIntegerField(default=0)),
                ("available_at", models.DateTimeField(db_index=True, default=django.utils.timezone.now)),
                ("locked_until", models.DateTimeField(blank=True, null=True)),
                ("sent_at", models.DateTimeField(blank=True, null=True)),
                ("last_error", models.CharField(blank=True, default="", max_length=240)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("notification", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="email_outbox", to="notifications.notification")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="notification_email_outbox", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "ordering": ["available_at", "created_at"],
                "indexes": [models.Index(fields=["status", "available_at"], name="notif_outbox_status_due_idx")],
            },
        ),
        migrations.CreateModel(
            name="NotificationSignalState",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("signal_key", models.CharField(max_length=180)),
                ("state", models.CharField(default="unknown", max_length=24)),
                ("sequence", models.PositiveIntegerField(default=0)),
                ("last_value", models.DecimalField(blank=True, decimal_places=2, max_digits=16, null=True)),
                ("last_evaluated_at", models.DateTimeField(blank=True, null=True)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("current_notification", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="active_signal_states", to="notifications.notification")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="notification_signal_states", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "ordering": ["signal_key"],
                "indexes": [models.Index(fields=["user", "state"], name="notif_signal_user_state_idx")],
                "constraints": [models.UniqueConstraint(fields=("user", "signal_key"), name="notif_signal_user_key_uniq")],
            },
        ),
        migrations.CreateModel(
            name="NotificationTransition",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("action", models.CharField(choices=[("created", "Criada"), ("repeated_failure", "Falha repetida no mesmo episódio"), ("resolved", "Resolvida"), ("marked_read", "Marcada como lida"), ("email_queued", "E-mail enfileirado"), ("email_sent", "E-mail enviado"), ("email_failed", "Falha no envio do e-mail")], max_length=24)),
                ("details", models.JSONField(blank=True, default=dict)),
                ("created_at", models.DateTimeField(db_index=True, default=django.utils.timezone.now)),
                ("notification", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="transitions", to="notifications.notification")),
            ],
            options={
                "ordering": ["created_at", "pk"],
                "indexes": [models.Index(fields=["notification", "created_at"], name="notif_trans_date_idx")],
            },
        ),
    ]
