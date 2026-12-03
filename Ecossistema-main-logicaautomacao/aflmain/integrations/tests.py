from datetime import timedelta
import json
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError
from django.db import connection as db_connection
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from ads_manager.models import MetaApplicationCredential
from core.credential_crypto import CredentialCipherError, decrypt_user_payload
from integrations.models import (
    AffiliateLinkAction,
    IntegrationSyncRun,
    IntegrationTutorial,
    MarketplaceConnection,
    MarketplaceRecord,
)
from integrations.services.imports import confirm_historical_file, preview_historical_file
from integrations.services.providers import (
    provider_capabilities,
    IntegrationError,
    request_json,
    sync_magalu_seller_orders,
    validate_affiliate_url,
    amazon_get_items,
)
from core.models import Afiliado, DataProvenance, DataRelationship, Produto
from ltv.models import Commission, Marketplace as LTVMarketplace


User = get_user_model()


class MarketplaceReverseRelationTests(SimpleTestCase):
    """Prevent reverse accessor/query-name collisions on AUTH_USER_MODEL."""

    def test_integration_marketplace_record_uses_its_own_reverse_names(self):
        field = MarketplaceRecord._meta.get_field("user")
        self.assertEqual(
            field.remote_field.get_accessor_name(),
            "integration_marketplace_records",
        )
        self.assertEqual(
            field.related_query_name(),
            "integration_marketplace_records",
        )

    def test_ltv_marketplace_keeps_its_existing_reverse_names(self):
        field = LTVMarketplace._meta.get_field("user")
        self.assertEqual(field.remote_field.get_accessor_name(), "marketplace_records")
        self.assertEqual(field.related_query_name(), "marketplace_records")

    def test_marketplace_reverse_names_are_distinct(self):
        integration_field = MarketplaceRecord._meta.get_field("user")
        ltv_field = LTVMarketplace._meta.get_field("user")
        self.assertNotEqual(
            integration_field.remote_field.get_accessor_name(),
            ltv_field.remote_field.get_accessor_name(),
        )
        self.assertNotEqual(
            integration_field.related_query_name(),
            ltv_field.related_query_name(),
        )


class IntegrationHttpPolicyTests(TestCase):
    @patch("integrations.services.providers.time.sleep")
    @patch("integrations.services.providers.requests.request")
    def test_oauth_post_is_not_retried_after_transient_http_error(self, request_mock, sleep_mock):
        response = request_mock.return_value
        response.status_code = 503
        response.headers = {}
        response.content = b""
        with self.assertRaises(IntegrationError):
            request_json("POST", "https://id.example.test/oauth/token", data={"code": "one-time"})
        request_mock.assert_called_once()
        sleep_mock.assert_not_called()

    @patch("integrations.services.providers.time.sleep")
    @patch("integrations.services.providers.requests.request")
    def test_safe_get_retries_transient_http_errors_with_limit(self, request_mock, sleep_mock):
        response = request_mock.return_value
        response.status_code = 503
        response.headers = {}
        response.content = b""
        with self.assertRaises(IntegrationError):
            request_json("GET", "https://api.example.test/resource")
        self.assertEqual(request_mock.call_count, 3)
        self.assertEqual(sleep_mock.call_count, 2)


class IntegrationHubTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="integration-owner",
            email="integration-owner@example.com",
            password="SenhaSegura123!",
        )

    def test_dashboard_requires_login_and_is_scoped_to_authenticated_user(self):
        response = self.client.get("/integracoes/")
        self.assertEqual(response.status_code, 302)
        self.client.force_login(self.user)
        response = self.client.get("/integracoes/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Central de Integrações")
        self.assertEqual(IntegrationTutorial.objects.filter(active=True).count(), 4)
        self.assertContains(response, "passo a passo")

    def test_shopee_and_unavailable_capabilities_are_not_reported_as_active(self):
        caps = provider_capabilities()
        self.assertFalse(caps["shopee"]["catalog"])
        self.assertFalse(caps["shopee"]["affiliate_link"])
        self.assertFalse(caps["shopee"]["history_api"])
        self.assertIn("help.shopee.com.br", caps["shopee"]["docs"])
        self.assertIn("manual", caps["shopee"]["note"].lower())

    def test_amazon_link_requires_official_host_and_exact_partner_tag(self):
        credentials = {"partner_tag": "scallora-20"}
        valid_url = "https://www.amazon.com.br/dp/B012345678?tag=scallora-20"
        self.assertTrue(validate_affiliate_url("amazon", valid_url, credentials)[0])
        self.assertFalse(validate_affiliate_url(
            "amazon", "https://example.com/dp/B012345678?tag=scallora-20", credentials
        )[0])
        self.assertFalse(validate_affiliate_url(
            "amazon", "http://www.amazon.com.br/dp/B012345678?tag=scallora-20", credentials
        )[0])
        self.assertFalse(validate_affiliate_url(
            "amazon", "https://www.amazon.com.br/dp/B012345678?tag=other-20", credentials
        )[0])

    def test_historical_import_requires_external_id_and_explicit_brl(self):
        csv_data = (
            "external_id,amount,sale_date,status,marketplace,currency\n"
            "commission-001,12.50,2026-10-01,approved,Amazon,BRL\n"
            ",8.00,2026-10-02,pending,Amazon,BRL\n"
            "commission-003,7.00,2026-10-03,pending,Amazon,USD\n"
        ).encode("utf-8")
        upload = SimpleUploadedFile("commissions.csv", csv_data, content_type="text/csv")
        result = preview_historical_file(upload, self.user, "amazon")
        batch = result["batch"]
        self.assertEqual(batch.total_rows, 3)
        self.assertEqual(batch.preview_json[0]["errors"], [])
        self.assertTrue(any("ID externo" in item for item in batch.preview_json[1]["errors"]))
        self.assertTrue(any("BRL" in item for item in batch.preview_json[2]["errors"]))

    def test_duplicate_external_ids_inside_one_file_are_rejected_in_preview(self):
        csv_data = (
            "external_id,amount,sale_date,status,marketplace,currency\n"
            "commission-repeat,12.50,2026-10-01,approved,Amazon,BRL\n"
            "commission-repeat,8.00,2026-10-02,pending,Amazon,BRL\n"
        ).encode("utf-8")
        upload = SimpleUploadedFile("duplicate-ids.csv", csv_data, content_type="text/csv")
        result = preview_historical_file(upload, self.user, "amazon")
        rows = result["batch"].preview_json
        self.assertEqual(rows[0]["errors"], [])
        self.assertTrue(any("repetido" in error for error in rows[1]["errors"]))
        with self.assertRaisesMessage(ValidationError, "ainda existem linhas com erro"):
            confirm_historical_file(result["run"], self.user)

    def test_same_historical_file_creates_only_one_preview_and_one_commit(self):
        csv_data = (
            "external_id,amount,sale_date,status,marketplace,currency\n"
            "commission-unique,22.40,2026-10-01,approved,Amazon,BRL\n"
        ).encode("utf-8")
        upload1 = SimpleUploadedFile("commissions.csv", csv_data, content_type="text/csv")
        first = preview_historical_file(upload1, self.user, "amazon")
        upload2 = SimpleUploadedFile("commissions.csv", csv_data, content_type="text/csv")
        second = preview_historical_file(upload2, self.user, "amazon")
        self.assertIn("batch", first)
        self.assertEqual(second["existing"].pk, first["run"].pk)
        result = confirm_historical_file(first["run"], self.user)
        self.assertEqual(result["imported"], 1)
        self.assertEqual(Commission.objects.filter(user=self.user).count(), 1)
        self.assertEqual(first["run"].status, "success")

    @override_settings(CREDENTIAL_ENCRYPTION_KEY="integration-test-key")
    @patch("integrations.services.providers.request_json")
    def test_amazon_get_items_uses_asin_marketplace_and_partner_tag(self, request_mock):
        connection = MarketplaceConnection.objects.create(
            user=self.user,
            provider="amazon",
            status="connected",
            access_token="already-issued-token",
            token_expires_at=timezone.now() + timedelta(hours=1),
            credential_payload=json.dumps({
                "client_id": "credential-id",
                "client_secret": "credential-secret",
                "partner_tag": "scallora-20",
                "marketplace": "www.amazon.com.br",
            }),
        )
        request_mock.return_value = {"itemsResult": {"items": []}}
        amazon_get_items(connection, "B012345678")
        self.assertEqual(request_mock.call_args.args[:2], (
            "POST", "https://creatorsapi.amazon/catalog/v1/getItems"
        ))
        self.assertEqual(
            request_mock.call_args.kwargs["json_body"]["itemIds"], ["B012345678"]
        )
        self.assertEqual(
            request_mock.call_args.kwargs["json_body"]["partnerTag"], "scallora-20"
        )
        self.assertEqual(
            request_mock.call_args.kwargs["headers"]["x-marketplace"], "www.amazon.com.br"
        )
        self.assertTrue(request_mock.call_args.kwargs["retry_safe"])

    @override_settings(CREDENTIAL_ENCRYPTION_KEY="integration-test-key")
    @patch("integrations.views.amazon_get_items")
    def test_amazon_products_screen_persists_only_api_returned_validated_affiliate_link(self, api_mock):
        self.client.force_login(self.user)
        connection = MarketplaceConnection.objects.create(
            user=self.user,
            provider="amazon",
            status="connected",
            credential_payload=json.dumps({
                "client_id": "amazon-client-id",
                "client_secret": "amazon-client-secret",
                "partner_tag": "scallora-20",
                "marketplace": "www.amazon.com.br",
            }),
        )
        product = Produto.objects.create(
            owner=self.user,
            marketplace="AMAZON",
            categoria="Teste",
            nome="Produto de teste",
            url_produto="https://www.amazon.com.br/dp/B012345678",
        )
        api_mock.return_value = {"itemsResult": {"items": [{
            "asin": "B012345678",
            "detailPageURL": "https://www.amazon.com.br/dp/B012345678?tag=scallora-20",
        }]}}
        response = self.client.post(f"/integracoes/produtos/{product.pk}/gerar-link-amazon/")
        self.assertEqual(response.status_code, 302)
        affiliate = Afiliado.objects.get(produto=product)
        self.assertEqual(affiliate.status, "OK")
        self.assertEqual(affiliate.link_afiliado, "https://www.amazon.com.br/dp/B012345678?tag=scallora-20")
        action = AffiliateLinkAction.objects.get(product=product)
        self.assertEqual(action.state, "link_validated")
        self.assertTrue(DataProvenance.objects.filter(
            user=self.user, source_system="amazon_creators_api", entity_type="affiliate_link"
        ).exists())
        self.assertTrue(DataRelationship.objects.filter(
            user=self.user, relationship_type="product_link"
        ).exists())
        self.assertEqual(connection.status, "connected")

    @override_settings(CREDENTIAL_ENCRYPTION_KEY="integration-test-key")
    def test_marketplace_tokens_are_encrypted_in_database(self):
        connection = MarketplaceConnection.objects.create(
            user=self.user,
            provider="mercado_livre",
            access_token="access-secret-token",
            refresh_token="refresh-secret-token",
        )
        table = MarketplaceConnection._meta.db_table
        with db_connection.cursor() as cursor:
            cursor.execute(
                f"SELECT access_token, refresh_token FROM {table} WHERE id = %s",
                [connection.pk],
            )
            stored_access, stored_refresh = cursor.fetchone()
        self.assertNotIn("access-secret-token", stored_access)
        self.assertNotIn("refresh-secret-token", stored_refresh)
        connection.refresh_from_db()
        self.assertEqual(connection.get_access_token(), "access-secret-token")
        self.assertEqual(connection.get_refresh_token(), "refresh-secret-token")


class MagaluSellerSyncTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="magalu-owner", password="x")
        self.connection = MarketplaceConnection.objects.create(
            user=self.user,
            provider="magalu",
            status="connected",
            access_token="already-issued-token",
            token_expires_at=timezone.now() + timedelta(hours=2),
        )
        self.run = IntegrationSyncRun.objects.create(
            user=self.user, connection=self.connection, provider="magalu",
            source="api", operation="marketplace_sync", status="running",
        )

    @patch("integrations.services.providers.request_json")
    def test_sync_is_idempotent_and_keeps_seller_orders_separate_from_commissions(self, request_mock):
        order = {
            "code": "ORDER-100",
            "status": "paid",
            "purchased_at": "2026-10-20T12:30:00-03:00",
            "amounts": {"total": 25990, "normalizer": 100, "currency": "BRL"},
            "items": [{"id": "SKU-1"}],
            "channel": {"id": "STORE-1", "alias": "Loja Teste"},
        }
        request_mock.return_value = [order]
        first = sync_magalu_seller_orders(
            self.connection, run=self.run, page_size=1, max_pages=1
        )
        self.assertEqual(first["created"], 1)
        self.assertTrue(first["partial"])
        self.assertEqual(MarketplaceRecord.objects.count(), 1)
        record = MarketplaceRecord.objects.get()
        self.assertEqual(record.amount, Decimal("259.90"))
        self.assertEqual(record.currency, "BRL")
        self.assertNotIn("buyer", record.summary)
        self.assertEqual(Commission.objects.filter(user=self.user).count(), 0)

        request_mock.return_value = [order]
        second = sync_magalu_seller_orders(
            self.connection, run=self.run, offset_start=0, page_size=1, max_pages=1
        )
        self.assertEqual(second["created"], 0)
        self.assertEqual(second["skipped"], 1)
        self.assertEqual(MarketplaceRecord.objects.count(), 1)

    def test_link_action_state_is_explicit_and_user_owned(self):
        product = Produto.objects.create(
            owner=self.user,
            marketplace="AMAZON",
            categoria="Teste",
            nome="Produto Amazon",
            url_produto="https://www.amazon.com.br/dp/B012345678",
        )
        action = AffiliateLinkAction.objects.create(
            user=self.user, connection=None, product=product,
            provider="amazon", state="manual_action_required",
        )
        self.assertEqual(action.state, "manual_action_required")
        self.assertEqual(action.user_id, product.owner_id)


class MagaluResumeViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="resume-owner", password="x")
        self.client.force_login(self.user)
        self.connection = MarketplaceConnection.objects.create(
            user=self.user, provider="magalu", status="connected",
        )

    @patch("integrations.views.sync_magalu_seller_orders")
    def test_old_failed_checkpoint_is_not_resumed_after_newer_success(self, sync_mock):
        older = IntegrationSyncRun.objects.create(
            user=self.user, connection=self.connection, provider="magalu",
            source="api", operation="marketplace_sync", status="failed",
            checkpoint={"offset": 400},
            started_at=timezone.now() - timedelta(hours=2),
        )
        IntegrationSyncRun.objects.create(
            user=self.user, connection=self.connection, provider="magalu",
            source="api", operation="marketplace_sync", status="success",
            checkpoint={"offset": 600},
            started_at=timezone.now() - timedelta(hours=1),
        )
        sync_mock.return_value = {
            "partial": False, "errors": 0, "total": 0, "created": 0,
            "updated": 0, "skipped": 0,
        }
        response = self.client.post(f"/integracoes/magalu/{self.connection.pk}/sincronizar-pedidos/")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(sync_mock.call_args.kwargs["offset_start"], 0)
        self.assertNotEqual(older.pk, sync_mock.call_args.kwargs["run"].pk)

    @patch("integrations.views.sync_magalu_seller_orders")
    def test_latest_failed_checkpoint_is_resumed(self, sync_mock):
        failed = IntegrationSyncRun.objects.create(
            user=self.user, connection=self.connection, provider="magalu",
            source="api", operation="marketplace_sync", status="failed",
            checkpoint={"offset": 120},
            started_at=timezone.now() - timedelta(minutes=10),
        )
        sync_mock.return_value = {
            "partial": False, "errors": 0, "total": 0, "created": 0,
            "updated": 0, "skipped": 0,
        }
        response = self.client.post(f"/integracoes/magalu/{self.connection.pk}/sincronizar-pedidos/")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(sync_mock.call_args.kwargs["offset_start"], 120)
        self.assertNotEqual(failed.pk, sync_mock.call_args.kwargs["run"].pk)


class Issue12CredentialConfigurationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="issue12-owner", password="SenhaSegura123!")
        self.other = User.objects.create_user(username="issue12-other", password="SenhaSegura123!")
        self.client.force_login(self.user)

    @override_settings(CREDENTIAL_ENCRYPTION_KEY="issue12-test-master-key")
    def test_marketplace_credentials_are_encrypted_per_user_and_per_account(self):
        first = MarketplaceConnection.objects.create(user=self.user, provider="amazon", account_label="Amazon A")
        first.set_credentials({"client_id": "id-a", "client_secret": "secret-a", "partner_tag": "tag-a"})
        first.save(update_fields=["credentials_ciphertext", "credential_payload"])
        second = MarketplaceConnection.objects.create(user=self.user, provider="amazon", account_label="Amazon B")
        second.set_credentials({"client_id": "id-b", "client_secret": "secret-b", "partner_tag": "tag-b"})
        second.save(update_fields=["credentials_ciphertext", "credential_payload"])
        other = MarketplaceConnection.objects.create(user=self.other, provider="amazon", account_label="Amazon outro")
        other.set_credentials({"client_id": "id-a", "client_secret": "secret-a", "partner_tag": "tag-a"})
        other.save(update_fields=["credentials_ciphertext", "credential_payload"])

        self.assertNotEqual(first.credentials_ciphertext, second.credentials_ciphertext)
        self.assertNotEqual(first.credentials_ciphertext, other.credentials_ciphertext)
        self.assertEqual(first.get_credentials()["partner_tag"], "tag-a")
        self.assertEqual(second.get_credentials()["partner_tag"], "tag-b")
        with self.assertRaises(CredentialCipherError):
            decrypt_user_payload(self.other.pk, first._credential_namespace(), first.credentials_ciphertext)

        with db_connection.cursor() as cursor:
            cursor.execute(
                f"SELECT credentials_ciphertext FROM {MarketplaceConnection._meta.db_table} WHERE id = %s",
                [first.pk],
            )
            stored = cursor.fetchone()[0]
        self.assertNotIn("secret-a", stored)
        self.assertNotIn("id-a", stored)

    @override_settings(CREDENTIAL_ENCRYPTION_KEY="issue12-test-master-key")
    def test_oauth_tokens_are_encrypted_per_user_and_account(self):
        first = MarketplaceConnection.objects.create(user=self.user, provider="mercado_livre")
        second = MarketplaceConnection.objects.create(user=self.user, provider="mercado_livre")
        first.set_access_token("access-A")
        first.set_refresh_token("refresh-A")
        first.save(update_fields=["access_token", "refresh_token", "access_token_ciphertext", "refresh_token_ciphertext"])
        second.set_access_token("access-B")
        second.set_refresh_token("refresh-B")
        second.save(update_fields=["access_token", "refresh_token", "access_token_ciphertext", "refresh_token_ciphertext"])

        self.assertNotEqual(first.access_token_ciphertext, second.access_token_ciphertext)
        self.assertNotEqual(first.refresh_token_ciphertext, second.refresh_token_ciphertext)
        self.assertNotIn("access-A", first.access_token_ciphertext)
        self.assertNotIn("refresh-A", first.refresh_token_ciphertext)
        self.assertEqual(first.get_access_token(), "access-A")
        self.assertEqual(second.get_refresh_token(), "refresh-B")
        first.refresh_from_db()
        self.assertEqual(first.access_token, "")
        self.assertEqual(first.refresh_token, "")

    @override_settings(CREDENTIAL_ENCRYPTION_KEY="issue12-test-master-key")
    def test_user_can_keep_multiple_accounts_for_same_marketplace(self):
        a = MarketplaceConnection.objects.create(user=self.user, provider="amazon", account_label="Conta A")
        b = MarketplaceConnection.objects.create(user=self.user, provider="amazon", account_label="Conta B")
        self.assertEqual(
            MarketplaceConnection.objects.filter(user=self.user, provider="amazon").count(), 2
        )
        self.assertNotEqual(a.pk, b.pk)

    @override_settings(CREDENTIAL_ENCRYPTION_KEY="issue12-test-master-key")
    @patch("integrations.views.issue_amazon_access_token")
    def test_blank_secret_fields_on_edit_preserve_saved_amazon_credentials(self, token_mock):
        connection = MarketplaceConnection.objects.create(
            user=self.user, provider="amazon", account_label="Conta principal", status="connected",
        )
        connection.set_credentials({
            "client_id": "existing-id", "client_secret": "existing-secret",
            "partner_tag": "existing-tag", "marketplace": "www.amazon.com.br",
        })
        connection.save(update_fields=["credentials_ciphertext", "credential_payload"])
        token_mock.return_value = {"access_token": "mock-access-token", "expires_in": 3600}

        self.client.force_login(self.user)
        response = self.client.post("/integracoes/configuracoes/amazon/salvar/", {
            "connection_id": connection.pk,
            "account_label": "Conta principal",
            "client_id": "",
            "client_secret": "",
            "partner_tag": "",
            "marketplace": "www.amazon.com.br",
        })
        self.assertEqual(response.status_code, 302)
        connection.refresh_from_db()
        self.assertEqual(connection.get_credentials()["client_id"], "existing-id")
        self.assertEqual(connection.get_credentials()["client_secret"], "existing-secret")
        self.assertEqual(connection.get_credentials()["partner_tag"], "existing-tag")

    @override_settings(CREDENTIAL_ENCRYPTION_KEY="issue12-test-master-key")
    def test_shopee_credentials_are_saved_without_claiming_api_validation(self):
        self.client.force_login(self.user)
        response = self.client.post("/integracoes/configuracoes/shopee/salvar/", {
            "account_label": "Shopee afiliados",
            "app_id": "shopee-app-id",
            "app_secret": "shopee-app-secret",
            "affiliate_id": "affiliate-123",
        })
        self.assertEqual(response.status_code, 302)
        account = MarketplaceConnection.objects.get(user=self.user, provider="shopee")
        self.assertEqual(account.get_credentials()["app_id"], "shopee-app-id")
        self.assertNotIn("shopee-app-secret", account.credentials_ciphertext)
        self.assertEqual(account.metadata["affiliate_api_connector"], "not_implemented")
        self.assertEqual(account.status, "not_connected")

    @override_settings(CREDENTIAL_ENCRYPTION_KEY="issue12-test-master-key")
    @patch("integrations.views.amazon_get_items")
    @patch("integrations.views.secrets.choice")
    def test_amazon_affiliate_rotation_uses_each_selected_account_without_mixing(self, choice_mock, api_mock):
        first = MarketplaceConnection.objects.create(
            user=self.user, provider="amazon", status="connected", account_label="Amazon A",
        )
        first.set_credentials({
            "client_id": "client-A", "client_secret": "secret-A", "partner_tag": "tag-a-20",
            "marketplace": "www.amazon.com.br",
        })
        first.save(update_fields=["credentials_ciphertext", "credential_payload"])
        second = MarketplaceConnection.objects.create(
            user=self.user, provider="amazon", status="connected", account_label="Amazon B",
        )
        second.set_credentials({
            "client_id": "client-B", "client_secret": "secret-B", "partner_tag": "tag-b-20",
            "marketplace": "www.amazon.com.br",
        })
        second.save(update_fields=["credentials_ciphertext", "credential_payload"])
        product = Produto.objects.create(
            owner=self.user, marketplace="AMAZON", categoria="Teste", nome="Produto rotativo",
            url_produto="https://www.amazon.com.br/dp/B012345678",
        )
        self.client.force_login(self.user)
        selected_ids = [first.pk, second.pk]
        def select_account(options):
            desired_id = selected_ids.pop(0)
            return next(item for item in options if item[0].pk == desired_id)
        choice_mock.side_effect = select_account

        def api_response(connection, asin):
            credentials = connection.get_credentials()
            tag = credentials["partner_tag"]
            return {"itemsResult": {"items": [{
                "asin": asin,
                "detailPageURL": f"https://www.amazon.com.br/dp/{asin}?tag={tag}",
            }]}}
        api_mock.side_effect = api_response

        self.client.post(f"/integracoes/produtos/{product.pk}/gerar-link-amazon/")
        self.client.post(f"/integracoes/produtos/{product.pk}/gerar-link-amazon/")
        actions = list(AffiliateLinkAction.objects.filter(product=product).order_by("pk"))
        self.assertEqual([action.connection_id for action in actions], [first.pk, second.pk])
        self.assertTrue(all(action.state == "link_validated" for action in actions))
        self.assertEqual(api_mock.call_args_list[0].args[0].get_credentials()["partner_tag"], "tag-a-20")
        self.assertEqual(api_mock.call_args_list[1].args[0].get_credentials()["partner_tag"], "tag-b-20")
        self.assertIn("tag-b-20", Afiliado.objects.get(produto=product).link_afiliado)

    @override_settings(CREDENTIAL_ENCRYPTION_KEY="issue12-test-master-key")
    def test_meta_application_secret_is_encrypted_and_multiple_apps_are_supported(self):
        first = MetaApplicationCredential.objects.create(user=self.user, label="Meta A", credentials_ciphertext="")
        first.set_credentials({"app_id": "app-a", "app_secret": "secret-a", "redirect_uri": "https://a.example/callback"})
        first.save(update_fields=["credentials_ciphertext", "updated_at"])
        second = MetaApplicationCredential.objects.create(user=self.user, label="Meta B", credentials_ciphertext="")
        second.set_credentials({"app_id": "app-b", "app_secret": "secret-b", "redirect_uri": "https://b.example/callback"})
        second.save(update_fields=["credentials_ciphertext", "updated_at"])
        self.assertEqual(MetaApplicationCredential.objects.filter(user=self.user).count(), 2)
        self.assertEqual(first.get_credentials()["app_secret"], "secret-a")
        self.assertNotIn("secret-a", first.credentials_ciphertext)

    def test_configuration_page_is_owner_scoped_and_never_renders_saved_secret(self):
        with override_settings(CREDENTIAL_ENCRYPTION_KEY="issue12-test-master-key"):
            account = MarketplaceConnection.objects.create(user=self.user, provider="shopee", account_label="Shopee A")
            account.set_credentials({"app_id": "visible-id", "app_secret": "never-render-this"})
            account.save(update_fields=["credentials_ciphertext", "credential_payload"])
        self.client.force_login(self.user)
        response = self.client.get("/integracoes/configuracoes/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Configurar Shopee")
        self.assertContains(response, "App Secret")
        self.assertNotContains(response, "never-render-this")
        self.assertNotContains(response, "outra-conta-secret")

    @override_settings(MERCADOLIVRE_CLIENT_ID="env-id", MERCADOLIVRE_CLIENT_SECRET="env-secret", MERCADOLIVRE_REDIRECT_URI="http://localhost/callback")
    def test_explicit_account_oauth_credentials_never_fall_back_field_by_field_to_env(self):
        from integrations.services.providers import oauth_authorization_url
        with self.assertRaises(IntegrationError):
            oauth_authorization_url("mercado_livre", "state-a", credentials={"client_id": "account-id"})
        url = oauth_authorization_url("mercado_livre", "state-env", credentials=None)
        self.assertIn("client_id=env-id", url)

    @override_settings(
        CREDENTIAL_ENCRYPTION_KEY="issue12-test-master-key",
        MERCADOLIVRE_CLIENT_ID="global-env-id",
        MERCADOLIVRE_CLIENT_SECRET="global-env-secret",
        MERCADOLIVRE_REDIRECT_URI="http://env.example/callback",
    )
    def test_editing_partial_account_does_not_complete_missing_fields_from_env(self):
        connection = MarketplaceConnection.objects.create(
            user=self.user, provider="mercado_livre", account_label="Conta parcial",
        )
        connection.set_credentials({"client_id": "account-only-id"})
        connection.save(update_fields=["credentials_ciphertext", "credential_payload"])
        self.client.force_login(self.user)

        response = self.client.post(
            f"/integracoes/configuracoes/mercado_livre/salvar/",
            {"connection_id": connection.pk, "account_label": "Conta parcial"},
        )

        self.assertEqual(response.status_code, 302)
        connection.refresh_from_db()
        saved = connection.get_credentials()
        self.assertEqual(saved, {"client_id": "account-only-id"})
        self.assertNotIn("global-env-secret", connection.credentials_ciphertext)
        self.assertNotIn("global-env-id", connection.credentials_ciphertext)
