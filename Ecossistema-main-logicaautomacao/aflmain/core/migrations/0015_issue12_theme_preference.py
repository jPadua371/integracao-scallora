from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0014_issue11_product_catalog_personalization")]

    operations = [
        migrations.AddField(
            model_name="perfilusuario",
            name="theme_preference",
            field=models.CharField(choices=[("light", "Claro"), ("dark", "Escuro")], default="light", max_length=8),
        ),
    ]
