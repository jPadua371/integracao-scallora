from django.db import models
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.conf import settings
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator
from decimal import Decimal, ROUND_HALF_UP
from .fields import EncryptedTextField


class Produto(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name="produto")

    marketplace = models.CharField(max_length=40, default="MAGALU", db_index=True)
    categoria = models.CharField(max_length=120, db_index=True)
    nome = models.CharField(max_length=500, blank=True, default="")
    descricao = models.TextField(blank=True, default="")
    url_produto = models.URLField(max_length=2000)
    preco_anterior = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    preco_atual = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    imagem_url = models.URLField(max_length=3000, blank=True, default="")

    # Indicadores atuais do ecossistema de afiliados.
    comissao_porcentagem = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    comissao_valor = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))

    # Campos preparados para as próximas etapas da jornada: dropshipping e
    # e-commerce com estoque. Permanecem neutros enquanto essas fases não
    # estiverem ativas no produto.
    # None significa que a fonte ainda não informou vendas; zero é um zero observado.
    vendas_count = models.PositiveIntegerField(null=True, blank=True, default=None)
    lucro_estimado = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))

    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-atualizado_em"]
        constraints = [models.UniqueConstraint(fields=["owner", "url_produto"], name="uniq_produto_por_owner_url")]

    def calcular_desconto_porcentagem(self):
        """Retorna o desconto percentual atual, limitado a zero quando não há queda."""
        if self.preco_anterior is None or self.preco_atual is None:
            return Decimal("0.00")
        anterior = Decimal(str(self.preco_anterior))
        atual = Decimal(str(self.preco_atual))
        if anterior <= 0 or atual >= anterior:
            return Decimal("0.00")
        desconto = ((anterior - atual) / anterior) * Decimal("100")
        return desconto.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def score_chefe(self):
        """Calcula um score extensível para eleger o Produto Chefe.

        Enquanto o produto estiver na fase de afiliado (sem métricas de vendas
        ou lucro), desconto e comissão recebem pesos de 60/40. Quando as fases
        futuras começarem a alimentar vendas/lucro, esses indicadores passam a
        ter prioridade, normalizados para manter o score em uma faixa previsível.
        """
        vendas = int(self.vendas_count or 0)
        lucro = Decimal(self.lucro_estimado or 0)

        if vendas > 0 or lucro > 0:
            vendas_score = min(Decimal(vendas), Decimal("100"))
            lucro_score = min(max(lucro, Decimal("0")), Decimal("10000")) / Decimal("100")
            score = (vendas_score * Decimal("0.60")) + (lucro_score * Decimal("0.40"))
        else:
            desconto = self.calcular_desconto_porcentagem()
            comissao = max(Decimal(self.comissao_porcentagem or 0), Decimal("0"))
            score = (desconto * Decimal("0.60")) + (comissao * Decimal("0.40"))

        return score.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def obter_motivo_chefe(self):
        """Retorna uma justificativa curta e compreensível para o destaque."""
        desconto = self.calcular_desconto_porcentagem()
        comissao = Decimal(self.comissao_porcentagem or 0)

        if self.vendas_count or self.lucro_estimado:
            if self.vendas_count and self.lucro_estimado:
                return "Bom histórico de vendas e lucro estimado."
            if self.vendas_count:
                return "Bom histórico de vendas."
            return "Maior potencial de lucro estimado entre os produtos."

        if desconto > 0 and comissao > 0:
            return "Comissão alta e desconto promocional bom."
        if desconto > 0:
            return "Desconto promocional bom."
        if comissao > 0:
            return "Comissão de afiliado atrativa."
        return "Melhor oportunidade disponível com os dados atuais."

    def __str__(self):
        return self.nome or self.url_produto


class Afiliado(models.Model):
    produto = models.OneToOneField(Produto, on_delete=models.CASCADE, related_name="afiliado")
    link_afiliado = models.URLField(max_length=3000, blank=True, null=True)
    status = models.CharField(max_length=30, default="REVISAR", db_index=True)
    data_criacao = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.produto} - {self.status}"


class Execucao(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name="execucao")

    inicio = models.DateTimeField(auto_now_add=True)
    fim = models.DateTimeField(null=True, blank=True)
    estado = models.CharField(max_length=40, default="INICIANDO", db_index=True)
    produtos_processados = models.PositiveIntegerField(default=0)
    produtos_total = models.PositiveIntegerField(default=0)
    links_obtidos = models.PositiveIntegerField(default=0)
    categorias = models.JSONField(default=list, blank=True)
    keywords = models.JSONField(default=list, blank=True)
    keywords_loop = models.JSONField(default=list, blank=True)
    categorias_loop = models.JSONField(default=list, blank=True)
    erro = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-inicio"]

    def __str__(self):
        return f"Execução #{self.pk} - {self.estado}"


class Mensagem(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name="mensagem")

    CANAIS = (
        ("TELEGRAM", "Telegram"),
        ("WHATSAPP", "WhatsApp"),
    )
    STATUS = (
        ("PENDENTE", "Pendente"),
        ("ENVIADO", "Enviado"),
        ("ERRO", "Erro"),
        ("FALHOU", "Falhou"),
    )
    produto = models.ForeignKey(Produto, on_delete=models.CASCADE, related_name="mensagens")
    canal = models.CharField(max_length=20, choices=CANAIS)
    status = models.CharField(max_length=20, choices=STATUS, default="PENDENTE")
    conteudo = models.TextField(blank=True, default="")
    data_envio = models.DateTimeField(null=True, blank=True)
    erro = models.TextField(blank=True, default="")
    # Snapshot da oferta no momento da publicação. Permite que o cache diferencie
    # uma repetição idêntica de uma queda real de preço/desconto.
    preco_anterior = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    preco_atual = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    desconto_percentual = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em"]


class Oferta(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name="oferta")

    STATUS = (
        ("RASCUNHO", "Rascunho"),
        ("PRONTA", "Pronta"),
        ("ENVIADA", "Enviada"),
        ("ARQUIVADA", "Arquivada"),
    )
    produto = models.ForeignKey(Produto, on_delete=models.CASCADE, related_name="ofertas")
    titulo = models.CharField(max_length=500, blank=True, default="")
    mensagem = models.TextField(blank=True, default="")
    desconto_percentual = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default="RASCUNHO")
    criada_em = models.DateTimeField(auto_now_add=True)
    atualizada_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-criada_em"]


class ConfiguracaoCanal(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name="configuracaocanal")

    CANAIS = (("TELEGRAM", "Telegram"), ("WHATSAPP", "WhatsApp"))
    canal = models.CharField(max_length=20, choices=CANAIS)
    ativo = models.BooleanField(default=False)
    destino = models.CharField(max_length=255, blank=True, default="")
    token = EncryptedTextField(blank=True, default="")
    endpoint = models.URLField(max_length=1000, blank=True, default="")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["owner", "canal"], name="uniq_canal_por_owner")]

    def __str__(self):
        return f"{self.canal}: {'ativo' if self.ativo else 'inativo'}"


class LogExecucao(models.Model):
    NIVEIS = (("INFO", "Info"), ("OK", "OK"), ("WARNING", "Warning"), ("ERROR", "Error"))
    execucao = models.ForeignKey(Execucao, on_delete=models.CASCADE, related_name="logs")
    nivel = models.CharField(max_length=20, choices=NIVEIS, default="INFO")
    mensagem = models.CharField(max_length=2000)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]


class HistoricoPreco(models.Model):
    produto = models.ForeignKey(Produto, on_delete=models.CASCADE, related_name="historico_precos")
    preco = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    registrado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-registrado_em"]



class ConfiguracaoAutomacao(models.Model):
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="configuracao_automacao")
    auto_publicar_ofertas = models.BooleanField(default=False)
    canais_automaticos = models.JSONField(default=list, blank=True)
    cache_retencao_hours = models.PositiveIntegerField(default=120)
    campanha_sazonal = models.CharField(max_length=80, default="NENHUM", blank=True)
    turno_padrao = models.CharField(max_length=20, default="", blank=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Automação de {self.owner}"


class TemplateOferta(models.Model):
    TIPOS = (("CATEGORIA", "Categoria"), ("KEYWORD", "Palavra-chave"))
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="templates_oferta")
    tipo = models.CharField(max_length=20, choices=TIPOS)
    chave = models.CharField(max_length=160)
    chamadas = models.JSONField(default=list, blank=True)
    divulgar_sem_template = models.BooleanField(default=False)
    nativo = models.BooleanField(default=False)
    ativo = models.BooleanField(default=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["tipo", "chave"]
        constraints = [models.UniqueConstraint(fields=["owner", "tipo", "chave"], name="uniq_template_por_owner_tipo_chave")]

    def __str__(self):
        return f"{self.get_tipo_display()}: {self.chave}"


class AlertaSistema(models.Model):
    NIVEIS = (("INFO", "Informação"), ("WARNING", "Alerta"), ("ERROR", "Erro"))
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="alertas_sistema")
    codigo = models.CharField(max_length=100, db_index=True)
    canal = models.CharField(max_length=20, blank=True, default="")
    nivel = models.CharField(max_length=20, choices=NIVEIS, default="WARNING")
    titulo = models.CharField(max_length=180)
    mensagem = models.TextField()
    resolvido = models.BooleanField(default=False)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-atualizado_em"]
        constraints = [models.UniqueConstraint(fields=["owner", "codigo"], name="uniq_alerta_ativo_codigo_owner")]

    def __str__(self):
        return self.titulo


class TaxaComissaoCategoria(models.Model):
    """Comissão real informada pelo afiliado para uma categoria de um marketplace.

    A Magalu não publica a comissão do Parceiro Magalu nas páginas de produto: o
    percentual aparece só no painel do afiliado e varia por categoria e nível.
    Esta tabela guarda o que o próprio usuário copiou do painel.
    """

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="taxas_comissao")
    marketplace = models.CharField(max_length=30)
    categoria = models.CharField(max_length=120)
    categoria_chave = models.CharField(max_length=120)
    taxa = models.DecimalField(
        max_digits=5, decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01")), MaxValueValidator(Decimal("30.00"))],
    )
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["owner", "marketplace", "categoria_chave"], name="uniq_taxa_comissao_categoria"),
        ]
        ordering = ["marketplace", "categoria"]

    def __str__(self):
        return f"{self.marketplace} · {self.categoria}: {self.taxa}%"


class ProdutoQuente(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="produtos_quentes")
    produto = models.OneToOneField(Produto, on_delete=models.CASCADE, related_name="ranking_quente")
    score = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    motivo = models.CharField(max_length=300, blank=True, default="")
    assinatura_contexto = models.CharField(max_length=64, blank=True, default="")
    versao_algoritmo = models.CharField(max_length=24, default="issue11-v1")
    calculado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-score", "-calculado_em"]

    def __str__(self):
        return f"{self.produto} ({self.score})"


class PerfilUsuario(models.Model):
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="perfil_local")
    data_nascimento = models.DateField(null=True, blank=True)
    telefone = models.CharField(max_length=30, blank=True, default="")
    foto = models.ImageField(upload_to="perfis/", null=True, blank=True)
    pais = models.CharField(max_length=80, default="Brasil", blank=True)
    estado = models.CharField(max_length=100, blank=True, default="")
    cidade = models.CharField(max_length=120, blank=True, default="")
    timezone = models.CharField(max_length=80, default="America/Sao_Paulo")
    theme_preference = models.CharField(max_length=8, choices=(("light", "Claro"), ("dark", "Escuro")), default="light")
    meta_investimento_mensal = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    meta_retorno_mensal = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    plataformas_divulgacao = models.JSONField(default=list, blank=True)
    nicho = models.CharField(max_length=120, blank=True, default="")
    # Contas anteriores à Issue 03 são consideradas já integradas para não
    # interromper o fluxo de quem já utiliza o sistema. O cadastro novo marca
    # explicitamente estes estados como False.
    onboarding_preferences_completed = models.BooleanField(default=True)
    onboarding_completed = models.BooleanField(default=True)
    affiliate_market_experience = models.BooleanField(null=True, blank=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Perfil de {self.owner}"


class OnboardingTutorial(models.Model):
    EXPERIENCE_LEVELS = (
        ("BEGINNER", "Ainda não tenho experiência"),
        ("EXPERIENCED", "Já tenho experiência"),
    )

    experience_level = models.CharField(max_length=12, choices=EXPERIENCE_LEVELS, unique=True)
    title = models.CharField(max_length=160)
    video_url = models.URLField(max_length=500, blank=True, default="", help_text="URL completa do vídeo (HTTP ou HTTPS). Configure e teste o destino antes de ativar o tutorial.")
    is_active = models.BooleanField(default=False, help_text="Ative somente depois de configurar a URL do vídeo.")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["experience_level"]
        verbose_name = "tutorial de onboarding"
        verbose_name_plural = "tutoriais de onboarding"

    def clean(self):
        from urllib.parse import urlsplit
        from django.core.exceptions import ValidationError

        super().clean()
        if self.video_url:
            parsed = urlsplit(self.video_url.strip())
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValidationError({"video_url": "Informe uma URL de vídeo HTTP ou HTTPS válida."})

    def __str__(self):
        return self.get_experience_level_display()


class ProgressoColeta(models.Model):
    """Cursor persistente da coleta por usuário/alvo.

    Permite que uma nova execução recente continue da próxima página em vez de
    recomeçar sempre na página 1. Também guarda um pequeno histórico semântico
    para favorecer variedade entre produtos do mesmo nicho.
    """
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="progressos_coleta")
    marketplace = models.CharField(max_length=40, default="MAGALU", db_index=True)
    tipo_alvo = models.CharField(max_length=20, choices=(("categoria", "Categoria"), ("keyword", "Palavra-chave")))
    alvo = models.CharField(max_length=180)
    proxima_pagina = models.PositiveIntegerField(default=1)
    familias_recentes = models.JSONField(default=list, blank=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "marketplace", "tipo_alvo", "alvo"],
                name="uniq_progresso_coleta_owner_alvo",
            )
        ]
        ordering = ["-atualizado_em"]

    def __str__(self):
        return f"{self.owner} · {self.marketplace} · {self.tipo_alvo}:{self.alvo} → p.{self.proxima_pagina}"


class AccountSecuritySettings(models.Model):
    """Configurações de segundo fator da conta principal do Django."""

    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="security_settings",
    )
    # O conteúdo é Fernet ciphertext. A chave fica fora do banco, em TOTP_ENCRYPTION_KEY.
    totp_secret_encrypted = models.TextField(blank=True, default="")
    totp_enabled = models.BooleanField(default=False)
    totp_pending_expires_at = models.DateTimeField(null=True, blank=True)
    totp_last_counter = models.BigIntegerField(null=True, blank=True)
    # Invalida tokens do aplicativo desktop emitidos antes de uma alteração de segurança.
    security_version = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Segurança de {self.owner}"


class TrustedDevice(models.Model):
    DEVICE_TYPES = (("BROWSER", "Navegador"), ("DESKTOP", "Aplicativo desktop"))

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="trusted_devices",
    )
    device_type = models.CharField(max_length=12, choices=DEVICE_TYPES, default="BROWSER")
    label = models.CharField(max_length=120, default="Dispositivo confiável")
    # Somente o SHA-256 do token aleatório é persistido; o token bruto fica no cookie/token assinado.
    token_hash = models.CharField(max_length=64, unique=True)
    user_agent = models.CharField(max_length=512, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(db_index=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-last_used_at", "-created_at"]
        indexes = [
            models.Index(fields=["owner", "revoked_at"], name="core_trusted_owner_rev_idx"),
        ]

    def __str__(self):
        return f"{self.label} ({self.owner_id})"


class LoginThrottle(models.Model):
    # Digest keyed do usuário conhecido ou identificador desconhecido. Não armazena o e-mail informado.
    key_hash = models.CharField(max_length=64, unique=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="login_throttles",
    )
    failed_attempts = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Tentativas de autenticação ({self.key_hash[:10]})"


class AccountRecoveryToken(models.Model):
    PURPOSES = (("UNLOCK", "Liberação de bloqueio de login"),)

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="security_recovery_tokens",
    )
    purpose = models.CharField(max_length=12, choices=PURPOSES, default="UNLOCK")
    token_hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)
    consumed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Recuperação {self.purpose} ({self.owner_id})"


class SecurityEvent(models.Model):
    EVENT_TYPES = (
        ("LOGIN_FAILED", "Falha de login"),
        ("LOGIN_LOCKED", "Login bloqueado"),
        ("LOGIN_SUCCEEDED", "Login concluído"),
        ("TOTP_SETUP_STARTED", "Configuração de TOTP iniciada"),
        ("TOTP_ENABLED", "TOTP ativado"),
        ("TOTP_DISABLED", "TOTP desativado"),
        ("TOTP_FAILED", "Falha de verificação TOTP"),
        ("RECOVERY_EMAIL_SENT", "E-mail de recuperação enviado"),
        ("RECOVERY_EMAIL_FAILED", "Falha no envio de recuperação"),
        ("RECOVERY_COMPLETED", "Bloqueio liberado por e-mail"),
        ("DEVICE_TRUSTED", "Dispositivo confiável cadastrado"),
        ("DEVICE_REVOKED", "Dispositivo confiável revogado"),
        ("PASSWORD_RESET_REQUESTED", "Redefinição de senha solicitada"),
        ("PASSWORD_RESET_FAILED", "Falha no envio da redefinição de senha"),
        ("PASSWORD_RESET_COMPLETED", "Senha redefinida por e-mail"),
    )

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="security_events",
    )
    event_type = models.CharField(max_length=32, choices=EVENT_TYPES, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.event_type} ({self.owner_id or 'sem conta'})"


class DataProvenance(models.Model):
    """Identidade e linhagem de um registro recebido de uma origem externa.

    O registro de negócio continua pertencendo ao app de origem. Esta tabela
    guarda somente a identidade externa, a proveniência e o estado de qualidade.
    Não armazena o payload completo nem substitui o modelo relacionado.
    """

    QUALITY_STATUSES = (
        ("imported", "Importado, ainda não confirmado"),
        ("confirmed", "Confirmado"),
        ("pending", "Pendente de validação"),
        ("invalid", "Inválido"),
        ("duplicate", "Duplicado"),
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="data_provenance",
    )
    source_system = models.SlugField(max_length=80, help_text="Código estável da origem que forneceu o registro.")
    platform = models.SlugField(max_length=80, blank=True, default="", help_text="Marketplace ou plataforma, quando identificável.")
    entity_type = models.SlugField(max_length=60, help_text="Tipo do objeto na origem, por exemplo product ou commission.")
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveBigIntegerField()
    content_object = GenericForeignKey("content_type", "object_id")

    external_id = models.CharField(max_length=180, blank=True, default="")
    deduplication_key = models.CharField(max_length=64, blank=True, default="", help_text="SHA-256 de uma identidade estável fornecida explicitamente.")
    import_batch_reference = models.CharField(max_length=100, blank=True, default="")
    source_reference = models.CharField(max_length=500, blank=True, default="")
    payload_sha256 = models.CharField(max_length=64, blank=True, default="")

    quality_status = models.CharField(max_length=16, choices=QUALITY_STATUSES, default="imported", db_index=True)
    quality_note = models.TextField(blank=True, default="")
    duplicate_of = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="duplicates",
    )

    first_seen_at = models.DateTimeField(default=timezone.now)
    last_seen_at = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-last_seen_at", "-pk"]
        indexes = [
            models.Index(fields=["user", "source_system", "entity_type"], name="core_dp_user_source_idx"),
            models.Index(fields=["user", "quality_status"], name="core_dp_user_quality_idx"),
            models.Index(fields=["content_type", "object_id"], name="core_dp_object_ref_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "source_system", "platform", "entity_type", "external_id"],
                condition=~models.Q(external_id=""),
                name="core_dp_extid_uniq",
            ),
            models.UniqueConstraint(
                fields=["user", "source_system", "platform", "entity_type", "deduplication_key"],
                condition=~models.Q(deduplication_key=""),
                name="core_dp_dedupe_uniq",
            ),
        ]
        verbose_name = "proveniência de dado"
        verbose_name_plural = "proveniências de dados"

    def clean(self):
        from django.core.exceptions import ValidationError
        from core.data_provenance import resolve_record_owner_id

        super().clean()
        if self.content_object is None:
            raise ValidationError({"object_id": "O registro de origem precisa existir."})
        record_owner_id = resolve_record_owner_id(self.content_object)
        if not self.user_id or record_owner_id != self.user_id:
            raise ValidationError("A proveniência e o registro de negócio precisam pertencer ao mesmo usuário.")
        if self.duplicate_of_id:
            if self.duplicate_of.user_id != self.user_id:
                raise ValidationError({"duplicate_of": "O registro canônico pertence a outro usuário."})
            same_scope = (
                self.duplicate_of.source_system == self.source_system
                and self.duplicate_of.platform == self.platform
                and self.duplicate_of.entity_type == self.entity_type
                and self.duplicate_of.content_type_id == self.content_type_id
            )
            if not same_scope:
                raise ValidationError({"duplicate_of": "O registro canônico precisa pertencer à mesma fonte, plataforma, entidade e tipo de objeto."})
            if self.duplicate_of_id == self.pk or self.duplicate_of.quality_status == "duplicate":
                raise ValidationError({"duplicate_of": "A referência deve apontar para outro registro não duplicado."})
            if self.quality_status != "duplicate":
                raise ValidationError({"quality_status": "Defina o estado como duplicado ao informar duplicate_of."})
        elif self.quality_status == "duplicate":
            raise ValidationError({"duplicate_of": "Informe o registro canônico que originou esta classificação de duplicidade."})

    def save(self, *args, **kwargs):
        self.full_clean(validate_unique=False, validate_constraints=False)
        return super().save(*args, **kwargs)

    def __str__(self):
        identity = self.external_id or self.deduplication_key[:12] or f"obj:{self.object_id}"
        return f"{self.source_system}/{self.entity_type}: {identity}"


class DataRelationship(models.Model):
    """Vínculo explícito entre dois objetos, sempre com evidência rastreável."""

    RELATIONSHIP_TYPES = (
        ("product_link", "Produto → link de afiliado"),
        ("product_click", "Produto → clique"),
        ("click_visitor", "Clique → visitante"),
        ("click_conversion", "Clique → conversão"),
        ("visitor_conversion", "Visitante → conversão"),
        ("conversion_sale", "Conversão → venda"),
        ("sale_commission", "Venda → comissão"),
        ("product_sale", "Produto → venda"),
        ("product_commission", "Produto → comissão"),
        ("acquisition_commission", "Aquisição → comissão"),
        ("campaign_performance", "Campanha → agregado de desempenho"),
        ("account_campaign", "Conta de anúncios → campanha"),
        ("campaign_conversion", "Campanha → conversão"),
        ("campaign_commission", "Campanha → comissão"),
        ("other", "Outro vínculo documentado"),
    )
    MATCH_METHODS = (
        ("external_id", "Identificador externo exato"),
        ("tracking_code", "Código de rastreamento exato"),
        ("campaign_id", "Identificador de campanha comprovado"),
        ("internal_fk", "Chave estrangeira interna persistida"),
        ("manual_documented", "Atribuição manual documentada"),
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="data_relationships",
    )
    source_content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, related_name="data_relationship_sources")
    source_object_id = models.PositiveBigIntegerField()
    source_object = GenericForeignKey("source_content_type", "source_object_id")
    target_content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, related_name="data_relationship_targets")
    target_object_id = models.PositiveBigIntegerField()
    target_object = GenericForeignKey("target_content_type", "target_object_id")

    relationship_type = models.CharField(max_length=32, choices=RELATIONSHIP_TYPES)
    match_method = models.CharField(max_length=24, choices=MATCH_METHODS)
    evidence_reference = models.CharField(max_length=500, help_text="ID, tracking ou referência documental que sustenta o vínculo.")
    confidence = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        indexes = [
            models.Index(fields=["user", "relationship_type"], name="core_dr_user_type_idx"),
            models.Index(fields=["source_content_type", "source_object_id"], name="core_dr_source_ref_idx"),
            models.Index(fields=["target_content_type", "target_object_id"], name="core_dr_target_ref_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "source_content_type", "source_object_id", "target_content_type", "target_object_id", "relationship_type"],
                name="core_dr_edge_identity_uniq",
            ),
            models.CheckConstraint(
                condition=~models.Q(source_content_type=models.F("target_content_type"), source_object_id=models.F("target_object_id")),
                name="core_dr_no_self_link",
            ),
        ]
        verbose_name = "vínculo entre dados"
        verbose_name_plural = "vínculos entre dados"

    def clean(self):
        from django.core.exceptions import ValidationError
        from core.data_provenance import resolve_record_owner_id

        super().clean()
        source = self.source_object
        target = self.target_object
        if source is None or target is None:
            raise ValidationError("Os dois registros do vínculo precisam existir.")
        if source._meta.label_lower == target._meta.label_lower and source.pk == target.pk:
            raise ValidationError("Um registro não pode ser relacionado a ele próprio.")
        source_owner = resolve_record_owner_id(source)
        target_owner = resolve_record_owner_id(target)
        if not self.user_id or source_owner != self.user_id or target_owner != self.user_id:
            raise ValidationError("Os dois registros e o vínculo precisam pertencer ao mesmo usuário.")
        if not self.evidence_reference.strip():
            raise ValidationError({"evidence_reference": "Informe a evidência que comprova a associação."})

    def save(self, *args, **kwargs):
        self.full_clean(validate_unique=False, validate_constraints=False)
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.get_relationship_type_display()} ({self.user_id})"
