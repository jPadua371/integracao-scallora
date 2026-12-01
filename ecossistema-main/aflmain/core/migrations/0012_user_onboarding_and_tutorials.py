from django.db import migrations, models


def seed_tutorial_placeholders(apps, schema_editor):
    Tutorial = apps.get_model("core", "OnboardingTutorial")
    placeholders = (
        ("BEGINNER", "Tutorial para quem está começando"),
        ("EXPERIENCED", "Tutorial para quem já atua no mercado"),
    )
    for level, title in placeholders:
        Tutorial.objects.get_or_create(
            experience_level=level,
            defaults={"title": title, "video_url": "", "is_active": False},
        )


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0011_totp_devices_and_login_protection"),
    ]

    operations = [
        migrations.AddField(
            model_name="perfilusuario",
            name="onboarding_preferences_completed",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="perfilusuario",
            name="onboarding_completed",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="perfilusuario",
            name="affiliate_market_experience",
            field=models.BooleanField(blank=True, null=True),
        ),
        migrations.CreateModel(
            name="OnboardingTutorial",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("experience_level", models.CharField(choices=[("BEGINNER", "Ainda não tenho experiência"), ("EXPERIENCED", "Já tenho experiência")], max_length=12, unique=True)),
                ("title", models.CharField(max_length=160)),
                ("video_url", models.URLField(blank=True, default="", help_text="URL completa do vídeo (HTTP ou HTTPS). Configure e teste o destino antes de ativar o tutorial.", max_length=500)),
                ("is_active", models.BooleanField(default=False, help_text="Ative somente depois de configurar a URL do vídeo.")),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "verbose_name": "tutorial de onboarding",
                "verbose_name_plural": "tutoriais de onboarding",
                "ordering": ["experience_level"],
            },
        ),
        migrations.RunPython(seed_tutorial_placeholders, migrations.RunPython.noop),
    ]
