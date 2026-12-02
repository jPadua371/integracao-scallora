"""Endpoints com token Bearer consumidos pelo front React/Vite.

Reutilizam a autenticação de ``core.desktop_api`` (mesmo token) e as regras de
negócio já existentes (cadastro, ranking de produtos, templates de categoria).
"""
from __future__ import annotations

from dataclasses import asdict, is_dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.core.validators import URLValidator
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from .desktop_api import (
    TOKEN_MAX_AGE,
    _error,
    _json_body,
    _token_for,
    _usuario_payload,
    desktop_auth_required,
)
from .forms import CadastroForm
from .models import Afiliado, PerfilUsuario, Produto, ProdutoQuente, TemplateOferta
from .recommendations import (
    atualizar_produtos_quentes,
    effective_commission_rate,
    estimate_commission_per_sale,
)
from .template_service import garantir_templates_nativos, normalizar_chave


# ---------------------------------------------------------------- cadastro

@csrf_exempt
def frontend_register(request):
    """Cria a conta (mesmas regras do /cadastro/ web) e devolve o token."""
    from django.contrib.auth import get_user_model

    if request.method != "POST":
        return _error("Use POST.", 405)
    data = _json_body(request)
    if data is None:
        return _error("JSON inválido.")

    password = str(data.get("password", ""))
    form = CadastroForm({
        "nome": data.get("nome", ""),
        "email": data.get("email", ""),
        "telefone": data.get("telefone", ""),
        "nicho": data.get("nicho", ""),
        "pais": data.get("pais") or "Brasil",
        "estado": data.get("estado", ""),
        "cidade": data.get("cidade", ""),
        "timezone": data.get("timezone") or "America/Sao_Paulo",
        "password": password,
        "password_confirm": data.get("password_confirm", password),
    })
    if not form.is_valid():
        first = next(iter(form.errors.values()))[0]
        return _error(str(first), 400, campos={k: list(v) for k, v in form.errors.items()})

    dados = form.cleaned_data
    User = get_user_model()
    with transaction.atomic():
        user = User.objects.create_user(
            username=dados["email"], email=dados["email"],
            password=dados["password"], first_name=dados["nome"],
        )
        PerfilUsuario.objects.create(
            owner=user,
            telefone=(dados.get("telefone") or "").strip(),
            nicho=(dados.get("nicho") or "").strip(),
            pais=(dados.get("pais") or "Brasil").strip(),
            estado=(dados.get("estado") or "").strip(),
            cidade=(dados.get("cidade") or "").strip(),
            timezone=dados.get("timezone") or "America/Sao_Paulo",
            onboarding_preferences_completed=False,
            onboarding_completed=False,
        )
    return JsonResponse({
        "sucesso": True,
        "token": _token_for(user),
        "expires_in": TOKEN_MAX_AGE,
        "usuario": _usuario_payload(user),
    }, status=201)


# ------------------------------------------------------------ produtos em alta

def _num(value):
    return float(value) if value is not None else None


def _hot_product_json(produto, ranking=None):
    try:
        afiliado = produto.afiliado
    except Afiliado.DoesNotExist:
        afiliado = None
    link = (afiliado.link_afiliado or "").strip() if afiliado else ""
    taxa_comissao, _ = effective_commission_rate(produto)
    comissao_venda, _origem = estimate_commission_per_sale(produto)
    atual = _num(produto.preco_atual)
    anterior = _num(produto.preco_anterior)
    return {
        "id": str(produto.pk),
        "name": produto.nome or "Produto sem nome",
        "category": produto.categoria,
        "marketplaceName": produto.marketplace,
        "currentPrice": atual if atual is not None else 0,
        "previousPrice": anterior if anterior is not None else (atual or 0),
        "discountPercent": float(produto.calcular_desconto_porcentagem()),
        "imageUrl": produto.imagem_url or None,
        "affiliateUrl": link or produto.url_produto,
        "hasAffiliateLink": bool(link),
        "updatedAt": produto.atualizado_em.isoformat() if produto.atualizado_em else None,
        "commissionRate": float(taxa_comissao),
        "commissionPerSale": _num(comissao_venda),
        # vendas_count é o acumulado informado pela fonte (None = sem dado).
        "salesCount30d": produto.vendas_count,
        "backendScore": float(ranking.score) if ranking else None,
        "backendReason": ranking.motivo if ranking else "",
    }


def _hot_products_payload(user):
    ranking = (
        ProdutoQuente.objects.filter(owner=user)
        .select_related("produto", "produto__afiliado")
        .order_by("-score", "-calculado_em")
    )
    return [_hot_product_json(item.produto, item) for item in ranking[:200]]


@desktop_auth_required
def frontend_hot_products(request):
    if request.method != "GET":
        return _error("Use GET.", 405)
    user = request.desktop_user
    atualizar_produtos_quentes(user, forcar=False)
    return JsonResponse({"sucesso": True, "produtos": _hot_products_payload(user)})


@desktop_auth_required
def frontend_hot_products_refresh(request):
    if request.method != "POST":
        return _error("Use POST.", 405)
    user = request.desktop_user
    atualizar_produtos_quentes(user, forcar=True)
    return JsonResponse({"sucesso": True, "produtos": _hot_products_payload(user)})


# -------------------------------------------------------------- categorias

@desktop_auth_required
def frontend_categories(request):
    """GET lista categorias nativas e personalizadas; POST cria/atualiza uma personalizada."""
    user = request.desktop_user
    if request.method == "GET":
        garantir_templates_nativos(user)
        personalizadas = TemplateOferta.objects.filter(owner=user, tipo="KEYWORD", ativo=True).order_by("chave")
        return JsonResponse({
            "sucesso": True,
            "personalizadas": [
                {"id": t.chave, "name": t.chave.title(), "chamadas": t.chamadas or [], "divulgarSemTemplate": t.divulgar_sem_template}
                for t in personalizadas
            ],
        })
    if request.method != "POST":
        return _error("Use GET ou POST.", 405)

    data = _json_body(request)
    if data is None:
        return _error("JSON inválido.")
    chave = normalizar_chave(data.get("chave") or data.get("name"))
    chamadas = [str(x).strip() for x in (data.get("chamadas") or []) if str(x).strip()]
    sem_template = bool(data.get("divulgar_sem_template"))
    if not chave:
        return _error("Informe a palavra-chave.")
    if not chamadas and not sem_template:
        return _error("Crie ao menos uma chamada ou escolha divulgar sem template.")
    obj, _ = TemplateOferta.objects.update_or_create(
        owner=user, tipo="KEYWORD", chave=chave,
        defaults={"chamadas": chamadas, "divulgar_sem_template": sem_template, "ativo": True, "nativo": False},
    )
    return JsonResponse({"sucesso": True, "id": obj.chave, "name": obj.chave.title()}, status=201)


# ------------------------------------------------------- catálogo de produtos

PLATFORM_TO_MARKETPLACE = {
    "magalu": "MAGALU", "mercadolivre": "MERCADO_LIVRE", "amazon": "AMAZON",
    "shopee": "SHOPEE", "outros": "OUTROS",
}
MARKETPLACE_TO_PLATFORM = {v: k for k, v in PLATFORM_TO_MARKETPLACE.items()}
PLATFORM_LABELS = {
    "magalu": "Magalu", "mercadolivre": "Mercado Livre", "amazon": "Amazon",
    "shopee": "Shopee", "outros": "Outros",
}
ORDERING = {
    "name": "nome", "-name": "-nome", "price": "preco_atual", "-price": "-preco_atual",
    "created_at": "criado_em", "-created_at": "-criado_em",
}
_url_validator = URLValidator(schemes=["http", "https"])


def _catalog_json(produto):
    try:
        afiliado = produto.afiliado
    except Afiliado.DoesNotExist:
        afiliado = None
    link = (afiliado.link_afiliado or "").strip() if afiliado else ""
    platform = MARKETPLACE_TO_PLATFORM.get(str(produto.marketplace).upper(), "outros")
    taxa_comissao, _ = effective_commission_rate(produto)
    comissao_venda, _ = estimate_commission_per_sale(produto)
    return {
        "id": str(produto.pk),
        "name": produto.nome,
        "platform": platform,
        "platform_display_name": PLATFORM_LABELS[platform],
        "category": produto.categoria,
        "price": _num(produto.preco_atual),
        "commission_percentage": float(taxa_comissao),
        "commission_fixed_value": float(comissao_venda or produto.comissao_valor or 0),
        "affiliate_link": link,
        "original_url": produto.url_produto,
        "image_url": produto.imagem_url or "",
        "status": "active" if link else "pending_link",
        "last_synced_at": produto.atualizado_em.isoformat() if produto.atualizado_em else None,
        "created_at": produto.criado_em.isoformat() if produto.criado_em else None,
    }


def _valid_url(value):
    value = str(value or "").strip()
    if not value:
        return ""
    try:
        _url_validator(value)
    except ValidationError:
        raise ValueError(f"URL inválida: {value}")
    return value


def _apply_catalog_data(produto, data, creating):
    """Aplica campos do front a um Produto. Lança ValueError com mensagem amigável."""
    if "name" in data or creating:
        name = str(data.get("name", "")).strip()
        if not name:
            raise ValueError("Informe o nome do produto.")
        produto.nome = name[:500]
    if "platform" in data or creating:
        platform = str(data.get("platform", "outros")).lower()
        if platform not in PLATFORM_TO_MARKETPLACE:
            raise ValueError("Plataforma inválida.")
        produto.marketplace = PLATFORM_TO_MARKETPLACE[platform]
    if "category" in data:
        produto.categoria = str(data.get("category") or "").strip()[:120]
    if creating and not produto.categoria:
        produto.categoria = "geral"
    if "image_url" in data:
        produto.imagem_url = _valid_url(data.get("image_url"))
    if "price" in data and data.get("price") not in (None, ""):
        try:
            price = Decimal(str(data["price"]))
        except Exception:
            raise ValueError("Preço inválido.")
        if price < 0:
            raise ValueError("Preço inválido.")
        produto.preco_atual = price
    if "original_url" in data:
        original = _valid_url(data.get("original_url"))
        if original:
            produto.url_produto = original
    return _valid_url(data.get("affiliate_link")) if "affiliate_link" in data else None


@desktop_auth_required
def frontend_catalog(request):
    """GET lista paginada/filtrada; POST cadastra produto manualmente."""
    user = request.desktop_user
    if request.method == "POST":
        data = _json_body(request)
        if data is None:
            return _error("JSON inválido.")
        produto = Produto(owner=user)
        try:
            link = _apply_catalog_data(produto, data, creating=True)
        except ValueError as exc:
            return _error(str(exc))
        if not produto.url_produto:
            if not link:
                return _error("Informe a URL do produto ou o link de afiliado.")
            produto.url_produto = link
        if Produto.objects.filter(owner=user, url_produto=produto.url_produto).exists():
            return _error("Este produto já está cadastrado.", 409)
        with transaction.atomic():
            produto.save()
            Afiliado.objects.create(produto=produto, link_afiliado=link or None, status="OK" if link else "REVISAR")
        return JsonResponse(_catalog_json(produto), status=201)
    if request.method != "GET":
        return _error("Use GET ou POST.", 405)

    qs = Produto.objects.filter(owner=user).select_related("afiliado")
    search = request.GET.get("search", "").strip()
    if search:
        qs = qs.filter(Q(nome__icontains=search) | Q(categoria__icontains=search))
    platform = request.GET.get("platform", "").strip().lower()
    if platform in PLATFORM_TO_MARKETPLACE:
        qs = qs.filter(marketplace=PLATFORM_TO_MARKETPLACE[platform])
    category = request.GET.get("category", "").strip()
    if category:
        qs = qs.filter(categoria=category)
    status = request.GET.get("status", "").strip()
    has_link = Q(afiliado__link_afiliado__isnull=False) & ~Q(afiliado__link_afiliado="")
    if status == "active":
        qs = qs.filter(has_link)
    elif status == "pending_link":
        qs = qs.exclude(has_link)
    elif status in ("inactive", "out_of_stock"):
        qs = qs.none()
    qs = qs.order_by(ORDERING.get(request.GET.get("ordering", ""), "-criado_em"), "pk")
    try:
        page_size = min(max(int(request.GET.get("page_size", 20)), 1), 100)
        page_number = max(int(request.GET.get("page", 1)), 1)
    except ValueError:
        return _error("page e page_size devem ser inteiros.")
    page = Paginator(qs, page_size).get_page(page_number)
    return JsonResponse({
        "count": page.paginator.count,
        "next": page_number + 1 if page.has_next() else None,
        "previous": page_number - 1 if page.has_previous() else None,
        "results": [_catalog_json(p) for p in page.object_list],
    })


@desktop_auth_required
def frontend_catalog_detail(request, pk):
    user = request.desktop_user
    produto = Produto.objects.filter(owner=user, pk=pk).select_related("afiliado").first()
    if produto is None:
        return _error("Produto não encontrado.", 404)
    if request.method == "DELETE":
        produto.delete()
        return JsonResponse({"sucesso": True})
    if request.method not in ("PATCH", "PUT"):
        return _error("Use PATCH ou DELETE.", 405)
    data = _json_body(request)
    if data is None:
        return _error("JSON inválido.")
    try:
        link = _apply_catalog_data(produto, data, creating=False)
    except ValueError as exc:
        return _error(str(exc))
    if Produto.objects.filter(owner=user, url_produto=produto.url_produto).exclude(pk=produto.pk).exists():
        return _error("Já existe outro produto com essa URL.", 409)
    with transaction.atomic():
        produto.save()
        if link is not None:
            afiliado, _ = Afiliado.objects.get_or_create(produto=produto)
            afiliado.link_afiliado = link or None
            afiliado.status = "OK" if link else "REVISAR"
            afiliado.save()
    produto.refresh_from_db()
    return JsonResponse(_catalog_json(produto))


@desktop_auth_required
def frontend_catalog_stats(request):
    if request.method != "GET":
        return _error("Use GET.", 405)
    qs = Produto.objects.filter(owner=request.desktop_user)
    has_link = Q(afiliado__link_afiliado__isnull=False) & ~Q(afiliado__link_afiliado="")
    return JsonResponse({
        "total_products": qs.count(),
        "active_products": qs.filter(has_link).count(),
        "total_platforms": qs.values("marketplace").distinct().count(),
        "missing_affiliate_links": qs.exclude(has_link).count(),
    })


@desktop_auth_required
def frontend_catalog_sync(request):
    """Recalcula o ranking. A coleta de novos produtos é feita pela Coleta Geral."""
    if request.method != "POST":
        return _error("Use POST.", 405)
    user = request.desktop_user
    atualizar_produtos_quentes(user, forcar=True)
    total = Produto.objects.filter(owner=user).count()
    return JsonResponse({
        "message": "Catálogo reavaliado. Novos produtos chegam pela Coleta Geral.",
        "synced_count": total,
    })


def _to_json_value(value):
    if is_dataclass(value) and not isinstance(value, type):
        return _to_json_value(asdict(value))
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: _to_json_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_to_json_value(v) for v in value]
    return value


@desktop_auth_required
def frontend_metrics(request):
    """Retorna snapshot de métricas, termômetro financeiro e resumo do panorama."""
    if request.method != "GET":
        return _error("Use GET.", 405)

    from .panorama import build_panorama_context, dashboard_filter_options

    user = request.desktop_user
    profile = PerfilUsuario.objects.filter(owner=user).first() or PerfilUsuario(owner=user)

    params = {}
    today = timezone.localdate()
    range_preset = (request.GET.get("range") or "").strip().lower()
    if range_preset == "today":
        params["start_date"] = today.isoformat()
        params["end_date"] = today.isoformat()
    elif range_preset == "yesterday":
        yesterday = (today - timedelta(days=1)).isoformat()
        params["start_date"] = yesterday
        params["end_date"] = yesterday
    elif range_preset == "7d":
        params["start_date"] = (today - timedelta(days=6)).isoformat()
        params["end_date"] = today.isoformat()
    elif range_preset == "18d":
        params["start_date"] = (today - timedelta(days=17)).isoformat()
        params["end_date"] = today.isoformat()
    elif range_preset == "month":
        params["start_date"] = today.replace(day=1).isoformat()
        params["end_date"] = today.isoformat()
    elif range_preset == "all" or request.GET.get("all_time") == "1":
        params["all_time"] = "1"
    else:
        for key in ("start_date", "end_date", "platform", "niche", "all_time"):
            if key in request.GET:
                params[key] = request.GET.get(key)

    if "platform" in request.GET and "platform" not in params:
        params["platform"] = request.GET.get("platform")
    if "niche" in request.GET and "niche" not in params:
        params["niche"] = request.GET.get("niche")

    panorama = build_panorama_context(user, params, profile)
    snapshot = panorama["metrics_snapshot"]
    return JsonResponse({
        "sucesso": True,
        "period": _to_json_value({
            **panorama["dashboard_filters"],
            "label": panorama["dashboard_period_label"],
        }),
        "summary": {
            "products": panorama["products"],
            "links": panorama["links"],
            "ofertas": panorama["ofertas"],
            "enviadas": panorama["enviadas"],
        },
        "metrics": _to_json_value(snapshot["metrics"]),
        "domains": _to_json_value(snapshot["domains"]),
        "financial_thermometer": _to_json_value(panorama["financial_thermometer"]),
        "best_profitable_product": _to_json_value(panorama["best_profitable_product"]),
        "sales_clicks": _to_json_value(panorama["sales_clicks"]),
        "filter_options": dashboard_filter_options(user),
    })


@desktop_auth_required
def frontend_integrations(request):
    """Lista conexões de marketplace do usuário (sem expor credenciais)."""
    if request.method != "GET":
        return _error("Use GET.", 405)

    from integrations.models import MarketplaceConnection
    from integrations.services.providers import provider_capabilities

    rows = MarketplaceConnection.objects.filter(user=request.desktop_user).order_by(
        "provider", "-is_active", "-created_at"
    )
    connections = [
        {
            "id": conn.pk,
            "provider": conn.provider,
            "account_label": conn.account_label,
            "status": conn.status,
            "is_active": conn.is_active,
            "last_validated_at": conn.last_validated_at.isoformat() if conn.last_validated_at else None,
            "last_synced_at": conn.last_sync_at.isoformat() if conn.last_sync_at else None,
            "created_at": conn.created_at.isoformat() if conn.created_at else None,
        }
        for conn in rows
    ]
    return JsonResponse({
        "sucesso": True,
        "capabilities": provider_capabilities(),
        "connections": connections,
    })