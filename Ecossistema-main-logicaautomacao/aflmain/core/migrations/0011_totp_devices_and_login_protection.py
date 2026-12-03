from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0010_perfil_usuario_dados_conta"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="AccountSecuritySettings",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("totp_secret_encrypted", models.TextField(blank=True, default="")),
                ("totp_enabled", models.BooleanField(default=False)),
                ("totp_pending_expires_at", models.DateTimeField(blank=True, null=True)),
                ("totp_last_counter", models.BigIntegerField(blank=True, null=True)),
                ("security_version", models.PositiveIntegerField(default=0)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("owner", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="security_settings", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="TrustedDevice",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("device_type", models.CharField(choices=[("BROWSER", "Navegador"), ("DESKTOP", "Aplicativo desktop")], default="BROWSER", max_length=12)),
                ("label", models.CharField(default="Dispositivo confiável", max_length=120)),
                ("token_hash", models.CharField(max_length=64, unique=True)),
                ("user_agent", models.CharField(blank=True, default="", max_length=512)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("last_used_at", models.DateTimeField(blank=True, null=True)),
                ("expires_at", models.DateTimeField(db_index=True)),
                ("revoked_at", models.DateTimeField(blank=True, null=True)),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="trusted_devices", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "ordering": ["-last_used_at", "-created_at"],
                "indexes": [models.Index(fields=["owner", "revoked_at"], name="core_trusted_owner_rev_idx")],
            },
        ),
        migrations.CreateModel(
            name="LoginThrottle",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("key_hash", models.CharField(max_length=64, unique=True)),
                ("failed_attempts", models.PositiveSmallIntegerField(default=0)),
                ("locked_until", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("owner", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="login_throttles", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="AccountRecoveryToken",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("purpose", models.CharField(choices=[("UNLOCK", "Liberação de bloqueio de login")], default="UNLOCK", max_length=12)),
                ("token_hash", models.CharField(max_length=64, unique=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("expires_at", models.DateTimeField(db_index=True)),
                ("consumed_at", models.DateTimeField(blank=True, null=True)),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="security_recovery_tokens", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="SecurityEvent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("event_type", models.CharField(choices=[
                    ("LOGIN_FAILED", "Falha de login"),
                    ("LOGIN_LOCKED", "Login bloqueado"),
                    ("LOGIN_SUCCEEDED", "Login concluído"),
                    ("TOTP_SETUP_STARTED", "Configuração de TOTP iniciada"),
                    ("TOTP_ENABLED", "TOTP ativado"),
                    ("TOTP_DISABLED", "TOTP desativado"),
                    ("TOTP_FAILED", "Falha de verificação TOTP"),
                    ("RECOVERY_EMAIL_SENT", "E-mail de recuperação enviado"),
                    ("RECOVERY_EMAIL_FAILED", "Falha no envio de recuperação"),
                    ("RECOVERY_COMPLETED", "Bloqueio liberado por e-mail"),
                    ("DEVICE_TRUSTED", "Dispositivo confiável cadastrado"),
                    ("DEVICE_REVOKED", "Dispositivo confiável revogado"),
                ], db_index=True, max_length=32)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("owner", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="security_events", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at"]},
        ),
    ]
