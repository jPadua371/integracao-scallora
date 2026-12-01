from decimal import Decimal
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse
from cpa.services.importer import json_safe_rows, parse_decimal, read_rows


class ImporterTests(SimpleTestCase):
    def upload(self, content):
        return SimpleUploadedFile("desempenho.csv", content.encode("utf-8"), content_type="text/csv")

    def test_brazilian_csv_and_objective_are_normalized(self):
        content = (
            "data;campanha;plataforma;gasto;cliques;conversoes;objetivo\n"
            "01/11/2026;Campanha A;Meta Ads;1.234,56;250;5;compra\n"
        )
        row = read_rows(self.upload(content))[0]
        self.assertEqual(row["spend"], Decimal("1234.56"))
        self.assertEqual(row["objective"], "purchase")
        self.assertEqual(row["errors"], [])

    def test_invalid_date_remains_visible_in_preview(self):
        content = "data;campanha;gasto;cliques;conversoes\nsem-data;Campanha;10,00;2;1\n"
        row = read_rows(self.upload(content))[0]
        safe = json_safe_rows([row])[0]
        self.assertEqual(safe["date"], "sem-data")
        self.assertTrue(safe["errors"])

    def test_excel_numeric_decimal_is_not_interpreted_as_thousands(self):
        self.assertEqual(parse_decimal(1.234), Decimal("1.23"))
        self.assertEqual(parse_decimal("1.234"), Decimal("1234.00"))


class ImportProvenanceTests(TestCase):
    def test_confirmed_csv_row_creates_aggregate_provenance_and_campaign_relation(self):
        user = get_user_model().objects.create_user(
            username="cpa-provenance@example.com", password="SenhaSegura123!"
        )
        from cpa.models import ImportBatch, PerformanceRecord
        from core.models import DataProvenance, DataRelationship

        batch = ImportBatch.objects.create(
            user=user,
            filename="meta.csv",
            rows_total=1,
            preview=[{
                "errors": [],
                "campaign": "Campanha de teste",
                "date": "2026-11-01",
                "spend": "10.00",
                "clicks": 25,
                "conversions": 2,
                "impressions": 100,
                "external_id": "row-meta-001",
                "platform": "Meta Ads",
                "channel": "Pago",
                "objective": "purchase",
                "conversion_label": "Compras",
            }],
        )
        self.client.force_login(user)
        response = self.client.post(
            reverse("cpa:import_data"),
            {"action": "confirm", "batch_id": batch.pk},
        )

        self.assertEqual(response.status_code, 302)
        record = PerformanceRecord.objects.get(user=user, external_id="row-meta-001")
        provenance = DataProvenance.objects.get(
            user=user, source_system="cpa_file_import", external_id="row-meta-001"
        )
        self.assertEqual(provenance.content_object.pk, record.pk)
        self.assertTrue(DataRelationship.objects.filter(
            user=user, relationship_type="campaign_performance",
            target_object_id=record.pk,
        ).exists())
