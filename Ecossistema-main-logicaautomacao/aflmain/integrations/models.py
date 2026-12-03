from django.conf import settings
from django.db import models, transaction
from django.utils import timezone
import logging

logger = logging.getLogger(__name__)

from core.fields import EncryptedTextField


class MarketplaceConnection(models.Model):
    PROVIDERS = [
        ("amazon", "Amazon Associates / Creators API"),
        ("magalu", "Magalu"),
        ("mercado_livre", "Mercado Livre"),
        ("shopee", "Shopee"),
    ]
    STATUSES = [
        ("not_connected", "Não conectada"),
        ("pending", "Aguardando autorização"),
        ("connected", "Conectada"),
        ("reauth_required", "Reconexão necessária"),
        ("error", "Erro de conexão"),
        ("revoked", "Revogada"),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="marketplace_connections")
    provider = models.CharField(max_length=32, choices=PROVIDERS)
    status = models.CharField(max_length=24, choices=STATUSES, default="not_connected", db_index=True)
    external_account_id = models.CharField(max_length=180, blank=True)
    account_label = models.CharField(max_length=180, blank=True)
    scopes = models.TextField(blank=True)
    access_token = EncryptedTextField(blank=True, default="")
    refresh_token = EncryptedTextField(blank=True, default="")
    credential_payload = EncryptedTextField(blank=True, default="")  # legado; mantido para leitura de contas antigas
    credentials_ciphertext = models.TextField(blank=True, default="")
    access_token_ciphertext = models.TextField(blank=True, default="")
    refresh_token_ciphertext = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True, db_index=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    token_expires_at = models.DateTimeField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    last_validated_at = models.DateTimeField(null=True, blank=True)
    last_sync_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["provider", "created_at"]
        indexes = [models.Index(fields=["user", "provider", "status", "is_active"], name="market_conn_rotation_idx")]

    def __str__(self):
        return f"{self.get_provider_display()} — {self.account_label or self.external_account_id or self.user}"

    def _credential_namespace(self):
        if not self.pk:
            raise ValueError("Salve a conta antes de criptografar as credenciais.")
        return f"marketplace:{self.provider}:account:{self.pk}"

    def _token_namespace(self, token_kind):
        return f"{self._credential_namespace()}:{token_kind}"

    def _set_token(self, token_kind, value):
        from core.credential_crypto import encrypt_user_payload
        ciphertext_field = f"{token_kind}_token_ciphertext"
        legacy_field = f"{token_kind}_token"
        if value:
            setattr(self, ciphertext_field, encrypt_user_payload(
                self.user_id, self._token_namespace(token_kind), {"token": str(value)},
            ))
        else:
            setattr(self, ciphertext_field, "")
        # Campos EncryptedTextField antigos ficam vazios após a migração do valor.
        setattr(self, legacy_field, "")

    def _get_token(self, token_kind):
        from core.credential_crypto import decrypt_user_payload
        ciphertext = getattr(self, f"{token_kind}_token_ciphertext")
        if ciphertext:
            return decrypt_user_payload(
                self.user_id, self._token_namespace(token_kind), ciphertext,
            ).get("token", "")
        # Compatibilidade de leitura para tokens salvos antes da Issue 12.
        return getattr(self, f"{token_kind}_token")

    def set_access_token(self, value):
        self._set_token("access", value)

    def get_access_token(self):
        return self._get_token("access")

    def set_refresh_token(self, value):
        self._set_token("refresh", value)

    def get_refresh_token(self):
        return self._get_token("refresh")

    def set_credentials(self, payload):
        from core.credential_crypto import encrypt_user_payload
        self.credentials_ciphertext = encrypt_user_payload(self.user_id, self._credential_namespace(), payload)
        # Depois de substituídas, credenciais legadas são eliminadas do campo antigo.
        self.credential_payload = ""

    def get_credentials(self):
        from core.credential_crypto import decrypt_user_payload
        if self.credentials_ciphertext:
            return decrypt_user_payload(self.user_id, self._credential_namespace(), self.credentials_ciphertext)
        # Compatibilidade de leitura para contas Amazon criadas antes da Issue 12.
        import json
        try:
            value = json.loads(self.credential_payload or "{}")
        except (TypeError, ValueError):
            value = {}
        return value if isinstance(value, dict) else {}

    @property
    def is_connected(self):
        return self.status == "connected"


class IntegrationSyncRun(models.Model):
    SOURCES = [("api", "API"), ("file", "Arquivo"), ("manual", "Manual")]
    OPERATIONS = [
        ("oauth", "Autorização"),
        ("validate", "Validação de conexão"),
        ("catalog_search", "Busca de produtos"),
        ("affiliate_link", "Geração de link afiliado"),
        ("history_import", "Importação histórica"),
        ("marketplace_sync", "Sincronização de marketplace"),
    ]
    STATUSES = [
        ("running", "Em execução"),
        ("preview", "Aguardando confirmação"),
        ("success", "Concluída"),
        ("warning", "Concluída com alertas"),
        ("failed", "Falhou"),
        ("cancelled", "Cancelada"),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="integration_runs")
    connection = models.ForeignKey(MarketplaceConnection, null=True, blank=True, on_delete=models.SET_NULL, related_name="runs")
    provider = models.CharField(max_length=32, choices=MarketplaceConnection.PROVIDERS)
    source = models.CharField(max_length=12, choices=SOURCES)
    operation = models.CharField(max_length=24, choices=OPERATIONS)
    status = models.CharField(max_length=16, choices=STATUSES, default="running", db_index=True)
    idempotency_key = models.CharField(max_length=64, blank=True, default="")
    started_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(null=True, blank=True)
    total_items = models.PositiveIntegerField(default=0)
    created_items = models.PositiveIntegerField(default=0)
    updated_items = models.PositiveIntegerField(default=0)
    skipped_items = models.PositiveIntegerField(default=0)
    error_items = models.PositiveIntegerField(default=0)
    checkpoint = models.JSONField(default=dict, blank=True)
    summary = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ["-started_at"]
        indexes = [models.Index(fields=["user", "provider", "started_at"], name="integr_run_user_prov_date_idx")]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "idempotency_key"],
                condition=~models.Q(idempotency_key=""),
                name="uniq_integration_import_idem",
            ),
        ]

    @property
    def duration_seconds(self):
        if not self.finished_at:
            return None
        return max(0, int((self.finished_at - self.started_at).total_seconds()))

    def finish(self, status, *, error_message="", **counts):
        self.status = status
        self.error_message = str(error_message or "")[:2000]
        self.finished_at = timezone.now()
        for field in ("total_items", "created_items", "updated_items", "skipped_items", "error_items"):
            if field in counts:
                setattr(self, field, max(0, int(counts[field] or 0)))
        self.save(update_fields=[
            "status", "error_message", "finished_at", "total_items", "created_items",
            "updated_items", "skipped_items", "error_items",
        ])

        # Falhas de integração são notificadas por conexão/conta. Importações
        # locais de arquivos não representam indisponibilidade externa.
        if status in {"failed", "success"} and self.operation != "history_import":
            run_id = self.pk
            run_user = self.user
            provider = self.provider
            operation = self.operation
            error_summary = self.error_message
            final_status = status
            connection_id = self.connection_id
            source_scope = (
                f"MarketplaceConnection:{connection_id}" if connection_id
                else f"Provider:{provider}"
            )

            def _update_notification_state():
                try:
                    from notifications.services import record_integration_failure, resolve_integration_failure
                    if final_status == "failed":
                        record_integration_failure(
                            run_user, provider, operation,
                            source_reference=source_scope,
                            error=RuntimeError(error_summary) if error_summary else None,
                        )
                    else:
                        resolve_integration_failure(
                            run_user, provider, operation,
                            source_reference=source_scope,
                        )
                except Exception:
                    logger.exception("Não foi possível atualizar alerta do IntegrationSyncRun %s", run_id)

            transaction.on_commit(_update_notification_state)

        # Qualquer gravação concluída de dados de integração invalida a visão
        # analítica, inclusive importações locais. Estado warning não resolve
        # uma falha externa previamente aberta.
        if status in {"success", "warning"} and self.operation in {"marketplace_sync", "history_import", "affiliate_link"}:
            run_id = self.pk
            run_user = self.user
            provider = self.provider
            operation = self.operation

            def _publish_metrics_invalidation():
                try:
                    from core.realtime import publish_metrics_changed
                    publish_metrics_changed(run_user.pk, f"integration:{provider}:{operation}")
                except Exception:
                    logger.exception("Não foi possível publicar atualização de métricas para IntegrationSyncRun %s", run_id)

            transaction.on_commit(_publish_metrics_invalidation)


class AffiliateLinkAction(models.Model):
    STATES = [
        ("product_found", "Produto encontrado"),
        ("eligibility_unknown", "Elegibilidade desconhecida"),
        ("eligible", "Elegível"),
        ("request_sent", "Solicitação enviada"),
        ("link_generated", "Link gerado"),
        ("link_validated", "Link validado"),
        ("rejected", "Rejeitado"),
        ("manual_action_required", "Ação manual necessária"),
    ]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="affiliate_link_actions")
    connection = models.ForeignKey(MarketplaceConnection, null=True, blank=True, on_delete=models.SET_NULL, related_name="affiliate_actions")
    product = models.ForeignKey("core.Produto", on_delete=models.CASCADE, related_name="affiliate_link_actions")
    provider = models.CharField(max_length=32, choices=MarketplaceConnection.PROVIDERS)
    state = models.CharField(max_length=32, choices=STATES, default="product_found", db_index=True)
    external_reference = models.CharField(max_length=180, blank=True)
    link_url = models.URLField(max_length=3000, blank=True)
    validation_note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.product} — {self.get_state_display()}"


class MarketplaceRecord(models.Model):
    """Snapshot mínimo de objeto externo com ID estável; nunca vira comissão por inferência."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="integration_marketplace_records")
    connection = models.ForeignKey(MarketplaceConnection, on_delete=models.CASCADE, related_name="records")
    entity_type = models.CharField(max_length=40)
    external_id = models.CharField(max_length=180)
    occurred_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=80, blank=True)
    amount = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3, blank=True)
    summary = models.JSONField(default=dict, blank=True)
    source_hash = models.CharField(max_length=64, blank=True)
    first_seen_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-occurred_at", "-last_seen_at"]
        constraints = [
            models.UniqueConstraint(fields=["connection", "entity_type", "external_id"], name="uniq_marketplace_record_external"),
        ]
        indexes = [models.Index(fields=["user", "entity_type", "occurred_at"], name="market_rec_user_type_date_idx")]

    def __str__(self):
        return f"{self.entity_type}:{self.external_id}"


class IntegrationTutorial(models.Model):
    """Tutorial operacional editável por provedor, sem URLs presumidas."""
    provider = models.CharField(max_length=32, choices=MarketplaceConnection.PROVIDERS, unique=True)
    title = models.CharField(max_length=180)
    steps = models.JSONField(default=list, blank=True)
    references = models.JSONField(default=list, blank=True)
    notice = models.TextField(blank=True)
    active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["provider"]
        verbose_name = "tutorial de integração"
        verbose_name_plural = "tutoriais de integração"

    def __str__(self):
        return self.title
