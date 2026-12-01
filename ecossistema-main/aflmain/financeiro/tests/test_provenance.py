import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from core.models import DataProvenance
from financeiro.models import Commission, Expense
from financeiro.services.automacao import import_inbox_file


class ROIImportProvenanceTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="roi-provenance@example.com", password="SenhaSegura123!"
        )
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

    def create_csv(self, filename, content):
        path = Path(self.temp_dir.name) / filename
        path.write_text(content, encoding="utf-8")
        return path

    def test_expense_import_registers_stable_file_line_identity(self):
        path = self.create_csv(
            "investimentos.csv",
            "descricao;valor;data;categoria\nHospedagem;29,90;2026-11-01;ferramentas\n",
        )
        imported, _message = import_inbox_file(self.user, path, "investimentos")

        self.assertEqual(imported, 1)
        expense = Expense.objects.get(user=self.user, description="Hospedagem")
        provenance = DataProvenance.objects.get(
            user=self.user, source_system="roi_inbox_import", entity_type="expense"
        )
        self.assertEqual(provenance.content_object.pk, expense.pk)
        self.assertEqual(len(provenance.deduplication_key), 64)
        self.assertEqual(provenance.source_reference, "investimentos.csv#linha=2")

        repeated, message = import_inbox_file(self.user, path, "investimentos")
        self.assertEqual(repeated, 0)
        self.assertIn("já processado", message)
        self.assertEqual(Expense.objects.filter(user=self.user).count(), 1)


    def test_identical_expense_rows_remain_distinct_by_file_line_identity(self):
        path = self.create_csv(
            "duas-despesas.csv",
            "descricao;valor;data;categoria\nHospedagem;29,90;2026-11-01;ferramentas\nHospedagem;29,90;2026-11-01;ferramentas\n",
        )
        imported, _message = import_inbox_file(self.user, path, "investimentos")

        self.assertEqual(imported, 2)
        expenses = Expense.objects.filter(user=self.user, description="Hospedagem")
        self.assertEqual(expenses.count(), 2)
        identities = list(
            DataProvenance.objects.filter(
                user=self.user, source_system="roi_inbox_import", entity_type="expense"
            ).values_list("deduplication_key", flat=True)
        )
        self.assertEqual(len(identities), 2)
        self.assertEqual(len(set(identities)), 2)

    def test_manual_expense_import_uses_file_and_row_and_is_idempotent(self):
        self.client.force_login(self.user)
        content = (
            "descricao;valor;data;categoria\n"
            "Hospedagem;29,90;2026-11-01;ferramentas\n"
            "Hospedagem;29,90;2026-11-01;ferramentas\n"
        ).encode("utf-8")

        preview = self.client.post(
            reverse("roi:import_expenses"),
            {"arquivo": SimpleUploadedFile("manual.csv", content, content_type="text/csv")},
        )
        self.assertEqual(preview.status_code, 200)
        confirmed = self.client.post(reverse("roi:import_expenses"), {"confirmar": "1"})
        self.assertEqual(confirmed.status_code, 302)
        self.assertEqual(Expense.objects.filter(user=self.user, description="Hospedagem").count(), 2)
        first_count = DataProvenance.objects.filter(
            user=self.user, source_system="roi_manual_expense_csv", entity_type="expense"
        ).count()
        self.assertEqual(first_count, 2)

        # Enviar o mesmo arquivo novamente não cria uma segunda cópia das linhas.
        preview_again = self.client.post(
            reverse("roi:import_expenses"),
            {"arquivo": SimpleUploadedFile("manual.csv", content, content_type="text/csv")},
        )
        self.assertEqual(preview_again.status_code, 200)
        confirmed_again = self.client.post(reverse("roi:import_expenses"), {"confirmar": "1"})
        self.assertEqual(confirmed_again.status_code, 302)
        self.assertEqual(Expense.objects.filter(user=self.user, description="Hospedagem").count(), 2)

    def test_commission_import_uses_order_or_transaction_identity(self):
        path = self.create_csv(
            "comissoes.csv",
            "marketplace;comissao;pedido;transacao;data;status\nMagalu;5,00;pedido-123;tx-456;2026-11-01;aprovada\n",
        )
        imported, _message = import_inbox_file(self.user, path, "comissoes")

        self.assertEqual(imported, 1)
        commission = Commission.objects.get(user=self.user, order_id="pedido-123")
        provenance = DataProvenance.objects.get(
            user=self.user, source_system="roi_inbox_import", entity_type="commission"
        )
        self.assertEqual(provenance.external_id, "order:pedido-123")
        self.assertEqual(provenance.content_object.pk, commission.pk)
