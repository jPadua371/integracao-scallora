from django.db import migrations, models


def mark_legacy_zero_sales_as_unknown(apps, schema_editor):
    """Antes desta issue, vendas_count não tinha fonte de escrita no produto.

    Os zeros eram apenas o default do campo e não representavam zero observado.
    Valores positivos, se existentes, são preservados.
    """
    Produto = apps.get_model("core", "Produto")
    Produto.objects.filter(vendas_count=0).update(vendas_count=None)


def restore_legacy_zero_sales(apps, schema_editor):
    Produto = apps.get_model("core", "Produto")
    Produto.objects.filter(vendas_count__isnull=True).update(vendas_count=0)


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0013_data_provenance_and_relationships"),
    ]

    operations = [
        migrations.AddField(
            model_name="produto",
            name="descricao",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AlterField(
            model_name="produto",
            name="vendas_count",
            field=models.PositiveIntegerField(blank=True, default=None, null=True),
        ),
        migrations.AddField(
            model_name="produtoquente",
            name="assinatura_contexto",
            field=models.CharField(blank=True, default="", max_length=64),
        ),
        migrations.AddField(
            model_name="produtoquente",
            name="versao_algoritmo",
            field=models.CharField(default="issue11-v1", max_length=24),
        ),
        migrations.RunPython(mark_legacy_zero_sales_as_unknown, restore_legacy_zero_sales),
    ]
