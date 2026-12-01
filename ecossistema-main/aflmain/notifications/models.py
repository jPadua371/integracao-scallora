from django.conf import settings
from django.db import models
from django.utils import timezone


class Notification(models.Model):
    KINDS = [
        ("financial_loss", "Alerta de prejuízo"),
        ("monthly_goal", "Meta mensal alcançada"),
        ("integration_failure", "Falha de integração"),
    ]
    SEVERITIES = [
        ("info", "Informação"),
        ("warning", "Atenção"),
        ("danger", "Crítico"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="scallora_notifications",
    )
    kind = models.CharField(max_length=32, choices=KINDS, db_index=True)
    event_key = models.CharField(max_length=200)
    title = models.CharField(max_length=180)
    message = models.TextField()
    severity = models.CharField(max_length=12, choices=SEVERITIES, default="info")
    payload = models.JSONField(default=dict, blank=True)
    source_provider = models.CharField(max_length=40, blank=True, default="")
    source_operation = models.CharField(max_length=48, blank=True, default="")
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    is_resolved = models.BooleanField(default=False)
    resolved_at = models.DateTimeField(null=True, blank=True)
    occurred_at = models.DateTimeField(default=timezone.now, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-occurred_at", "-pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "event_key"],
                name="notif_user_event_key_uniq",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "is_read", "occurred_at"], name="notif_user_read_date_idx"),
            models.Index(fields=["user", "is_resolved", "kind"], name="notif_user_res_kind_idx"),
        ]

    def __str__(self):
        return f"{self.title} ({self.user_id})"


class NotificationTransition(models.Model):
    ACTIONS = [
        ("created", "Criada"),
        ("repeated_failure", "Falha repetida no mesmo episódio"),
        ("resolved", "Resolvida"),
        ("marked_read", "Marcada como lida"),
        ("email_queued", "E-mail enfileirado"),
        ("email_sent", "E-mail enviado"),
        ("email_failed", "Falha no envio do e-mail"),
    ]

    notification = models.ForeignKey(
        Notification,
        on_delete=models.CASCADE,
        related_name="transitions",
    )
    action = models.CharField(max_length=24, choices=ACTIONS)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["created_at", "pk"]
        indexes = [models.Index(fields=["notification", "created_at"], name="notif_trans_date_idx")]

    def __str__(self):
        return f"{self.notification_id}: {self.action}"


class NotificationSignalState(models.Model):
    """Estado anterior necessário para identificar mudanças, sem alertar no primeiro snapshot."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_signal_states",
    )
    signal_key = models.CharField(max_length=180)
    state = models.CharField(max_length=24, default="unknown")
    sequence = models.PositiveIntegerField(default=0)
    last_value = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    last_evaluated_at = models.DateTimeField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    current_notification = models.ForeignKey(
        Notification,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="active_signal_states",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["signal_key"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "signal_key"],
                name="notif_signal_user_key_uniq",
            ),
        ]
        indexes = [models.Index(fields=["user", "state"], name="notif_signal_user_state_idx")]

    def __str__(self):
        return f"{self.user_id}: {self.signal_key}={self.state}"


class NotificationEmailQuota(models.Model):
    """Cota global por usuário: no máximo um e-mail de alerta a cada sete dias corridos."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_email_quota",
    )
    last_sent_at = models.DateTimeField(null=True, blank=True)
    reserved_until = models.DateTimeField(null=True, blank=True)
    reserved_token = models.CharField(max_length=64, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Cota de e-mail de {self.user_id}"


class NotificationEmailOutbox(models.Model):
    STATUSES = [
        ("pending", "Pendente"),
        ("sending", "Em envio"),
        ("sent", "Enviado"),
        ("failed", "Falha definitiva"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_email_outbox",
    )
    notification = models.OneToOneField(
        Notification,
        on_delete=models.CASCADE,
        related_name="email_outbox",
    )
    status = models.CharField(max_length=12, choices=STATUSES, default="pending", db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    available_at = models.DateTimeField(default=timezone.now, db_index=True)
    locked_until = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=240, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["available_at", "created_at"]
        indexes = [models.Index(fields=["status", "available_at"], name="notif_outbox_status_due_idx")]

    def __str__(self):
        return f"E-mail {self.notification_id}: {self.status}"
