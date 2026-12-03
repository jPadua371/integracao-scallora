from django.conf import settings
from django.db import models
from django.utils import timezone

from core.fields import EncryptedTextField


NATIVE_CATEGORIES = (
    ("cozinha", "Cozinha"),
    ("banheiro", "Banheiro"),
    ("sala", "Sala"),
    ("quarto", "Quarto"),
    ("garagem", "Garagem"),
    ("quintal", "Quintal"),
    ("acessorios", "Acessórios"),
    ("roupas", "Roupas"),
)


class AffiliateCaptureSettings(models.Model):
    DELAY_CHOICES = (("random", "Aleatório entre 5 e 17 segundos"), ("none", "Sem delay artificial"))
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="affiliate_capture_settings")
    telegram_api_id = models.CharField(max_length=32, blank=True, default="")
    telegram_api_hash = EncryptedTextField(blank=True, default="")
    telegram_phone = models.CharField(max_length=32, blank=True, default="")
    session_name = models.CharField(max_length=100, default="scallora_affiliate_reader")
    conversion_enabled = models.BooleanField(default=True)
    auto_backfill = models.BooleanField(default=True)
    backfill_limit = models.PositiveIntegerField(default=100)
    delay_mode = models.CharField(max_length=12, choices=DELAY_CHOICES, default="random")
    delay_min_seconds = models.PositiveSmallIntegerField(default=5)
    delay_max_seconds = models.PositiveSmallIntegerField(default=17)
    shopee_app_id = models.CharField(max_length=128, blank=True, default="")
    shopee_secret = EncryptedTextField(blank=True, default="")
    shopee_sub_ids = models.JSONField(default=list, blank=True)
    amazon_tracking_tag = models.CharField(max_length=160, blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Captação de afiliados — {self.owner}"


class AffiliateCategory(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="affiliate_categories")
    slug = models.SlugField(max_length=60)
    name = models.CharField(max_length=100)
    is_native = models.BooleanField(default=False)
    enabled = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=("owner", "slug"), name="uniq_affcat_owner_slug")]

    def __str__(self):
        return self.name


class AffiliateSource(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="affiliate_sources")
    category = models.ForeignKey(AffiliateCategory, on_delete=models.CASCADE, related_name="sources")
    chat_ref = models.CharField(max_length=255)
    display_name = models.CharField(max_length=160, blank=True, default="")
    enabled = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["category__name", "display_name", "chat_ref"]
        constraints = [models.UniqueConstraint(fields=("owner", "chat_ref"), name="uniq_affsrc_owner_chat")]

    def __str__(self):
        return self.display_name or self.chat_ref


class AffiliateDestination(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="affiliate_destinations")
    name = models.CharField(max_length=160)
    chat_id = models.CharField(max_length=255)
    categories = models.ManyToManyField(AffiliateCategory, related_name="destinations", blank=True)
    enabled = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name", "chat_id"]
        constraints = [models.UniqueConstraint(fields=("owner", "chat_id"), name="uniq_affdst_owner_chat")]

    def __str__(self):
        return f"{self.name} ({self.chat_id})"


class AffiliateReference(models.Model):
    MARKETPLACES = (
        ("shopee", "Shopee"), ("amazon", "Amazon"), ("mercadolivre", "Mercado Livre"),
        ("aliexpress", "AliExpress"), ("magalu", "Magalu"), ("shein", "Shein"),
        ("temu", "Temu"), ("casas_bahia", "Casas Bahia"), ("ponto", "Ponto"),
        ("extra", "Extra"), ("carrefour", "Carrefour"), ("kabum", "KaBuM"),
        ("americanas", "Americanas"), ("netshoes", "Netshoes"), ("fastshop", "Fast Shop"),
    )
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="affiliate_capture_references")
    marketplace = models.CharField(max_length=32, choices=MARKETPLACES)
    product_key = models.CharField(max_length=255)
    source_url = models.URLField(max_length=3000)
    affiliate_url = models.URLField(max_length=3000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [models.UniqueConstraint(fields=("owner", "marketplace", "product_key"), name="uniq_affref_owner_market_key")]
        indexes = [models.Index(fields=("owner", "marketplace", "product_key"), name="affref_owner_market_key_idx")]


class AffiliateOfferTemplate(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="affiliate_offer_templates")
    category = models.ForeignKey(AffiliateCategory, on_delete=models.CASCADE, related_name="templates")
    name = models.CharField(max_length=120)
    body = models.TextField(max_length=3500)
    is_native = models.BooleanField(default=False)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["category__name", "name"]

    def __str__(self):
        return f"{self.category.name}: {self.name}"


class AffiliateTemplateRotation(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="affiliate_template_rotations")
    category = models.ForeignKey(AffiliateCategory, on_delete=models.CASCADE, related_name="template_rotations")
    last_template = models.ForeignKey(AffiliateOfferTemplate, null=True, blank=True, on_delete=models.SET_NULL)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("owner", "category"), name="uniq_affrot_owner_category")]


class AffiliateProcessedMessage(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="affiliate_processed_messages")
    event_key = models.CharField(max_length=255)
    source_chat = models.CharField(max_length=255)
    message_ids = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=40, default="PROCESSING", db_index=True)
    error = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("owner", "event_key"), name="uniq_affevt_owner_key")]
        indexes = [models.Index(fields=("owner", "created_at"), name="affevt_owner_date_idx")]


class AffiliateDestinationReceipt(models.Model):
    event = models.ForeignKey(AffiliateProcessedMessage, on_delete=models.CASCADE, related_name="receipts")
    destination = models.ForeignKey(AffiliateDestination, on_delete=models.CASCADE, related_name="receipts")
    message_ids = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=24, default="SENT")
    error = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("event", "destination"), name="uniq_affreceipt_event_dest")]


class AffiliateConversionLog(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="affiliate_conversion_logs")
    event = models.ForeignKey(AffiliateProcessedMessage, null=True, blank=True, on_delete=models.SET_NULL, related_name="conversion_logs")
    source_chat = models.CharField(max_length=255, blank=True, default="")
    marketplace = models.CharField(max_length=32, choices=AffiliateReference.MARKETPLACES)
    original_url = models.URLField(max_length=3000)
    affiliate_url = models.URLField(max_length=3000, blank=True, default="")
    success = models.BooleanField(default=False)
    status = models.CharField(max_length=48, db_index=True)
    reason = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        indexes = [models.Index(fields=("owner", "created_at"), name="affconv_owner_date_idx")]


class AffiliateCaptureLog(models.Model):
    LEVELS = (("INFO", "Info"), ("SUCCESS", "Sucesso"), ("WARNING", "Aviso"), ("ERROR", "Erro"))
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="affiliate_capture_logs")
    level = models.CharField(max_length=12, choices=LEVELS, default="INFO")
    message = models.CharField(max_length=2000)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at", "-pk"]


class AffiliateRuntimeState(models.Model):
    STATUSES = (("STOPPED", "Parado"), ("STARTING", "Iniciando"), ("WAITING_CODE", "Aguardando código"),
                ("WAITING_PASSWORD", "Aguardando senha 2FA"), ("RUNNING", "Monitorando"),
                ("STOPPING", "Parando"), ("ERROR", "Erro"))
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="affiliate_runtime_state")
    status = models.CharField(max_length=24, choices=STATUSES, default="STOPPED", db_index=True)
    pid = models.PositiveIntegerField(null=True, blank=True)
    stop_requested = models.BooleanField(default=False)
    replay_requested = models.BooleanField(default=False)
    replay_limit = models.PositiveIntegerField(default=100)
    auth_kind = models.CharField(max_length=16, blank=True, default="")
    auth_delivery = models.CharField(max_length=500, blank=True, default="")
    auth_input = EncryptedTextField(blank=True, default="")
    last_error = models.TextField(blank=True, default="")
    last_heartbeat = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    stopped_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Runtime afiliados — {self.owner}: {self.status}"
