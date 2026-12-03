from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from core.models import PerfilUsuario
from financeiro.models import Commission, Expense, Marketplace
from integrations.models import IntegrationSyncRun

from .models import (
    Notification,
    NotificationEmailOutbox,
    NotificationEmailQuota,
    NotificationSignalState,
    NotificationTransition,
)
from .services import (
    enqueue_loss_email,
    evaluate_user_financial_notifications,
    process_notification_email_outbox,
    record_integration_failure,
    resolve_integration_failure,
)


User = get_user_model()


class NotificationServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="notifications-user", email="notifications@example.com", password="StrongPass!234"
        )
        self.profile = PerfilUsuario.objects.create(
            owner=self.user,
            timezone="America/Sao_Paulo",
            meta_retorno_mensal=Decimal("100.00"),
        )
        self.marketplace = Marketplace.objects.create(user=self.user, name="Magalu")
        self.today = timezone.localdate()

    def add_commission(self, amount, *, status="approved"):
        return Commission.objects.create(
            user=self.user,
            marketplace=self.marketplace,
            amount=Decimal(str(amount)),
            status=status,
            commission_date=self.today,
        )

    def add_expense(self, amount):
        return Expense.objects.create(
            user=self.user,
            description="Investimento de teste",
            amount=Decimal(str(amount)),
            date=self.today,
        )

    def test_loss_is_created_only_on_profitable_to_negative_transition(self):
        commission = self.add_commission("150.00")
        expense = self.add_expense("100.00")

        first = evaluate_user_financial_notifications(self.user, evaluation_date=self.today)
        self.assertEqual(first["status"], "available")
        self.assertFalse(Notification.objects.filter(kind="financial_loss").exists())

        commission.amount = Decimal("80.00")
        commission.save(update_fields=["amount", "updated_at"])
        second = evaluate_user_financial_notifications(self.user, evaluation_date=self.today)
        self.assertTrue(second["loss_alert_created"])
        self.assertEqual(Notification.objects.filter(user=self.user, kind="financial_loss").count(), 1)
        self.assertEqual(NotificationEmailOutbox.objects.filter(user=self.user).count(), 1)

        # Re-evaluating the same negative episode must not duplicate the alert or email.
        repeated = evaluate_user_financial_notifications(self.user, evaluation_date=self.today)
        self.assertFalse(repeated["loss_alert_created"])
        self.assertEqual(Notification.objects.filter(user=self.user, kind="financial_loss").count(), 1)
        self.assertEqual(NotificationEmailOutbox.objects.filter(user=self.user).count(), 1)

        # Recovery closes the active warning. A later positive-to-negative transition is a new episode.
        commission.amount = Decimal("130.00")
        commission.save(update_fields=["amount", "updated_at"])
        evaluate_user_financial_notifications(self.user, evaluation_date=self.today)
        first_alert = Notification.objects.get(kind="financial_loss")
        first_alert.refresh_from_db()
        self.assertTrue(first_alert.is_resolved)

        commission.amount = Decimal("70.00")
        commission.save(update_fields=["amount", "updated_at"])
        third = evaluate_user_financial_notifications(self.user, evaluation_date=self.today)
        self.assertTrue(third["loss_alert_created"])
        self.assertEqual(Notification.objects.filter(user=self.user, kind="financial_loss").count(), 2)
        self.assertEqual(NotificationEmailOutbox.objects.filter(user=self.user).count(), 2)
        self.assertEqual(expense.amount, Decimal("100.00"))

    def test_initial_negative_snapshot_does_not_generate_loss_alert(self):
        self.add_commission("50.00")
        self.add_expense("100.00")
        result = evaluate_user_financial_notifications(self.user, evaluation_date=self.today)
        self.assertFalse(result["loss_alert_created"])
        self.assertFalse(Notification.objects.filter(kind="financial_loss").exists())

        commission = Commission.objects.get(user=self.user)
        commission.amount = Decimal("150.00")
        commission.save(update_fields=["amount", "updated_at"])
        evaluate_user_financial_notifications(self.user, evaluation_date=self.today)
        commission.amount = Decimal("50.00")
        commission.save(update_fields=["amount", "updated_at"])
        result = evaluate_user_financial_notifications(self.user, evaluation_date=self.today)
        self.assertTrue(result["loss_alert_created"])

    def test_monthly_goal_uses_approved_commissions_and_creates_one_event_per_month(self):
        self.add_commission("120.00")
        self.add_commission("30.00", status="pending")
        self.add_expense("40.00")

        first = evaluate_user_financial_notifications(self.user, evaluation_date=self.today)
        second = evaluate_user_financial_notifications(self.user, evaluation_date=self.today)

        self.assertTrue(first["goal_alert_created"])
        self.assertFalse(second["goal_alert_created"])
        self.assertEqual(Notification.objects.filter(user=self.user, kind="monthly_goal").count(), 1)
        self.assertFalse(NotificationEmailOutbox.objects.filter(user=self.user).exists())

    def test_goal_alert_requires_the_same_green_thermometer_condition(self):
        commission = self.add_commission("120.00")
        expense = self.add_expense("130.00")

        first = evaluate_user_financial_notifications(self.user, evaluation_date=self.today)
        self.assertFalse(first["goal_alert_created"])
        self.assertFalse(Notification.objects.filter(kind="monthly_goal").exists())

        expense.amount = Decimal("110.00")
        expense.save(update_fields=["amount", "updated_at"])
        second = evaluate_user_financial_notifications(self.user, evaluation_date=self.today)
        self.assertTrue(second["goal_alert_created"])
        self.assertEqual(Notification.objects.filter(kind="monthly_goal").count(), 1)

    def test_insufficient_financial_inputs_do_not_become_zero_or_alert(self):
        self.add_commission("150.00")
        result = evaluate_user_financial_notifications(self.user, evaluation_date=self.today)
        self.assertEqual(result["status"], "insufficient_data")
        self.assertFalse(Notification.objects.exists())
        self.assertFalse(NotificationSignalState.objects.filter(user=self.user).exists())

    def test_integration_failures_are_grouped_until_success_then_new_episode_is_created(self):
        first, created = record_integration_failure(
            self.user, "magalu", "marketplace_sync", source_reference="MarketplaceConnection:8"
        )
        self.assertTrue(created)
        repeated, created_again = record_integration_failure(
            self.user, "magalu", "marketplace_sync", source_reference="MarketplaceConnection:8"
        )
        self.assertFalse(created_again)
        self.assertEqual(first.pk, repeated.pk)
        self.assertEqual(Notification.objects.filter(kind="integration_failure").count(), 1)
        self.assertEqual(repeated.payload["failure_count"], 2)

        self.assertTrue(resolve_integration_failure(
            self.user, "magalu", "marketplace_sync", source_reference="MarketplaceConnection:8"
        ))
        repeated.refresh_from_db()
        self.assertTrue(repeated.is_resolved)

        next_failure, next_created = record_integration_failure(
            self.user, "magalu", "marketplace_sync", source_reference="MarketplaceConnection:8"
        )
        self.assertTrue(next_created)
        self.assertNotEqual(first.pk, next_failure.pk)
        self.assertEqual(Notification.objects.filter(kind="integration_failure").count(), 2)
        self.assertFalse(NotificationEmailOutbox.objects.filter(user=self.user).exists())

    def test_integration_episodes_are_scoped_to_connection_or_external_account(self):
        account_a, _ = record_integration_failure(
            self.user, "meta_ads", "campaign_sync", source_reference="AdAccount:100"
        )
        account_b, _ = record_integration_failure(
            self.user, "meta_ads", "campaign_sync", source_reference="AdAccount:200"
        )
        self.assertNotEqual(account_a.pk, account_b.pk)

        self.assertTrue(resolve_integration_failure(
            self.user, "meta_ads", "campaign_sync", source_reference="AdAccount:100"
        ))
        account_a.refresh_from_db()
        account_b.refresh_from_db()
        self.assertTrue(account_a.is_resolved)
        self.assertFalse(account_b.is_resolved)

    def test_local_historical_file_import_failure_does_not_claim_connection_failure(self):
        run = IntegrationSyncRun.objects.create(
            user=self.user,
            provider="magalu",
            source="file",
            operation="history_import",
            status="running",
        )
        with self.captureOnCommitCallbacks(execute=True):
            run.finish("failed", error_message="Arquivo CSV inválido", error_items=1)
        self.assertFalse(Notification.objects.filter(user=self.user, kind="integration_failure").exists())

    def test_integration_sync_run_finish_emits_notification_after_commit(self):
        run = IntegrationSyncRun.objects.create(
            user=self.user,
            provider="mercado_livre",
            source="api",
            operation="marketplace_sync",
            status="running",
        )
        with self.captureOnCommitCallbacks(execute=True):
            run.finish("failed", error_message="Resposta externa indisponível", error_items=1)
        notification = Notification.objects.get(kind="integration_failure", user=self.user)
        self.assertIn("Mercado Livre", notification.title)

        with self.captureOnCommitCallbacks(execute=True):
            run.finish("success", total_items=1)
        notification.refresh_from_db()
        self.assertTrue(notification.is_resolved)

    def test_other_users_cannot_read_or_modify_notification(self):
        other = User.objects.create_user(
            username="other-user", email="other@example.com", password="StrongPass!234"
        )
        notification = Notification.objects.create(
            user=other,
            kind="monthly_goal",
            event_key="monthly_goal:other",
            title="Outro usuário",
            message="Privado",
        )
        client = Client()
        client.force_login(self.user)
        response = client.get(reverse("notifications:detail", args=[notification.pk]))
        self.assertEqual(response.status_code, 404)
        response = client.post(reverse("notifications:mark_read", args=[notification.pk]))
        self.assertEqual(response.status_code, 404)
        notification.refresh_from_db()
        self.assertFalse(notification.is_read)

    def test_mark_all_read_updates_records_and_history_only_for_owner(self):
        own = [
            Notification.objects.create(
                user=self.user,
                kind="monthly_goal",
                event_key=f"own:{index}",
                title=f"Minha {index}",
                message="Aviso",
            )
            for index in range(2)
        ]
        other = User.objects.create_user(username="another", email="another@example.com", password="Pass123!abcd")
        Notification.objects.create(
            user=other,
            kind="monthly_goal",
            event_key="other:1",
            title="De outra conta",
            message="Privado",
        )
        client = Client()
        client.force_login(self.user)
        response = client.post(reverse("notifications:mark_all_read"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Notification.objects.filter(user=self.user, is_read=False).count(), 0)
        self.assertEqual(Notification.objects.filter(user=other, is_read=False).count(), 1)
        self.assertEqual(NotificationTransition.objects.filter(notification__in=own, action="marked_read").count(), 2)


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    DEFAULT_FROM_EMAIL="Scallora <no-reply@example.com>",
)
class NotificationEmailOutboxTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="mail-user", email="mail@example.com", password="StrongPass!234"
        )

    def create_loss_outbox(self, event_key):
        notification = Notification.objects.create(
            user=self.user,
            kind="financial_loss",
            event_key=event_key,
            title="Alerta de prejuízo",
            message="Resultado operacional negativo observado.",
            payload={"period": "2026-11", "approved_commissions": "80.00", "investment_expenses": "100.00", "operational_result": "-20.00"},
        )
        return enqueue_loss_email(notification)

    def test_only_loss_notifications_can_be_queued_for_email(self):
        notification = Notification.objects.create(
            user=self.user,
            kind="monthly_goal",
            event_key="monthly_goal:mail-test",
            title="Meta alcançada",
            message="Meta",
        )
        with self.assertRaisesMessage(ValueError, "Somente alertas de prejuízo"):
            enqueue_loss_email(notification)

    def test_one_email_per_user_per_seven_days_is_persistent(self):
        self.create_loss_outbox("loss:one")
        self.create_loss_outbox("loss:two")
        now = timezone.now()
        result = process_notification_email_outbox(limit=10, now=now)
        self.assertEqual(result["sent"], 1)
        self.assertEqual(result["deferred"], 1)
        self.assertEqual(len(mail.outbox), 1)
        quota = NotificationEmailQuota.objects.get(user=self.user)
        self.assertEqual(quota.last_sent_at, now)
        deferred = NotificationEmailOutbox.objects.get(status="pending")
        self.assertGreaterEqual(deferred.available_at, now + timedelta(days=7))

        next_window = now + timedelta(days=7, seconds=1)
        result = process_notification_email_outbox(limit=10, now=next_window)
        self.assertEqual(result["sent"], 1)
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(NotificationEmailOutbox.objects.filter(status="sent").count(), 2)

    @patch("notifications.services.send_mail", side_effect=RuntimeError("smtp secret/private data"))
    def test_email_failure_does_not_delete_notification_and_is_retryable(self, send_mail_mock):
        outbox = self.create_loss_outbox("loss:failed-send")
        result = process_notification_email_outbox(limit=10)
        self.assertEqual(result["failed"], 1)
        self.assertTrue(Notification.objects.filter(pk=outbox.notification_id).exists())
        outbox.refresh_from_db()
        self.assertEqual(outbox.status, "pending")
        self.assertIn("RuntimeError", outbox.last_error)
        self.assertNotIn("smtp secret", outbox.last_error)
        self.assertEqual(outbox.attempts, 1)
        quota = NotificationEmailQuota.objects.get(user=self.user)
        self.assertIsNone(quota.last_sent_at)

    def test_invalid_email_outbox_is_failed_without_erasing_notification(self):
        self.user.email = ""
        self.user.save(update_fields=["email"])
        outbox = self.create_loss_outbox("loss:no-email")
        result = process_notification_email_outbox(limit=10)
        self.assertEqual(result["sent"], 0)
        outbox.refresh_from_db()
        self.assertEqual(outbox.status, "failed")
        self.assertTrue(Notification.objects.filter(pk=outbox.notification_id).exists())
