from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse

from core.models import OnboardingTutorial, PerfilUsuario

User = get_user_model()


class OnboardingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="onboarding@example.com",
            email="onboarding@example.com",
            password="SenhaForte123!",
        )
        self.profile = PerfilUsuario.objects.create(
            owner=self.user,
            onboarding_preferences_completed=False,
            onboarding_completed=False,
        )
        self.client.force_login(self.user)

    def preferences_payload(self, **overrides):
        payload = {
            "meta_investimento_mensal": "750.00",
            "meta_retorno_mensal": "1800.00",
            "plataformas_divulgacao": ["MAGALU", "SHOPEE"],
            "nicho": "Casa e decoração",
        }
        payload.update(overrides)
        return payload

    def save_preferences(self):
        return self.client.post(reverse("onboarding"), self.preferences_payload())

    def configure_tutorial(self, level, title, url, active=True):
        tutorial, _ = OnboardingTutorial.objects.get_or_create(
            experience_level=level,
            defaults={"title": title, "video_url": url, "is_active": active},
        )
        tutorial.title = title
        tutorial.video_url = url
        tutorial.is_active = active
        tutorial.save()
        return tutorial

    def test_onboarding_requires_authentication(self):
        self.client.logout()
        response = self.client.get(reverse("onboarding"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_new_account_sees_preferences_form(self):
        response = self.client.get(reverse("onboarding"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Vamos definir seus objetivos")
        self.assertContains(response, "Em quais plataformas pretende divulgar?", html=False)

    def test_preferences_are_saved_to_the_authenticated_users_profile(self):
        response = self.save_preferences()
        self.assertRedirects(response, reverse("onboarding"))
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.meta_investimento_mensal, Decimal("750.00"))
        self.assertEqual(self.profile.meta_retorno_mensal, Decimal("1800.00"))
        self.assertEqual(self.profile.plataformas_divulgacao, ["MAGALU", "SHOPEE"])
        self.assertEqual(self.profile.nicho, "Casa e decoração")
        self.assertTrue(self.profile.onboarding_preferences_completed)
        self.assertFalse(self.profile.onboarding_completed)

        response = self.client.get(reverse("onboarding"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Você já tem experiência no mercado de afiliados?")
        self.assertContains(response, 'id="experienceModal"')

    def test_optional_preferences_can_be_saved_without_inventing_values(self):
        response = self.client.post(reverse("onboarding"), {})
        self.assertRedirects(response, reverse("onboarding"))
        self.profile.refresh_from_db()
        self.assertIsNone(self.profile.meta_investimento_mensal)
        self.assertIsNone(self.profile.meta_retorno_mensal)
        self.assertEqual(self.profile.plataformas_divulgacao, [])
        self.assertEqual(self.profile.nicho, "")
        self.assertTrue(self.profile.onboarding_preferences_completed)

    def test_negative_amounts_and_unknown_platform_are_rejected(self):
        response = self.client.post(reverse("onboarding"), self.preferences_payload(meta_investimento_mensal="-1"))
        self.assertEqual(response.status_code, 200)
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.onboarding_preferences_completed)
        self.assertIsNone(self.profile.meta_investimento_mensal)

        response = self.client.post(reverse("onboarding"), self.preferences_payload(plataformas_divulgacao=["UNKNOWN"]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Selecione uma plataforma válida.", html=False)
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.onboarding_preferences_completed)

    def test_beginner_is_redirected_to_configured_beginner_tutorial(self):
        self.save_preferences()
        tutorial = self.configure_tutorial(
            "BEGINNER", "Comece no mercado de afiliados", "https://videos.example.com/iniciante",
        )
        response = self.client.post(reverse("onboarding"), {"step": "experience", "experienced": "no"})
        self.assertRedirects(response, tutorial.video_url, fetch_redirect_response=False)
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.affiliate_market_experience)
        self.assertTrue(self.profile.onboarding_completed)

    def test_experienced_user_is_redirected_to_configured_experienced_tutorial(self):
        self.save_preferences()
        tutorial = self.configure_tutorial(
            "EXPERIENCED", "Aprimore sua operação", "https://videos.example.com/experiente",
        )
        response = self.client.post(reverse("onboarding"), {"step": "experience", "experienced": "yes"})
        self.assertRedirects(response, tutorial.video_url, fetch_redirect_response=False)
        self.profile.refresh_from_db()
        self.assertTrue(self.profile.affiliate_market_experience)
        self.assertTrue(self.profile.onboarding_completed)

    def test_missing_tutorial_does_not_block_completion_or_claim_a_video_was_sent(self):
        self.save_preferences()
        response = self.client.post(reverse("onboarding"), {"step": "experience", "experienced": "no"})
        self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)
        self.assertTrue(any(
            "ainda não há um tutorial em vídeo ativo" in str(message).lower()
            for message in get_messages(response.wsgi_request)
        ))
        self.profile.refresh_from_db()
        self.assertTrue(self.profile.onboarding_completed)
        self.assertFalse(self.profile.affiliate_market_experience)

    def test_inactive_tutorial_is_not_used(self):
        self.save_preferences()
        self.configure_tutorial(
            "BEGINNER", "Tutorial desativado", "https://videos.example.com/inativo", active=False,
        )
        response = self.client.post(reverse("onboarding"), {"step": "experience", "experienced": "no"})
        self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)
        self.profile.refresh_from_db()
        self.assertTrue(self.profile.onboarding_completed)

    def test_completed_onboarding_does_not_repeat(self):
        self.save_preferences()
        self.client.post(reverse("onboarding"), {"step": "experience", "experienced": "yes"})
        response = self.client.get(reverse("onboarding"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("home"))

    def test_home_redirects_new_account_until_onboarding_is_completed(self):
        response = self.client.get(reverse("home"))
        self.assertRedirects(response, reverse("onboarding"))

    def test_profile_preferences_remain_editable_after_onboarding(self):
        self.save_preferences()
        self.client.post(reverse("onboarding"), {"step": "experience", "experienced": "no"})
        profile_payload = {
            "nome": "Onboarding",
            "email": "onboarding@example.com",
            "telefone": "",
            "data_nascimento": "",
            "pais": "Brasil",
            "estado": "",
            "cidade": "",
            "timezone": "America/Sao_Paulo",
            "meta_investimento_mensal": "900.00",
            "meta_retorno_mensal": "2100.00",
            "plataformas_divulgacao": ["AMAZON"],
            "nicho": "Eletrônicos",
            "password": "",
            "password_confirm": "",
        }
        response = self.client.post(reverse("perfil"), profile_payload)
        self.assertRedirects(response, reverse("perfil"))
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.meta_investimento_mensal, Decimal("900.00"))
        self.assertEqual(self.profile.meta_retorno_mensal, Decimal("2100.00"))
        self.assertEqual(self.profile.plataformas_divulgacao, ["AMAZON"])
        self.assertEqual(self.profile.nicho, "Eletrônicos")

    def test_another_users_preferences_are_not_modified(self):
        other_user = User.objects.create_user(
            username="other-onboarding@example.com",
            email="other-onboarding@example.com",
            password="SenhaForte123!",
        )
        other_profile = PerfilUsuario.objects.create(
            owner=other_user,
            nicho="Nicho privado",
            onboarding_preferences_completed=False,
            onboarding_completed=False,
        )
        self.save_preferences()
        other_profile.refresh_from_db()
        self.assertEqual(other_profile.nicho, "Nicho privado")
        self.assertIsNone(other_profile.meta_investimento_mensal)
        self.assertFalse(other_profile.onboarding_preferences_completed)

    def test_old_profiles_default_to_completed_and_are_not_forced_through_onboarding(self):
        old_user = User.objects.create_user(
            username="legacy@example.com", email="legacy@example.com", password="SenhaForte123!",
        )
        legacy_profile = PerfilUsuario.objects.create(owner=old_user)
        self.assertTrue(legacy_profile.onboarding_preferences_completed)
        self.assertTrue(legacy_profile.onboarding_completed)
        self.assertIsNone(legacy_profile.affiliate_market_experience)

    def test_user_cannot_select_an_unsupported_experience_value(self):
        self.save_preferences()
        response = self.client.post(reverse("onboarding"), {"step": "experience", "experienced": "maybe"})
        self.assertEqual(response.status_code, 200)
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.onboarding_completed)
        self.assertIsNone(self.profile.affiliate_market_experience)


class OnboardingTutorialValidationTests(TestCase):
    def test_tutorial_rejects_non_http_url(self):
        tutorial = OnboardingTutorial(
            experience_level="BEGINNER",
            title="URL inválida",
            video_url="javascript:alert(1)",
        )
        from django.core.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            tutorial.full_clean()
