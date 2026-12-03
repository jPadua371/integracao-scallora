from datetime import datetime, timezone as dt_timezone
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.test import TestCase, Client, SimpleTestCase
from django.urls import reverse

from affiliate_capture.models import AffiliateCategory, AffiliateOfferTemplate
from affiliate_capture.services.default_templates import NATIVE_TEMPLATES
from affiliate_capture.services.link_filter import inspect_message_links, identify_product_link
from affiliate_capture.services.runtime import HistoryGroup, _event_terminal, select_latest_links, parse_chat_ref
from affiliate_capture.services.templates import ensure_defaults, render_offer


class LinkFilterTests(SimpleTestCase):
    def test_accepts_amazon_current_short_link_seen_in_capture(self):
        self.assertEqual(identify_product_link("https://link.amazon/B08NC1lof"), "amazon")

    def test_accepts_marketplace_direct_product_links(self):
        self.assertEqual(identify_product_link("https://www.amazon.com.br/dp/B08N5WRWNW"), "amazon")
        self.assertEqual(identify_product_link("https://shopee.com.br/product/123/456"), "shopee")
        self.assertEqual(identify_product_link("https://produto.mercadolivre.com.br/MLB-1234567890"), "mercadolivre")

    def test_rejects_group_redirect_and_generic_search(self):
        self.assertIsNone(identify_product_link("https://meugrupo.link/oferta/abc123"))
        self.assertIsNone(identify_product_link("https://shopee.com.br/search?keyword=fone"))
        self.assertIsNone(identify_product_link("http://amazon.com.br/dp/B08N5WRWNW"))

    def test_keeps_valid_product_and_discards_invalid_secondary_url(self):
        message = SimpleNamespace(
            message="Oferta https://link.amazon/B08NC1lof\nCanal https://meugrupo.link/abc123",
            entities=[], reply_markup=None,
        )
        valid, rejected = inspect_message_links([message])
        self.assertEqual(len(valid), 1)
        self.assertEqual(valid[0].marketplace, "amazon")
        self.assertEqual(rejected, ["https://meugrupo.link/abc123"])

    def test_deduplicates_same_url_in_text_and_entities(self):
        message = SimpleNamespace(
            message="https://link.amazon/B08NC1lof",
            entities=[SimpleNamespace(url="https://link.amazon/B08NC1lof")],
            reply_markup=None,
        )
        valid, rejected = inspect_message_links([message])
        self.assertEqual(len(valid), 1)
        self.assertEqual(rejected, [])

    def test_accepts_marketplace_shortener_but_not_arbitrary_shortener(self):
        self.assertEqual(identify_product_link("https://amzn.to/abc123"), "amazon")
        self.assertIsNone(identify_product_link("https://bit.ly/abc123"))


class RuntimeHelperTests(SimpleTestCase):
    def test_partial_destination_failure_is_retryable(self):
        self.assertFalse(_event_terminal("PARTIAL_DESTINATION_FAILURE"))
        self.assertTrue(_event_terminal("COMPLETED"))
        self.assertTrue(_event_terminal("COMPLETED_WITH_WARNINGS"))

    def test_parse_chat_ref(self):
        self.assertEqual(parse_chat_ref("-100123456"), -100123456)
        self.assertEqual(parse_chat_ref("https://t.me/my_channel"), "@my_channel")
        self.assertEqual(parse_chat_ref("https://t.me/my_channel/123"), "@my_channel")
        self.assertEqual(parse_chat_ref("https://t.me/s/my_channel/123"), "@my_channel")
        self.assertEqual(parse_chat_ref("https://t.me/c/123456/77"), -100123456)

    def test_select_latest_links_global(self):
        from affiliate_capture.services.link_filter import LinkCandidate
        older = HistoryGroup("old", "1", [], [LinkCandidate("https://link.amazon/AAAA1111", "amazon")], datetime(2026, 1, 1, tzinfo=dt_timezone.utc), 1)
        newer = HistoryGroup("new", "2", [], [LinkCandidate("https://link.amazon/BBBB2222", "amazon")], datetime(2026, 1, 2, tzinfo=dt_timezone.utc), 2)
        selected = select_latest_links([older, newer], 1)
        self.assertEqual([item.event_key for item in selected], ["new"])


class AffiliateCaptureAccessTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.superuser = User.objects.create_superuser(username="capture-admin", email="admin@example.test", password="Safe-Password-123")
        self.staff = User.objects.create_user(username="capture-staff", password="Safe-Password-123", is_staff=True)
        self.client = Client()

    def test_anonymous_user_must_authenticate(self):
        response = self.client.get(reverse("affiliate_capture:dashboard"))
        self.assertEqual(response.status_code, 302)

    def test_staff_without_superuser_is_forbidden(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("affiliate_capture:dashboard"))
        self.assertEqual(response.status_code, 403)

    def test_superuser_can_open_dashboard_and_defaults_are_seeded(self):
        self.client.force_login(self.superuser)
        response = self.client.get(reverse("affiliate_capture:dashboard"))
        self.assertEqual(response.status_code, 200)
        categories = AffiliateCategory.objects.filter(owner=self.superuser)
        templates = AffiliateOfferTemplate.objects.filter(owner=self.superuser, is_native=True)
        self.assertEqual(categories.count(), 8)
        self.assertEqual(templates.count(), sum(len(value) for value in NATIVE_TEMPLATES.values()))

    def test_normal_user_cannot_read_status_api(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("affiliate_capture:status_json"))
        self.assertEqual(response.status_code, 403)

    def test_normal_user_cannot_post_start(self):
        self.client.force_login(self.staff)
        response = self.client.post(reverse("affiliate_capture:start_worker"))
        self.assertEqual(response.status_code, 403)


class TemplateTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_superuser(username="template-admin", email="template@example.test", password="Safe-Password-123")
        self.categories = ensure_defaults(self.owner)

    def test_eight_categories_and_forty_templates(self):
        self.assertEqual(len(self.categories), 8)
        self.assertEqual(AffiliateOfferTemplate.objects.filter(owner=self.owner, is_native=True).count(), 40)

    def test_render_falls_back_when_less_than_two_active_templates(self):
        category = self.categories["cozinha"]
        AffiliateOfferTemplate.objects.filter(owner=self.owner, category=category).update(active=False)
        messages = [SimpleNamespace(message="Liquidificador 500W\nR$ 99,90", text=None)]
        from affiliate_capture.services.link_filter import LinkCandidate
        rendered = render_offer(self.owner, category, messages, [LinkCandidate("https://link.amazon/B08NC1lof", "amazon")], [])
        self.assertIn("Liquidificador", rendered)
        self.assertIn("R$ 99,90", rendered)
        self.assertIn("https://link.amazon/B08NC1lof", rendered)

    def test_template_variables_are_formatted(self):
        category = self.categories["cozinha"]
        AffiliateOfferTemplate.objects.filter(owner=self.owner, category=category).update(active=False)
        AffiliateOfferTemplate.objects.create(owner=self.owner, category=category, name="A", body="{product}\n{link}", active=True)
        AffiliateOfferTemplate.objects.create(owner=self.owner, category=category, name="B", body="Achado: {product}\n{link}", active=True)
        messages = [SimpleNamespace(message="Panela elétrica", text=None)]
        from affiliate_capture.services.link_filter import LinkCandidate
        rendered = render_offer(self.owner, category, messages, [LinkCandidate("https://link.amazon/B08NC1lof", "amazon")], [])
        self.assertIn("Panela elétrica", rendered)
        self.assertIn("https://link.amazon/B08NC1lof", rendered)

class ScalloraTelegramPublisherTests(TestCase):
    def test_retry_after_longer_than_safe_wait_is_not_bypassed(self):
        from unittest.mock import Mock, patch
        from core.publicacao import _telegram_post

        response = Mock()
        response.status_code = 429
        response.ok = False
        response.json.return_value = {"ok": False, "error_code": 429, "description": "Too Many Requests", "parameters": {"retry_after": 901}}
        response.text = "Too Many Requests"
        with patch("core.publicacao.requests.post", return_value=response) as post:
            with self.assertRaisesRegex(RuntimeError, "retry_after=901"):
                _telegram_post("https://api.telegram.org/botTEST/sendMessage", json_payload={"chat_id": "-1001", "text": "test"})
        self.assertEqual(post.call_count, 1)
