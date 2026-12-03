import logging
import uuid
from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import (
    Notification,
    NotificationEmailOutbox,
    NotificationEmailQuota,
    NotificationSignalState,
    NotificationTransition,
)

logger = logging.getLogger(__name__)
EMAIL_COOLDOWN = timedelta(days=7)
EMAIL_LOCK_DURATION = timedelta(minutes=5)
MAX_EMAIL_ATTEMPTS = 8

PROVIDER_LABELS = {
    "amazon": "Amazon",
    "magalu": "Magalu",
    "mercado_livre": "Mercado Livre",
    "shopee": "Shopee",
    "meta_ads": "Meta Ads",
}
OPERATION_LABELS = {
    "oauth": "autorização",
    "validate": "validação da conexão",
    "catalog_search": "busca de produtos",
    "affiliate_link": "geração de link afiliado",
    "history_import": "importação histórica",
    "marketplace_sync": "sincronização de dados",
    "campaign_sync": "sincronização de campanhas",
}


def _transition(notification, action, details=None):
    return NotificationTransition.objects.create(
        notification=notification,
        action=action,
        details=details or {},
    )


def _locked_signal_state(user, signal_key, *, default_state="unknown"):
    state, _ = NotificationSignalState.objects.get_or_create(
        user=user,
        signal_key=signal_key,
        defaults={"state": default_state},
    )
    return NotificationSignalState.objects.select_for_update().get(pk=state.pk)


def _create_notification(
    *, user, kind, event_key, title, message, severity, payload=None,
    source_provider="", source_operation="", occurred_at=None,
):
    notification, created = Notification.objects.get_or_create(
        user=user,
        event_key=event_key,
        defaults={
            "kind": kind,
            "title": title,
            "message": message,
            "severity": severity,
            "payload": payload or {},
            "source_provider": source_provider,
            "source_operation": source_operation,
            "occurred_at": occurred_at or timezone.now(),
        },
    )
    if created:
        _transition(notification, "created", {"kind": kind, "event_key": event_key})
    return notification, created


def _resolve_notification(notification, *, reason, details=None):
    if not notification or notification.is_resolved:
        return False
    now = timezone.now()
    notification.is_resolved = True
    notification.resolved_at = now
    notification.save(update_fields=["is_resolved", "resolved_at", "updated_at"])
    _transition(notification, "resolved", {"reason": reason, **(details or {})})
    return True


def record_integration_failure(
    user, provider, operation, *, source_reference="", error=None,
):
    """Abre um alerta por episódio; falhas repetidas são agregadas até uma recuperação."""
    provider = str(provider or "unknown")[:40]
    operation = str(operation or "unknown")[:48]
    scope_key = str(source_reference or f"Provider:{provider}").strip()[:80]
    signal_key = f"integration_failure:{provider}:{operation}:{scope_key}"[:180]
    provider_label = PROVIDER_LABELS.get(provider, provider.replace("_", " ").title())
    operation_label = OPERATION_LABELS.get(operation, operation.replace("_", " "))
    error_type = type(error).__name__ if error is not None else ""
    now = timezone.now()

    with transaction.atomic():
        state = _locked_signal_state(user, signal_key, default_state="inactive")
        details = {
            "provider": provider,
            "operation": operation,
            "source_reference": str(source_reference or "")[:160],
            "error_type": error_type[:80],
        }
        notification = state.current_notification
        if state.state == "active" and notification and not notification.is_resolved:
            payload = dict(notification.payload or {})
            payload["failure_count"] = int(payload.get("failure_count", 1)) + 1
            payload["latest_failure"] = details
            notification.payload = payload
            notification.occurred_at = now
            notification.save(update_fields=["payload", "occurred_at", "updated_at"])
            _transition(notification, "repeated_failure", details)
            state.last_evaluated_at = now
            state.metadata = details
            state.save(update_fields=["last_evaluated_at", "metadata", "updated_at"])
            return notification, False

        sequence = state.sequence + 1
        event_key = f"{signal_key}:{sequence}"[:200]
        notification, created = _create_notification(
            user=user,
            kind="integration_failure",
            event_key=event_key,
            title=f"Falha na conexão com {provider_label}",
            message=(
                f"A operação de {operation_label} em {provider_label} falhou. "
                "Consulte a Central de Integrações para ver o histórico e tentar novamente."
            ),
            severity="warning",
            payload={"failure_count": 1, "latest_failure": details},
            source_provider=provider,
            source_operation=operation,
            occurred_at=now,
        )
        state.state = "active"
        state.sequence = sequence
        state.current_notification = notification
        state.last_evaluated_at = now
        state.metadata = details
        state.save(update_fields=[
            "state", "sequence", "current_notification", "last_evaluated_at", "metadata", "updated_at"
        ])
        return notification, created


def resolve_integration_failure(user, provider, operation, *, source_reference=""):
    provider = str(provider or "unknown")[:40]
    operation = str(operation or "unknown")[:48]
    scope_key = str(source_reference or f"Provider:{provider}").strip()[:80]
    signal_key = f"integration_failure:{provider}:{operation}:{scope_key}"[:180]
    with transaction.atomic():
        state = NotificationSignalState.objects.select_for_update().filter(
            user=user, signal_key=signal_key
        ).first()
        if not state or state.state != "active":
            return False
        resolved = _resolve_notification(
            state.current_notification,
            reason="A operação posterior foi concluída com sucesso.",
            details={"source_reference": str(source_reference or "")[:160]},
        )
        state.state = "inactive"
        state.current_notification = None
        state.last_evaluated_at = timezone.now()
        state.save(update_fields=["state", "current_notification", "last_evaluated_at", "updated_at"])
        return resolved


def enqueue_loss_email(notification):
    """Apenas financial_loss pode criar uma mensagem na fila de e-mail."""
    if notification.kind != "financial_loss":
        raise ValueError("Somente alertas de prejuízo podem ser enviados por e-mail (RF016).")
    outbox, created = NotificationEmailOutbox.objects.get_or_create(
        notification=notification,
        defaults={"user": notification.user},
    )
    if created:
        _transition(notification, "email_queued", {"outbox_id": outbox.pk})
    return outbox


def evaluate_user_financial_notifications(user, *, evaluation_date=None):
    """Avalia o mês corrente usando exatamente a base local do termômetro do ROI Manager.

    Comparação válida apenas quando existem comissões aprovadas e despesas no mês.
    Ausência ou cobertura incompleta não vira zero nem muda o estado anterior.
    """
    from core.models import PerfilUsuario
    from financeiro.services.indicadores import dashboard_metrics

    today = evaluation_date or timezone.localdate()
    period_start = date(today.year, today.month, 1)
    period_key = today.strftime("%Y-%m")
    profile = PerfilUsuario.objects.filter(owner=user).first()
    if profile is None:
        return {"status": "no_profile"}

    metrics = dashboard_metrics(user, start=period_start, end=today)
    if metrics["profit_status"] != "available" or metrics["niche_scope_incomplete"]:
        return {
            "status": metrics["profit_status"],
            "period": period_key,
            "loss_alert_created": False,
            "goal_alert_created": False,
        }

    returned = Decimal(metrics["approved"] or 0)
    investment = Decimal(metrics["investment"] or 0)
    operational_result = returned - investment
    now = timezone.now()
    loss_signal_key = f"financial_loss:{period_key}"
    goal_signal_key = f"monthly_goal:{period_key}"
    loss_created = False
    goal_created = False

    with transaction.atomic():
        loss_state = _locked_signal_state(user, loss_signal_key, default_state="unknown")
        previous_state = loss_state.state

        if operational_result > 0:
            if previous_state == "loss" and loss_state.current_notification:
                _resolve_notification(
                    loss_state.current_notification,
                    reason="O resultado operacional deixou de estar negativo no mês.",
                    details={"returned": str(returned), "investment": str(investment)},
                )
                loss_state.current_notification = None
            loss_state.state = "profitable"
        elif operational_result < 0:
            if previous_state == "profitable":
                sequence = loss_state.sequence + 1
                event_key = f"financial_loss:{period_key}:{sequence}"
                notification, created = _create_notification(
                    user=user,
                    kind="financial_loss",
                    event_key=event_key,
                    title="Alerta de prejuízo",
                    message=(
                        "No ROI Manager, as despesas do mês superaram as comissões aprovadas "
                        "após um período de resultado operacional positivo. Confira os lançamentos."
                    ),
                    severity="danger",
                    payload={
                        "period": period_key,
                        "approved_commissions": str(returned),
                        "investment_expenses": str(investment),
                        "operational_result": str(operational_result),
                        "definition": "comissões aprovadas menos despesas do ROI Manager",
                    },
                    source_provider="roi_manager",
                    source_operation="monthly_financial_evaluation",
                    occurred_at=now,
                )
                if created:
                    enqueue_loss_email(notification)
                loss_state.sequence = sequence
                loss_state.current_notification = notification
                loss_created = created
            loss_state.state = "loss"
        else:
            if previous_state == "loss" and loss_state.current_notification:
                _resolve_notification(
                    loss_state.current_notification,
                    reason="Retorno e despesas ficaram em equilíbrio; não há mais déficit operacional.",
                    details={"returned": str(returned), "investment": str(investment)},
                )
                loss_state.current_notification = None
            loss_state.state = "neutral"

        loss_state.last_value = operational_result
        loss_state.last_evaluated_at = now
        loss_state.metadata = {
            "period": period_key,
            "returned": str(returned),
            "investment": str(investment),
        }
        loss_state.save(update_fields=[
            "state", "sequence", "current_notification", "last_value", "last_evaluated_at", "metadata", "updated_at"
        ])

        goal = profile.meta_retorno_mensal
        if goal is not None and goal > 0:
            goal_state = _locked_signal_state(user, goal_signal_key, default_state="below_goal")
            # A barra do termômetro só fica verde quando o retorno cobre o custo
            # e alcança a meta mensal; reproduzir a mesma ordem da Home evita
            # alertar sobre uma meta enquanto o termômetro ainda está vermelho.
            thermometer_goal_reached = returned >= investment and returned >= goal
            if thermometer_goal_reached and goal_state.state != "achieved":
                notification, created = _create_notification(
                    user=user,
                    kind="monthly_goal",
                    event_key=f"monthly_goal:{period_key}",
                    title="Meta mensal alcançada",
                    message=(
                        "As comissões aprovadas do mês alcançaram ou ultrapassaram a meta mensal "
                        "de retorno definida no seu perfil."
                    ),
                    severity="info",
                    payload={
                        "period": period_key,
                        "approved_commissions": str(returned),
                        "monthly_return_goal": str(goal),
                        "definition": "comissões aprovadas do ROI Manager comparadas à meta_retorno_mensal",
                    },
                    source_provider="roi_manager",
                    source_operation="monthly_goal_evaluation",
                    occurred_at=now,
                )
                goal_state.state = "achieved"
                goal_state.current_notification = notification
                goal_created = created
            goal_state.last_value = returned
            goal_state.last_evaluated_at = now
            goal_state.metadata = {"period": period_key, "goal": str(goal), "returned": str(returned)}
            goal_state.save(update_fields=[
                "state", "sequence", "current_notification", "last_value", "last_evaluated_at", "metadata", "updated_at"
            ])

    return {
        "status": "available",
        "period": period_key,
        "loss_alert_created": loss_created,
        "goal_alert_created": goal_created,
        "returned": returned,
        "investment": investment,
        "operational_result": operational_result,
    }


def evaluate_all_users_financial_notifications(*, evaluation_date=None):
    from core.models import PerfilUsuario

    results = []
    profiles = PerfilUsuario.objects.select_related("owner").iterator(chunk_size=200)
    for profile in profiles:
        results.append(evaluate_user_financial_notifications(profile.owner, evaluation_date=evaluation_date))
    return results


def _email_body(notification):
    data = notification.payload or {}
    return (
        "O Scallora identificou uma transição para resultado operacional negativo no ROI Manager.\n\n"
        f"Período: {data.get('period', 'mês atual')}\n"
        f"Comissões aprovadas: R$ {data.get('approved_commissions', '—')}\n"
        f"Despesas registradas: R$ {data.get('investment_expenses', '—')}\n"
        f"Resultado operacional: R$ {data.get('operational_result', '—')}\n\n"
        "Esta leitura considera somente comissões aprovadas e despesas cadastradas no ROI Manager. "
        "Ela não representa lucro líquido consolidado de toda a operação.\n"
        "Acesse o Scallora para revisar os lançamentos."
    )


def _reserve_outbox(outbox_id, now):
    with transaction.atomic():
        outbox = NotificationEmailOutbox.objects.select_for_update().select_related(
            "user", "notification"
        ).filter(pk=outbox_id).first()
        if not outbox or outbox.status in {"sent", "failed"}:
            return None
        if outbox.available_at > now:
            return None
        if outbox.status == "sending" and outbox.locked_until and outbox.locked_until > now:
            return None
        if outbox.notification.kind != "financial_loss":
            outbox.status = "failed"
            outbox.last_error = "Tipo de notificação fora do escopo de e-mail RF016."
            outbox.save(update_fields=["status", "last_error", "updated_at"])
            _transition(outbox.notification, "email_failed", {"reason": "kind_not_allowed"})
            return None
        if not (outbox.user.email or "").strip():
            outbox.status = "failed"
            outbox.last_error = "Conta sem endereço de e-mail cadastrado."
            outbox.save(update_fields=["status", "last_error", "updated_at"])
            _transition(outbox.notification, "email_failed", {"reason": "missing_email"})
            return None

        quota, _ = NotificationEmailQuota.objects.get_or_create(user=outbox.user)
        quota = NotificationEmailQuota.objects.get(pk=quota.pk)
        if quota.reserved_until and quota.reserved_until > now:
            outbox.status = "pending"
            outbox.available_at = quota.reserved_until
            outbox.save(update_fields=["status", "available_at", "updated_at"])
            return None

        eligible_at = quota.last_sent_at + EMAIL_COOLDOWN if quota.last_sent_at else None
        if eligible_at and now < eligible_at:
            outbox.status = "pending"
            outbox.available_at = eligible_at
            outbox.locked_until = None
            outbox.save(update_fields=["status", "available_at", "locked_until", "updated_at"])
            return None

        # UPDATE condicional é atômico também em bancos como SQLite, onde
        # select_for_update não bloqueia linhas. O token exclusivo impede que
        # dois workers reservem simultaneamente a cota do mesmo usuário.
        token = uuid.uuid4().hex
        quota_claimed = NotificationEmailQuota.objects.filter(pk=quota.pk).filter(
            Q(reserved_until__isnull=True) | Q(reserved_until__lte=now),
        ).filter(
            Q(last_sent_at__isnull=True) | Q(last_sent_at__lte=now - EMAIL_COOLDOWN),
        ).update(
            reserved_token=token,
            reserved_until=now + EMAIL_LOCK_DURATION,
            updated_at=now,
        )
        if quota_claimed != 1:
            quota.refresh_from_db()
            if quota.reserved_until and quota.reserved_until > now:
                defer_until = quota.reserved_until
            elif quota.last_sent_at and now < quota.last_sent_at + EMAIL_COOLDOWN:
                defer_until = quota.last_sent_at + EMAIL_COOLDOWN
            else:
                # Estado alterado entre leitura e claim; reagendar é mais seguro
                # que prosseguir sem uma reserva confirmada no banco.
                defer_until = now + EMAIL_LOCK_DURATION
            outbox.status = "pending"
            outbox.available_at = defer_until
            outbox.locked_until = None
            outbox.save(update_fields=["status", "available_at", "locked_until", "updated_at"])
            return None

        outbox.status = "sending"
        outbox.attempts += 1
        outbox.locked_until = now + EMAIL_LOCK_DURATION
        outbox.save(update_fields=["status", "attempts", "locked_until", "updated_at"])
        return {
            "outbox_id": outbox.pk,
            "quota_id": quota.pk,
            "token": token,
            "user_email": outbox.user.email.strip(),
            "notification": outbox.notification,
            "attempts": outbox.attempts,
        }


def _finish_email_success(reservation, sent_at):
    with transaction.atomic():
        quota = NotificationEmailQuota.objects.select_for_update().get(pk=reservation["quota_id"])
        outbox = NotificationEmailOutbox.objects.select_for_update().select_related("notification").get(
            pk=reservation["outbox_id"]
        )
        if quota.reserved_token == reservation["token"]:
            quota.last_sent_at = sent_at
            quota.reserved_token = ""
            quota.reserved_until = None
            quota.save(update_fields=["last_sent_at", "reserved_token", "reserved_until", "updated_at"])
        outbox.status = "sent"
        outbox.sent_at = sent_at
        outbox.locked_until = None
        outbox.last_error = ""
        outbox.save(update_fields=["status", "sent_at", "locked_until", "last_error", "updated_at"])
        _transition(outbox.notification, "email_sent", {"outbox_id": outbox.pk, "sent_at": sent_at.isoformat()})


def _finish_email_failure(reservation, exc, failed_at):
    with transaction.atomic():
        quota = NotificationEmailQuota.objects.select_for_update().get(pk=reservation["quota_id"])
        if quota.reserved_token == reservation["token"]:
            quota.reserved_token = ""
            quota.reserved_until = None
            quota.save(update_fields=["reserved_token", "reserved_until", "updated_at"])
        outbox = NotificationEmailOutbox.objects.select_for_update().select_related("notification").get(
            pk=reservation["outbox_id"]
        )
        permanent = outbox.attempts >= MAX_EMAIL_ATTEMPTS
        outbox.status = "failed" if permanent else "pending"
        delay = min(3600 * (2 ** max(0, outbox.attempts - 1)), 86400)
        outbox.available_at = failed_at + timedelta(seconds=delay)
        outbox.locked_until = None
        # Não persistir texto bruto da exceção para evitar vazamento de endereço, token ou credencial.
        outbox.last_error = f"Falha no envio ({type(exc).__name__})."[:240]
        outbox.save(update_fields=[
            "status", "available_at", "locked_until", "last_error", "updated_at"
        ])
        _transition(
            outbox.notification,
            "email_failed",
            {"outbox_id": outbox.pk, "exception_type": type(exc).__name__, "permanent": permanent},
        )


def process_notification_email_outbox(*, limit=50, now=None):
    """Processa mensagens vencidas. A reserva da cota evita envios concorrentes por usuário."""
    now = now or timezone.now()
    candidates = list(
        NotificationEmailOutbox.objects.filter(status__in=["pending", "sending"], available_at__lte=now)
        .order_by("available_at", "created_at")
        .values_list("pk", flat=True)[:max(1, int(limit))]
    )
    result = {"sent": 0, "deferred": 0, "failed": 0, "skipped": 0}
    for outbox_id in candidates:
        reservation = _reserve_outbox(outbox_id, now)
        if reservation is None:
            current_status = NotificationEmailOutbox.objects.filter(pk=outbox_id).values_list(
                "status", flat=True
            ).first()
            if current_status == "failed":
                result["failed"] += 1
            elif current_status in {"pending", "sending"}:
                result["deferred"] += 1
            else:
                result["skipped"] += 1
            continue
        try:
            sent = send_mail(
                subject="Alerta de prejuízo — Scallora",
                message=_email_body(reservation["notification"]),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[reservation["user_email"]],
                fail_silently=False,
            )
            if sent != 1:
                raise RuntimeError("Backend de e-mail não confirmou o envio.")
        except Exception as exc:  # SMTP/provider is an external dependency.
            _finish_email_failure(reservation, exc, now)
            result["failed"] += 1
            logger.warning("Falha no envio da notificação %s: %s", outbox_id, type(exc).__name__)
        else:
            _finish_email_success(reservation, now)
            result["sent"] += 1
    return result
