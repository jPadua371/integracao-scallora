from django.contrib.auth import get_user_model
from django.test import TestCase

from core.data_provenance import (
    DataIdentityConflict,
    DataOwnershipError,
    build_deduplication_key,
    create_data_relationship,
    data_quality_summary,
    find_provenance_target,
    mark_provenance_duplicate,
    provenance_queryset,
    record_provenance,
    relationship_queryset,
)
from core.models import Afiliado, DataProvenance, DataRelationship, Produto

User = get_user_model()


class DataProvenanceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="data-owner@example.com",
            email="data-owner@example.com",
            password="SenhaSegura123!",
        )
        self.other_user = User.objects.create_user(
            username="other-owner@example.com",
            email="other-owner@example.com",
            password="SenhaSegura123!",
        )
        self.product = Produto.objects.create(
            owner=self.user,
            marketplace="MAGALU",
            categoria="Casa",
            nome="Produto A",
            url_produto="https://www.example.com/produto-a",
        )
        self.other_product = Produto.objects.create(
            owner=self.other_user,
            marketplace="MAGALU",
            categoria="Casa",
            nome="Produto B",
            url_produto="https://www.example.com/produto-b",
        )
        self.second_product = Produto.objects.create(
            owner=self.user,
            marketplace="MAGALU",
            categoria="Casa",
            nome="Produto C",
            url_produto="https://www.example.com/produto-c",
        )

    def register(self, record=None, **overrides):
        values = {
            "user": self.user,
            "source_system": "marketplace_catalog",
            "platform": "magalu",
            "entity_type": "product",
            "external_id": "product-001",
            "payload": {"title": "Produto A"},
        }
        values.update(overrides)
        return record_provenance(record or self.product, **values)

    def test_same_external_identity_is_idempotent_for_same_business_record(self):
        first, created_first = self.register()
        second, created_second = self.register(payload={"title": "Produto A atualizado"})

        self.assertTrue(created_first)
        self.assertFalse(created_second)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(DataProvenance.objects.count(), 1)
        self.assertNotEqual(second.payload_sha256, "")

    def test_external_identity_cannot_be_reassigned_to_another_record(self):
        self.register()
        with self.assertRaises(DataIdentityConflict):
            self.register(record=self.second_product)

    def test_external_identity_is_scoped_by_source_and_platform(self):
        self.register()
        another, created = self.register(
            source_system="another_marketplace_feed",
            platform="amazon",
        )
        self.assertTrue(created)
        self.assertEqual(DataProvenance.objects.count(), 2)
        self.assertEqual(another.platform, "amazon")

    def test_missing_external_identity_does_not_create_an_invented_dedupe_key(self):
        first, _ = self.register(external_id="", deduplication_key="")
        second, _ = self.register(external_id="", deduplication_key="")
        self.assertNotEqual(first.pk, second.pk)
        self.assertEqual(DataProvenance.objects.count(), 2)

    def test_explicit_deduplication_key_can_be_looked_up_without_value_matching(self):
        key = build_deduplication_key(file_sha256="a" * 64, row_number=2)
        provenance, created = self.register(external_id="", deduplication_key=key)
        self.assertTrue(created)
        found = find_provenance_target(
            user=self.user,
            source_system="marketplace_catalog",
            platform="magalu",
            entity_type="product",
            deduplication_key=key,
        )
        self.assertEqual(found.pk, self.product.pk)
        self.assertEqual(provenance.content_object.pk, self.product.pk)

    def test_invalid_deduplication_key_is_rejected(self):
        with self.assertRaises(ValueError):
            self.register(external_id="", deduplication_key="not-a-sha256")

    def test_user_cannot_register_another_users_record(self):
        with self.assertRaises(DataOwnershipError):
            self.register(record=self.other_product)

    def test_queries_are_scoped_to_user(self):
        self.register()
        other_item, _ = record_provenance(
            self.other_product,
            user=self.other_user,
            source_system="marketplace_catalog",
            platform="magalu",
            entity_type="product",
            external_id="other-001",
        )
        self.assertEqual(provenance_queryset(self.user).count(), 1)
        self.assertEqual(provenance_queryset(self.other_user).count(), 1)
        self.assertNotEqual(other_item.user_id, self.user.pk)
        with self.assertRaises(DataOwnershipError):
            provenance_queryset(self.user, record=self.other_product)

    def test_duplicate_status_must_point_to_canonical_record_in_same_account(self):
        canonical, _ = self.register(external_id="canonical-001")
        duplicate, _ = self.register(external_id="duplicate-001")
        mark_provenance_duplicate(duplicate, canonical)
        duplicate.refresh_from_db()
        self.assertEqual(duplicate.quality_status, "duplicate")
        self.assertEqual(duplicate.duplicate_of_id, canonical.pk)

        foreign, _ = record_provenance(
            self.other_product,
            user=self.other_user,
            source_system="marketplace_catalog",
            platform="magalu",
            entity_type="product",
            external_id="foreign-001",
        )
        with self.assertRaises(DataOwnershipError):
            mark_provenance_duplicate(canonical, foreign)

    def test_duplicate_status_rejects_a_different_source_scope(self):
        canonical, _ = self.register(external_id="canonical-scope")
        other_scope, _ = self.register(
            external_id="other-scope", source_system="different_source"
        )
        with self.assertRaises(ValueError):
            mark_provenance_duplicate(other_scope, canonical)

    def test_quality_summary_reports_counts_for_current_user(self):
        self.register(external_id="product-001")
        self.register(external_id="product-002")
        record_provenance(
            self.other_product,
            user=self.other_user,
            source_system="another_source",
            platform="",
            entity_type="product",
            external_id="secret-001",
        )
        summary = data_quality_summary(self.user)
        self.assertEqual(summary["statuses"]["imported"], 2)
        self.assertEqual(len(summary["sources"]), 1)

    def test_collector_persists_product_and_affiliate_link_provenance(self):
        from magalu_bot.persistencia.django_db import salvar_produto_resultado

        product = salvar_produto_resultado(
            execucao_id=None,
            categoria="Casa",
            url_produto="https://www.example.com/coletado",
            dados={
                "marketplace": "MAGALU",
                "nome": "Produto coletado",
                "preco_atual": "49,90",
                "link_afiliado": "https://www.example.com/afiliado?src=scallora",
            },
            owner_id=self.user.pk,
        )
        self.assertTrue(DataProvenance.objects.filter(
            user=self.user, source_system="collector_catalog", entity_type="product",
            content_type__model="produto", object_id=product.pk,
        ).exists())
        self.assertTrue(DataProvenance.objects.filter(
            user=self.user, source_system="affiliate_link_capture", entity_type="affiliate_link",
            object_id=product.afiliado.pk,
        ).exists())
        self.assertTrue(DataRelationship.objects.filter(
            user=self.user, relationship_type="product_link",
            source_object_id=product.pk, target_object_id=product.afiliado.pk,
        ).exists())


class DataRelationshipTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="relationship-owner@example.com",
            email="relationship-owner@example.com",
            password="SenhaSegura123!",
        )
        self.other_user = User.objects.create_user(
            username="relationship-other@example.com",
            email="relationship-other@example.com",
            password="SenhaSegura123!",
        )
        self.product = Produto.objects.create(
            owner=self.user,
            marketplace="MAGALU",
            categoria="Casa",
            nome="Produto",
            url_produto="https://www.example.com/relacionamento",
        )
        self.affiliate = Afiliado.objects.create(
            produto=self.product,
            link_afiliado="https://www.example.com/affiliate",
            status="OK",
        )
        self.other_product = Produto.objects.create(
            owner=self.other_user,
            marketplace="MAGALU",
            categoria="Casa",
            nome="Outro",
            url_produto="https://www.example.com/other",
        )

    def test_explicit_internal_foreign_key_relation_is_idempotent(self):
        first, created_first = create_data_relationship(
            self.product,
            self.affiliate,
            user=self.user,
            relationship_type="product_link",
            match_method="internal_fk",
            evidence_reference=f"core.Afiliado.produto_id={self.product.pk}",
        )
        second, created_second = create_data_relationship(
            self.product,
            self.affiliate,
            user=self.user,
            relationship_type="product_link",
            match_method="internal_fk",
            evidence_reference=f"core.Afiliado.produto_id={self.product.pk}",
        )
        self.assertTrue(created_first)
        self.assertFalse(created_second)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(relationship_queryset(self.user, record=self.product).count(), 1)

    def test_relation_between_different_users_is_rejected(self):
        with self.assertRaises(DataOwnershipError):
            create_data_relationship(
                self.product,
                self.other_product,
                user=self.user,
                relationship_type="other",
                match_method="manual_documented",
                evidence_reference="Documento de exemplo",
            )

    def test_relation_requires_evidence_and_persisted_records(self):
        with self.assertRaises(ValueError):
            create_data_relationship(
                self.product,
                self.affiliate,
                user=self.user,
                relationship_type="product_link",
                match_method="internal_fk",
                evidence_reference="",
            )
        unsaved = Produto(marketplace="MAGALU", categoria="Casa", url_produto="https://www.example.com/unsaved")
        with self.assertRaises(ValueError):
            create_data_relationship(
                self.product,
                unsaved,
                user=self.user,
                relationship_type="other",
                match_method="manual_documented",
                evidence_reference="Ainda não salvo",
            )

    def test_self_relationship_is_rejected(self):
        with self.assertRaises(ValueError):
            create_data_relationship(
                self.product,
                self.product,
                user=self.user,
                relationship_type="other",
                match_method="internal_fk",
                evidence_reference="Mesmo ID",
            )

    def test_deleting_business_record_removes_generic_metadata(self):
        provenance, _ = record_provenance(
            self.product,
            user=self.user,
            source_system="catalog",
            platform="magalu",
            entity_type="product",
            external_id="to-delete",
        )
        relationship, _ = create_data_relationship(
            self.product,
            self.affiliate,
            user=self.user,
            relationship_type="product_link",
            match_method="internal_fk",
            evidence_reference=f"core.Afiliado.produto_id={self.product.pk}",
        )
        self.product.delete()
        self.assertFalse(DataProvenance.objects.filter(pk=provenance.pk).exists())
        self.assertFalse(DataRelationship.objects.filter(pk=relationship.pk).exists())
