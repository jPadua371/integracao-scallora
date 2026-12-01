"""Recomendações personalizadas com critérios explícitos e rastreáveis.

O serviço trabalha apenas com produtos já pertencentes ao usuário. Não busca
popularidade externa, não prevê volume de vendas e não trata score como lucro.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.db.models import Count, Max, OuterRef, Q, Subquery
from django.utils import timezone

from .marketing import desconto
from .models import Afiliado, HistoricoPreco, PerfilUsuario, Produto, ProdutoQuente

ALGORITHM_VERSION = "issue11-v2"
CACHE_TTL = timedelta(hours=6)
ZERO = Decimal("0.00")


PLATFORM_ALIASES = {
    "MAGALU": {"magalu", "magazine luiza", "magazineluiza"},
    "MERCADO_LIVRE": {"mercado livre", "mercadolivre", "meli"},
    "SHOPEE": {"shopee"},
    "AMAZON": {"amazon", "amazon brasil"},
    "OUTRA": {"outra", "outros"},
}


def normalize_text(value: object) -> str:
    raw = unicodedata.normalize("NFKD", str(value or "").casefold())
    raw = "".join(char for char in raw if not unicodedata.combining(char))
    return " ".join(re.findall(r"[a-z0-9]+", raw))


def normalize_platform(value: object) -> str:
    normalized = normalize_text(value)
    for canonical, aliases in PLATFORM_ALIASES.items():
        if normalized in {normalize_text(alias) for alias in aliases}:
            return canonical
    return normalized.upper().replace(" ", "_")


def estimate_commission_per_sale(product: Produto) -> tuple[Decimal | None, str]:
    """Retorna comissão potencial por venda quando a fonte possui base suficiente."""
    fixed = Decimal(product.comissao_valor or ZERO)
    if fixed > 0:
        return fixed.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "valor informado na coleta"

    price = product.preco_atual
    percentage = Decimal(product.comissao_porcentagem or ZERO)
    if percentage > 0 and (price is None or Decimal(price) <= 0):
        return None, "percentual informado; preço atual ausente para estimar o valor por venda"
    if price is not None and Decimal(price) > 0 and percentage > 0:
        estimate = (Decimal(price) * percentage / Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if estimate > 0:
            return estimate, "estimativa pelo preço atual e percentual de comissão informado"
    return None, "comissão por venda não informada"


def _context_signature(owner) -> str:
    profile = PerfilUsuario.objects.filter(owner=owner).first()
    catalog = Produto.objects.filter(owner=owner)
    summary = catalog.aggregate(max_pk=Max("pk"), atualizado=Max("atualizado_em"))
    history_summary = HistoricoPreco.objects.filter(
        produto__owner=owner
    ).aggregate(
        total=Count("pk"),
        max_pk=Max("pk"),
        atualizado=Max("registrado_em"),
    )
    latest_history = history_summary["atualizado"]
    affiliate_links = list(
        Afiliado.objects.filter(produto__owner=owner)
        .exclude(link_afiliado__isnull=True)
        .exclude(link_afiliado="")
        .order_by("produto_id")
        .values_list("produto_id", "link_afiliado", "status")
    )
    payload = {
        "algorithm": ALGORITHM_VERSION,
        "profile": {
            "nicho": profile.nicho if profile else "",
            "platforms": sorted(profile.plataformas_divulgacao or []) if profile else [],
            "investment_goal": str(profile.meta_investimento_mensal) if profile and profile.meta_investimento_mensal is not None else None,
            "return_goal": str(profile.meta_retorno_mensal) if profile and profile.meta_retorno_mensal is not None else None,
        },
        "catalog_max_pk": summary["max_pk"],
        "catalog_updated_at": summary["atualizado"].isoformat() if summary["atualizado"] else None,
        "catalog_count": catalog.count(),
        "price_history_count": history_summary["total"],
        "price_history_max_pk": history_summary["max_pk"],
        "price_history_updated_at": latest_history.isoformat() if latest_history else None,
        "affiliate_links": affiliate_links,
    }
    return hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _niche_points(profile: PerfilUsuario | None, product: Produto) -> tuple[Decimal, str]:
    niche = normalize_text(profile.nicho if profile else "")
    category = normalize_text(product.categoria)
    if not niche or not category:
        return ZERO, ""
    if niche == category:
        return Decimal("30.00"), "categoria igual ao nicho informado no perfil"
    niche_tokens = set(niche.split())
    category_tokens = set(category.split())
    overlap = niche_tokens & category_tokens
    if overlap:
        ratio = Decimal(len(overlap)) / Decimal(max(len(niche_tokens), len(category_tokens)))
        points = (Decimal("18.00") * ratio).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return points, "categoria possui termos em comum com o nicho do perfil"
    return ZERO, ""


def score_personalized_product(
    product: Produto,
    profile: PerfilUsuario | None,
    *,
    portfolio: list[tuple[str, str]] | None = None,
    now=None,
) -> tuple[Decimal | None, str, Decimal, str]:
    """Score 0–100; os pontos e a justificativa são reproduzíveis e não são previsão."""
    now = now or timezone.now()
    points = Decimal("5.00")  # base de ordenação, não representa desempenho.
    reasons: list[str] = []

    niche_score, niche_reason = _niche_points(profile, product)
    points += niche_score
    if niche_reason:
        reasons.append(niche_reason)

    preferred = {
        normalize_platform(value)
        for value in (profile.plataformas_divulgacao or [])
    } if profile else set()
    product_platform = normalize_platform(product.marketplace)
    if preferred and product_platform in preferred:
        points += Decimal("20.00")
        reasons.append("marketplace está entre as plataformas preferidas")

    # O catálogo já afiliado entra como contexto, não como fonte de performance.
    # O peso máximo combinado é 12 pontos e não representa popularidade ou lucro.
    portfolio = portfolio or []
    portfolio_categories = {normalize_text(category) for category, _platform in portfolio if category}
    portfolio_platforms = {normalize_platform(platform) for _category, platform in portfolio if platform}
    if normalize_text(product.categoria) and normalize_text(product.categoria) in portfolio_categories:
        points += Decimal("8.00")
        reasons.append("categoria também aparece em produtos com afiliação ativa da sua conta")
    if product_platform in portfolio_platforms:
        points += Decimal("4.00")
        reasons.append("marketplace também aparece no seu portfólio afiliado")

    commission, commission_source = estimate_commission_per_sale(product)
    return_goal = profile.meta_retorno_mensal if profile else None
    investment_goal = profile.meta_investimento_mensal if profile else None
    if commission is not None:
        if return_goal and Decimal(return_goal) > 0:
            ratio = min(commission / Decimal(return_goal), Decimal("1"))
            points += (ratio * Decimal("20.00")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            share = (ratio * Decimal("100")).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
            reasons.append(f"comissão potencial por uma venda equivale a {share}% da meta mensal de retorno")
        if investment_goal and Decimal(investment_goal) > 0:
            ratio = min(commission / Decimal(investment_goal), Decimal("1"))
            points += (ratio * Decimal("10.00")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            reasons.append("comissão potencial comparada à escala da meta de investimento informada")
        elif not return_goal:
            reasons.append(commission_source)
    elif product.comissao_porcentagem and Decimal(product.comissao_porcentagem) > 0:
        points += min(Decimal(product.comissao_porcentagem), Decimal("10.00"))
        reasons.append("percentual de comissão informado; valor por venda sem base de preço")

    discount_pct = Decimal(str(desconto(product.preco_anterior, product.preco_atual) or 0))
    if discount_pct > 0:
        discount_points = min(discount_pct / Decimal("2"), Decimal("15.00"))
        points += discount_points
        reasons.append(f"preço atual registra desconto de {discount_pct}% sobre o preço anterior")

    # O serviço de ranking anota os dois últimos preços com Subquery para evitar
    # uma consulta adicional por produto. A função continua utilizável isoladamente.
    if hasattr(product, "_issue11_preco_mais_recente"):
        history = [
            product._issue11_preco_mais_recente,
            product._issue11_preco_anterior,
        ]
    else:
        history = list(
            product.historico_precos.order_by("-registrado_em", "-pk")
            .values_list("preco", flat=True)[:2]
        )
    if len(history) >= 2 and history[0] is not None and history[1] is not None and history[0] < history[1]:
        points += Decimal("10.00")
        reasons.append("histórico registrado indica queda de preço")

    age_days = max(0.0, (now - product.atualizado_em).total_seconds() / 86400)
    freshness = max(Decimal("0.00"), Decimal("10.00") - Decimal(str(age_days)) / Decimal("3"))
    points += freshness
    if age_days <= 2:
        reasons.append("dados do produto atualizados recentemente")

    if not reasons:
        reasons.append("incluído com os dados disponíveis; faltam preferências ou sinais adicionais")

    points = min(points, Decimal("100.00")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return commission, commission_source, points, _fit_reasons(reasons)


def _fit_reasons(reasons, limit=300):
    """Cabe os motivos no campo (300), preservando o do histórico de preço."""
    joined = "; ".join(reasons)
    if len(joined) <= limit:
        return joined
    essential = [r for r in reasons if r.startswith("histórico")]
    rest = [r for r in reasons if r not in essential]
    while rest and len("; ".join(rest + essential)) > limit:
        rest.pop()
    return "; ".join(rest + essential)[:limit]


@transaction.atomic
def atualizar_produtos_quentes(owner, forcar: bool = False) -> bool:
    """Atualiza recomendações do catálogo do usuário (com ou sem link de afiliado)."""
    from django.contrib.auth import get_user_model
    owner = get_user_model()._default_manager.select_for_update().get(pk=owner.pk)
    signature = _context_signature(owner)
    now = timezone.now()
    ultimo = ProdutoQuente.objects.filter(owner=owner).order_by("-calculado_em").first()
    if (
        ultimo
        and not forcar
        and ultimo.assinatura_contexto == signature
        and ultimo.versao_algoritmo == ALGORITHM_VERSION
        and ultimo.calculado_em >= now - CACHE_TTL
    ):
        return False

    ProdutoQuente.objects.filter(owner=owner).delete()
    profile = PerfilUsuario.objects.filter(owner=owner).first()
    latest_price = HistoricoPreco.objects.filter(produto_id=OuterRef("pk")).order_by(
        "-registrado_em", "-pk"
    ).values("preco")
    previous_price = HistoricoPreco.objects.filter(produto_id=OuterRef("pk")).order_by(
        "-registrado_em", "-pk"
    ).values("preco")
    candidates = (
        Produto.objects.filter(owner=owner)
        .exclude(
            (Q(preco_atual__isnull=True) | Q(preco_atual__lte=ZERO))
            & (Q(imagem_url__isnull=True) | Q(imagem_url=""))
        )
        .annotate(
            _issue11_preco_mais_recente=Subquery(latest_price[:1]),
            _issue11_preco_anterior=Subquery(previous_price[1:2]),
        )
        .order_by("-atualizado_em", "pk")
    )

    portfolio = list(
        Produto.objects.filter(
            owner=owner,
            afiliado__status="OK",
        )
        .exclude(Q(afiliado__link_afiliado__isnull=True) | Q(afiliado__link_afiliado=""))
        .values_list("categoria", "marketplace")
    )
    ranking = []
    for product in candidates.iterator(chunk_size=500):
        _, _, score, reason = score_personalized_product(
            product, profile, portfolio=portfolio, now=now
        )
        ranking.append((score, product, reason))
    ranking.sort(key=lambda row: (row[0], row[1].atualizado_em, row[1].pk), reverse=True)

    for score, product, reason in ranking[:100]:
        ProdutoQuente.objects.create(
            owner=owner,
            produto=product,
            score=score,
            motivo=reason,
            assinatura_contexto=signature,
            versao_algoritmo=ALGORITHM_VERSION,
        )
    return True