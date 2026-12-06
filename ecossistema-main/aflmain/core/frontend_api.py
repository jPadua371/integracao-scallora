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
from .models import (
    AccountSecuritySettings,
    Afiliado,
    AlertaSistema,
    ConfiguracaoAutomacao,
    ConfiguracaoCanal,
    PerfilUsuario,
    Produto,
    ProdutoQuente,
    SecurityEvent,
    TemplateOferta,
    TrustedDevice,
)
from .recommendations import (
    COMMISSION_SOURCE_ESTIMATE,
    atualizar_produtos_quentes,
    commission_rate_key,
    commission_rate_with_source,
    estimate_commission_per_sale,
    load_commission_rates,
    normalize_platform,
    normalize_text,
)
from .template_service import garantir_templates_nativos, normalizar_chave


# ------------------------------------------------------- limite por IP

def _client_ip(request) -> str:
    # A Vercel grava o IP real em X-Real-IP (o cliente não consegue forjar);
    # fora dela, REMOTE_ADDR. X-Forwarded-For não é usado porque o cliente controla o início dele.
    return (request.META.get("HTTP_X_REAL_IP") or request.META.get("REMOTE_ADDR") or "unknown").strip()


def _rate_limited(request, scope: str, limit: int, window: int) -> bool:
    """True quando o IP passou de ``limit`` chamadas em ``window`` segundos neste escopo."""
    from django.conf import settings
    from django.core.cache import cache

    if not getattr(settings, "PUBLIC_RATE_LIMITS", True):
        return False
    key = f"rl:{scope}:{_client_ip(request)}"
    cache.add(key, 0, window)
    try:
        hits = cache.incr(key)
    except ValueError:  # chave expirou entre o add e o incr
        cache.set(key, 1, window)
        hits = 1
    return hits > limit


def _too_many(message="Muitas tentativas seguidas. Aguarde alguns minutos e tente novamente."):
    return _error(message, 429, codigo="throttled")


# ---------------------------------------------------------------- cadastro

@csrf_exempt
def frontend_register(request):
    """Cria a conta (mesmas regras do /cadastro/ web) e devolve o token."""
    from django.contrib.auth import get_user_model

    if request.method != "POST":
        return _error("Use POST.", 405)
    if _rate_limited(request, "register", limit=10, window=3600):
        return _too_many()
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


_COMMISSION_NOTES = {
    "produto": "Comissão informada para este produto.",
    "marketplace": "Comissão real lida do selo do Parceiro Magalu na página do produto.",
    "categoria": "Sua taxa cadastrada para esta categoria.",
    "estimada": (
        "Estimativa: o marketplace não publica a comissão nas páginas de produto. "
        "Informe a sua taxa (painel do parceiro) para ver o valor real."
    ),
}


def _hot_product_json(produto, ranking=None, rates=None):
    try:
        afiliado = produto.afiliado
    except Afiliado.DoesNotExist:
        afiliado = None
    link = (afiliado.link_afiliado or "").strip() if afiliado else ""
    taxa_comissao, origem_taxa = commission_rate_with_source(produto, rates)
    comissao_venda, _origem = estimate_commission_per_sale(produto, rates)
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
        "commissionSource": origem_taxa,
        "commissionNote": _COMMISSION_NOTES.get(origem_taxa, ""),
        "productUrl": produto.url_produto,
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
    rates = load_commission_rates(user.pk)
    return [_hot_product_json(item.produto, item, rates) for item in ranking[:200]]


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


# ------------------------------------------------------ tabela de comissões

def _commission_rates_payload(user):
    """Taxas cadastradas + categorias do catálogo com a taxa usada hoje em cada uma."""
    from .models import TaxaComissaoCategoria

    rates = load_commission_rates(user.pk)
    salvas = {
        (t.marketplace, t.categoria_chave): t
        for t in TaxaComissaoCategoria.objects.filter(owner=user)
    }
    grupos: dict[tuple[str, str], dict] = {}
    for produto in Produto.objects.filter(owner=user).only(
        "pk", "nome", "marketplace", "categoria", "comissao_porcentagem", "comissao_valor", "preco_atual", "owner_id",
    ):
        key = commission_rate_key(produto.marketplace, produto.categoria)
        if not key[1]:
            continue
        grupo = grupos.setdefault(key, {
            "marketplace": key[0],
            "marketplaceName": produto.marketplace,
            "categoria": (produto.categoria or "").strip(),
            "produtos": 0,
            "estimada": None,
        })
        grupo["produtos"] += 1
        if grupo["estimada"] is None:
            # Estimativa que valeria sem a taxa do usuário (referência para preencher).
            taxa, origem = commission_rate_with_source(produto, {})
            if origem == COMMISSION_SOURCE_ESTIMATE:
                grupo["estimada"] = float(taxa)
    for key, taxa in salvas.items():
        grupos.setdefault(key, {
            "marketplace": key[0], "marketplaceName": key[0], "categoria": taxa.categoria,
            "produtos": 0, "estimada": None,
        })
    categorias = []
    for key, grupo in sorted(grupos.items(), key=lambda kv: (kv[0][0], kv[1]["categoria"].casefold())):
        taxa = rates.get(key)
        categorias.append({**grupo, "taxa": float(taxa) if taxa is not None else None})
    return {"sucesso": True, "categorias": categorias}


@desktop_auth_required
def frontend_commission_rates(request):
    """GET lista as categorias e taxas; PUT grava {taxas: [{marketplace, categoria, taxa|null}]}."""
    from .models import TaxaComissaoCategoria

    user = request.desktop_user
    if request.method == "GET":
        return JsonResponse(_commission_rates_payload(user))
    if request.method != "PUT":
        return _error("Use GET ou PUT.", 405)
    data = _json_body(request)
    if data is None or not isinstance(data.get("taxas"), list):
        return _error("Envie {\"taxas\": [...]}.")
    if len(data["taxas"]) > 500:
        return _error("Envie no máximo 500 categorias por vez.")

    alteracoes = []
    for i, item in enumerate(data["taxas"]):
        if not isinstance(item, dict):
            return _error(f"Item {i + 1} inválido.")
        marketplace = normalize_platform(item.get("marketplace"))
        categoria = str(item.get("categoria") or "").strip()[:120]
        chave = normalize_text(categoria)[:120]
        if not marketplace or not chave:
            return _error(f"Item {i + 1}: informe marketplace e categoria.")
        bruto = item.get("taxa")
        if bruto in (None, ""):
            alteracoes.append((marketplace, categoria, chave, None))
            continue
        try:
            taxa = Decimal(str(bruto).replace(",", ".")).quantize(Decimal("0.01"))
        except Exception:
            return _error(f"Taxa inválida para {categoria}.", 400, campos={"taxa": [categoria]})
        if not (Decimal("0.01") <= taxa <= Decimal("30.00")):
            return _error(f"A taxa de {categoria} deve ficar entre 0,01% e 30%.", 400, campos={"taxa": [categoria]})
        alteracoes.append((marketplace, categoria, chave, taxa))

    with transaction.atomic():
        for marketplace, categoria, chave, taxa in alteracoes:
            filtro = {"owner": user, "marketplace": marketplace, "categoria_chave": chave}
            if taxa is None:
                TaxaComissaoCategoria.objects.filter(**filtro).delete()
            else:
                TaxaComissaoCategoria.objects.update_or_create(
                    **filtro, defaults={"categoria": categoria, "taxa": taxa},
                )
    # O ranking usa a comissão: recalcula para refletir as taxas novas.
    atualizar_produtos_quentes(user, forcar=True)
    return JsonResponse(_commission_rates_payload(user))


@desktop_auth_required
def frontend_product_commission(request, pk):
    """PUT {taxa: número|null}: comissão real de um produto específico (null limpa)."""
    if request.method != "PUT":
        return _error("Use PUT.", 405)
    produto = Produto.objects.filter(owner=request.desktop_user, pk=pk).first()
    if produto is None:
        return _error("Produto não encontrado.", 404)
    data = _json_body(request)
    if data is None:
        return _error("JSON inválido.")
    bruto = data.get("taxa")
    if bruto in (None, ""):
        taxa = Decimal("0.00")
    else:
        try:
            taxa = Decimal(str(bruto).replace(",", ".")).quantize(Decimal("0.01"))
        except Exception:
            return _error("Taxa inválida.", 400, campos={"taxa": ["Informe um número."]})
        if not (Decimal("0.01") <= taxa <= Decimal("30.00")):
            return _error("A taxa deve ficar entre 0,01% e 30%.", 400, campos={"taxa": ["Entre 0,01% e 30%."]})
    produto.comissao_porcentagem = taxa
    produto.comissao_valor = Decimal("0.00")
    produto.save(update_fields=["comissao_porcentagem", "comissao_valor", "atualizado_em"])
    atualizar_produtos_quentes(request.desktop_user, forcar=True)
    ranking = ProdutoQuente.objects.filter(owner=request.desktop_user, produto=produto).first()
    return JsonResponse({"sucesso": True, "produto": _hot_product_json(produto, ranking)})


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
    if request.method == "DELETE":
        body = _json_body(request) or {}
        raw_id = request.GET.get("id") or request.GET.get("chave") or body.get("id") or body.get("chave")
        chave = normalizar_chave(raw_id)
        if not chave:
            return _error("Informe a categoria para excluir.")
        deleted, _ = TemplateOferta.objects.filter(
            owner=user, tipo="KEYWORD", chave=chave, nativo=False
        ).delete()
        if not deleted:
            return _error("Categoria personalizada não encontrada.", 404)
        return JsonResponse({"sucesso": True, "id": chave})

    if request.method != "POST":
        return _error("Use GET, POST ou DELETE.", 405)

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


def _catalog_json(produto, rates=None):
    try:
        afiliado = produto.afiliado
    except Afiliado.DoesNotExist:
        afiliado = None
    link = (afiliado.link_afiliado or "").strip() if afiliado else ""
    platform = MARKETPLACE_TO_PLATFORM.get(str(produto.marketplace).upper(), "outros")
    taxa_comissao, origem_taxa = commission_rate_with_source(produto, rates)
    comissao_venda, _ = estimate_commission_per_sale(produto, rates)
    return {
        "id": str(produto.pk),
        "name": produto.nome,
        "platform": platform,
        "platform_display_name": PLATFORM_LABELS[platform],
        "category": produto.categoria,
        "price": _num(produto.preco_atual),
        "commission_percentage": float(taxa_comissao),
        "commission_source": origem_taxa,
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
        qs = qs.filter(categoria__iexact=category)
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
    _rates = load_commission_rates(user.pk)
    return JsonResponse({
        "count": page.paginator.count,
        "next": page_number + 1 if page.has_next() else None,
        "previous": page_number - 1 if page.has_previous() else None,
        "results": [_catalog_json(p, _rates) for p in page.object_list],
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


def _serialize_connection(conn):
    return {
        "id": conn.pk,
        "provider": conn.provider,
        "account_label": conn.account_label,
        "status": conn.status,
        "is_active": conn.is_active,
        "last_validated_at": conn.last_validated_at.isoformat() if conn.last_validated_at else None,
        "last_synced_at": conn.last_sync_at.isoformat() if conn.last_sync_at else None,
        "created_at": conn.created_at.isoformat() if conn.created_at else None,
    }


@desktop_auth_required
def frontend_integrations(request):
    """Lista ou cria/atualiza conexões de marketplace do usuário (sem expor credenciais)."""
    from django.core.exceptions import ImproperlyConfigured
    from integrations.models import MarketplaceConnection
    from integrations.services.providers import provider_capabilities

    user = request.desktop_user
    if request.method == "GET":
        rows = MarketplaceConnection.objects.filter(user=user).order_by(
            "provider", "-is_active", "-created_at"
        )
        return JsonResponse({
            "sucesso": True,
            "capabilities": provider_capabilities(),
            "connections": [_serialize_connection(conn) for conn in rows],
        })

    if request.method != "POST":
        return _error("Use GET ou POST.", 405)

    data = _json_body(request)
    if data is None:
        return _error("JSON inválido.")

    provider = str(data.get("provider") or "").strip().lower()
    if provider == "mercadolivre":
        provider = "mercado_livre"
    allowed_providers = {choice[0] for choice in MarketplaceConnection.PROVIDERS}
    if provider not in allowed_providers:
        return _error("Provedor inválido. Use amazon, magalu, mercado_livre ou shopee.")

    account_label = str(data.get("account_label") or "Conta principal").strip()[:180] or "Conta principal"
    cred_fields = {}
    for key in ("client_id", "client_secret", "partner_tag", "affiliate_id", "marketplace", "redirect_uri"):
        val = str(data.get(key) or "").strip()
        if val:
            cred_fields[key] = val

    with transaction.atomic():
        conn, created = MarketplaceConnection.objects.get_or_create(
            user=user,
            provider=provider,
            account_label=account_label,
            defaults={"status": "connected" if (cred_fields or provider == "magalu") else "pending", "is_active": True},
        )
        conn.is_active = True
        if cred_fields:
            try:
                existing_creds = {} if created else conn.get_credentials()
            except Exception:
                existing_creds = {}
            merged = {**existing_creds, **cred_fields}
            try:
                conn.set_credentials(merged)
            except ImproperlyConfigured as exc:
                return _error(str(exc), 400)
            conn.status = "connected"
            conn.last_validated_at = timezone.now()
        elif provider == "magalu":
            conn.status = "connected"
            conn.last_validated_at = timezone.now()
        elif created:
            conn.status = "pending"
        conn.save()

    return JsonResponse({"sucesso": True, "connection": _serialize_connection(conn)}, status=201 if created else 200)


@desktop_auth_required
def frontend_integration_detail(request, pk):
    """Desconecta/remove uma conexão de marketplace do usuário."""
    from integrations.models import MarketplaceConnection

    if request.method != "DELETE":
        return _error("Use DELETE.", 405)
    conn = MarketplaceConnection.objects.filter(pk=pk, user=request.desktop_user).first()
    if not conn:
        return _error("Integração não encontrada.", 404)
    conn.delete()
    return JsonResponse({"sucesso": True})


def _settings_payload(user):
    from .services import resolver_alerta_canal  # noqa: F401
    perfil, _ = PerfilUsuario.objects.get_or_create(owner=user)
    auto, _ = ConfiguracaoAutomacao.objects.get_or_create(owner=user)
    telegram, _ = ConfiguracaoCanal.objects.get_or_create(owner=user, canal="TELEGRAM")
    whatsapp, _ = ConfiguracaoCanal.objects.get_or_create(owner=user, canal="WHATSAPP")
    security_cfg = AccountSecuritySettings.objects.filter(owner=user).first()
    devices = TrustedDevice.objects.filter(owner=user, revoked_at__isnull=True).order_by("-last_used_at", "-created_at")[:20]
    event_labels = dict(SecurityEvent.EVENT_TYPES)
    events = SecurityEvent.objects.filter(owner=user).order_by("-created_at")[:15]
    alerts = AlertaSistema.objects.filter(owner=user, resolvido=False).order_by("-atualizado_em")[:15]

    try:
        from notifications.models import Notification
        unread_notifications = Notification.objects.filter(user=user, is_read=False).count()
    except Exception:
        unread_notifications = 0

    return {
        "sucesso": True,
        "preferences": {
            "theme_preference": perfil.theme_preference or "light",
            "timezone": perfil.timezone or "America/Sao_Paulo",
            "meta_investimento_mensal": _num(perfil.meta_investimento_mensal),
            "meta_retorno_mensal": _num(perfil.meta_retorno_mensal),
            "campanha_sazonal": auto.campanha_sazonal or "NENHUM",
            "turno_padrao": auto.turno_padrao or "",
            "cache_retencao_hours": int(auto.cache_retencao_hours or 120),
        },
        "notifications": {
            "auto_publicar_ofertas": bool(auto.auto_publicar_ofertas),
            "canais_automaticos": list(auto.canais_automaticos or []),
            "telegram": {
                "ativo": bool(telegram.ativo),
                "destino": telegram.destino or "",
                "token_salvo": bool(telegram.token),
            },
            "whatsapp": {
                "ativo": bool(whatsapp.ativo),
                "destino": whatsapp.destino or "",
                "endpoint": whatsapp.endpoint or "",
                "token_salvo": bool(whatsapp.token),
            },
            "unread_notifications": unread_notifications,
            "recent_alerts": [
                {
                    "id": a.pk,
                    "codigo": a.codigo,
                    "canal": a.canal,
                    "nivel": a.nivel,
                    "titulo": a.titulo,
                    "mensagem": a.mensagem,
                    "atualizado_em": a.atualizado_em.isoformat() if a.atualizado_em else None,
                }
                for a in alerts
            ],
        },
        "security": {
            "totp_enabled": bool(security_cfg and security_cfg.totp_enabled),
            "security_version": int(security_cfg.security_version) if security_cfg else 0,
            "trusted_devices": [
                {
                    "id": d.pk,
                    "label": d.label,
                    "device_type": d.device_type,
                    "created_at": d.created_at.isoformat() if d.created_at else None,
                    "last_used_at": d.last_used_at.isoformat() if d.last_used_at else None,
                    "expires_at": d.expires_at.isoformat() if d.expires_at else None,
                }
                for d in devices
            ],
            "recent_events": [
                {
                    "id": e.pk,
                    "event_type": e.event_type,
                    "label": event_labels.get(e.event_type, e.event_type),
                    "created_at": e.created_at.isoformat() if e.created_at else None,
                }
                for e in events
            ],
        },
    }


def _parse_optional_decimal(value):
    if value in (None, ""):
        return None
    try:
        dec = Decimal(str(value).replace(",", "."))
        if dec < 0:
            raise ValueError("O valor da meta não pode ser negativo.")
        return dec.quantize(Decimal("0.01"))
    except Exception as exc:
        raise ValueError("Informe um valor numérico válido para a meta.") from exc


@desktop_auth_required
def frontend_settings(request):
    """Lê ou atualiza preferências, divulgação/notificações e dados de segurança da conta."""
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    from .services import registrar_alerta_canal, resolver_alerta_canal

    user = request.desktop_user
    if request.method == "GET":
        return JsonResponse(_settings_payload(user))
    if request.method not in ("PATCH", "PUT"):
        return _error("Use GET ou PATCH.", 405)

    data = _json_body(request)
    if data is None:
        return _error("JSON inválido.")

    with transaction.atomic():
        prefs_data = data.get("preferences")
        if isinstance(prefs_data, dict):
            perfil, _ = PerfilUsuario.objects.get_or_create(owner=user)
            auto, _ = ConfiguracaoAutomacao.objects.get_or_create(owner=user)

            if "theme_preference" in prefs_data:
                theme = str(prefs_data.get("theme_preference") or "").strip().lower()
                if theme not in ("light", "dark"):
                    return _error("Tema inválido. Use light ou dark.")
                perfil.theme_preference = theme

            if "timezone" in prefs_data:
                tz = str(prefs_data.get("timezone") or "America/Sao_Paulo").strip()
                try:
                    ZoneInfo(tz)
                except ZoneInfoNotFoundError:
                    return _error("Fuso horário IANA inválido (ex: America/Sao_Paulo).")
                perfil.timezone = tz

            for meta_field in ("meta_investimento_mensal", "meta_retorno_mensal"):
                if meta_field in prefs_data:
                    try:
                        setattr(perfil, meta_field, _parse_optional_decimal(prefs_data.get(meta_field)))
                    except ValueError as exc:
                        return _error(str(exc))

            perfil.save()

            if "campanha_sazonal" in prefs_data:
                auto.campanha_sazonal = str(prefs_data.get("campanha_sazonal") or "NENHUM").strip()[:80]
            if "turno_padrao" in prefs_data:
                auto.turno_padrao = str(prefs_data.get("turno_padrao") or "").strip()[:20]
            if "cache_retencao_hours" in prefs_data:
                try:
                    auto.cache_retencao_hours = max(1, int(prefs_data.get("cache_retencao_hours") or 120))
                except (TypeError, ValueError):
                    return _error("Retenção de cache inválida.")
            auto.save()

        notif_data = data.get("notifications")
        if isinstance(notif_data, dict):
            auto, _ = ConfiguracaoAutomacao.objects.get_or_create(owner=user)
            telegram, _ = ConfiguracaoCanal.objects.get_or_create(owner=user, canal="TELEGRAM")
            whatsapp, _ = ConfiguracaoCanal.objects.get_or_create(owner=user, canal="WHATSAPP")

            if isinstance(notif_data.get("telegram"), dict):
                tg = notif_data["telegram"]
                if "destino" in tg:
                    telegram.destino = str(tg.get("destino") or "").strip()[:255]
                if str(tg.get("token") or "").strip():
                    telegram.token = str(tg.get("token")).strip()
                tg_valid = bool(telegram.token and telegram.destino)
                if "ativo" in tg:
                    telegram.ativo = bool(tg.get("ativo")) and tg_valid
                else:
                    telegram.ativo = telegram.ativo and tg_valid
                telegram.save()
                if tg_valid or not telegram.ativo:
                    resolver_alerta_canal(user, "TELEGRAM")
                else:
                    registrar_alerta_canal(user, "TELEGRAM", "Token e chat_id são obrigatórios quando o canal está ativo.")

            if isinstance(notif_data.get("whatsapp"), dict):
                wa = notif_data["whatsapp"]
                if "destino" in wa:
                    whatsapp.destino = str(wa.get("destino") or "").strip()[:255]
                if "endpoint" in wa:
                    whatsapp.endpoint = str(wa.get("endpoint") or "").strip()[:1000]
                if str(wa.get("token") or "").strip():
                    whatsapp.token = str(wa.get("token")).strip()
                wa_valid = bool(whatsapp.token and whatsapp.destino and whatsapp.endpoint)
                if "ativo" in wa:
                    whatsapp.ativo = bool(wa.get("ativo")) and wa_valid
                else:
                    whatsapp.ativo = whatsapp.ativo and wa_valid
                whatsapp.save()
                if wa_valid or not whatsapp.ativo:
                    resolver_alerta_canal(user, "WHATSAPP")
                else:
                    registrar_alerta_canal(user, "WHATSAPP", "Token, endpoint e destino são obrigatórios quando o canal está ativo.")

            canais = list(auto.canais_automaticos or [])
            if isinstance(notif_data.get("canais_automaticos"), list):
                requested = {str(c).upper() for c in notif_data["canais_automaticos"]}
                canais = []
                if telegram.ativo and "TELEGRAM" in requested:
                    canais.append("TELEGRAM")
                if whatsapp.ativo and "WHATSAPP" in requested:
                    canais.append("WHATSAPP")
            if "auto_publicar_ofertas" in notif_data:
                auto.auto_publicar_ofertas = bool(notif_data.get("auto_publicar_ofertas")) and bool(canais)
            auto.canais_automaticos = canais
            auto.save()

    return JsonResponse(_settings_payload(user))


@desktop_auth_required
def frontend_revoke_device(request, device_id):
    """Revoga um dispositivo confiável do usuário autenticado."""
    if request.method != "POST":
        return _error("Use POST.", 405)
    user = request.desktop_user
    device = TrustedDevice.objects.filter(pk=device_id, owner=user, revoked_at__isnull=True).first()
    if not device:
        return _error("Dispositivo não encontrado ou já revogado.", 404)
    with transaction.atomic():
        device.revoked_at = timezone.now()
        device.save(update_fields=["revoked_at"])
        SecurityEvent.objects.create(owner=user, event_type="DEVICE_REVOKED")
    return JsonResponse(_settings_payload(user))


@csrf_exempt
@desktop_auth_required
def frontend_dispatch(request):
    """Dispara mensagem + produtos selecionados para o Telegram configurado do usuário."""
    import urllib.request
    import urllib.error

    if request.method != "POST":
        return _error("Método não permitido.", status=405)

    user = request.desktop_user
    data = _json_body(request)
    if data is None:
        return _error("JSON inválido.")

    title = (data.get("title") or "").strip()
    caption = (data.get("caption") or "").strip()
    products = data.get("products") or []

    telegram = ConfiguracaoCanal.objects.filter(owner=user, canal="TELEGRAM").first()
    if not telegram or not telegram.token or not telegram.destino:
        return _error("Canal Telegram não configurado (token/chat_id ausentes).", status=400)

    lines = []
    if title:
        lines.append(f"*{title}*")
    if caption:
        lines.append(caption)
    if products:
        lines.append("\n*Produtos selecionados:*")
        for p in products:
            name = p.get("name") or "Produto"
            price = p.get("price")
            link = p.get("affiliate_link") or ""
            price_str = f" (R$ {float(price):.2f})" if price is not None else ""
            lines.append(f"• {name}{price_str}{f' - {link}' if link else ''}")

    text = "\n".join(lines).strip() or "Nova divulgação Scallora"
    payload = json.dumps({
        "chat_id": telegram.destino,
        "text": text,
        "parse_mode": "Markdown",
    }).encode("utf-8")

    req = urllib.request.Request(
        f"https://api.telegram.org/bot{telegram.token}/sendMessage",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return JsonResponse({"ok": True, "telegram": body})
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="ignore")
        return _error(f"Erro ao enviar para o Telegram: {err_body}", status=502)
    except Exception as exc:
        return _error(f"Falha na conexão com Telegram: {exc}", status=502)


# ------------------------------------------------------- recuperação de senha
#
# Fluxo: o front envia o e-mail -> enviamos um link para
# <front>/redefinir-senha?uid=...&token=... -> o front envia a nova senha.
# O token é o default_token_generator do Django: expira em
# PASSWORD_RESET_TIMEOUT e deixa de valer assim que a senha muda. Como o token
# Bearer inclui o hash da sessão, a troca de senha também derruba logins antigos.

PASSWORD_RESET_RESEND_SECONDS = 60
_RESET_SENT_MESSAGE = (
    "Enviamos um link para redefinir sua senha. Ele chega em instantes; "
    "confira também a caixa de spam."
)
_RESET_NOT_FOUND = "Não encontramos uma conta com esse e-mail."
_RESET_THROTTLED = (
    "Acabamos de enviar um link para esse e-mail. Confira a caixa de entrada e o spam "
    "ou aguarde 1 minuto para pedir outro."
)
_RESET_SEND_FAILED = "Não foi possível enviar o e-mail agora. Tente novamente em alguns minutos."
_RESET_NOT_CONFIGURED = (
    "O envio de e-mails ainda não está configurado no servidor. "
    "Fale com o suporte para redefinir sua senha."
)
_RESET_INVALID_LINK = "Link de redefinição inválido ou expirado. Solicite um novo."


def _frontend_base_url(request):
    """Origem do front para montar o link do e-mail, sem confiar em Origin arbitrário.

    Ordem: FRONTEND_URL > Origin da mesma origem/autorizado > domínio de produção da
    Vercel > host da própria requisição (já validado por ALLOWED_HOSTS).
    """
    import os
    from urllib.parse import urlparse

    from django.conf import settings

    configured = (getattr(settings, "FRONTEND_URL", "") or "").strip().rstrip("/")
    if configured:
        return configured
    origin = (request.headers.get("Origin") or "").strip().rstrip("/")
    if origin:
        parsed = urlparse(origin)
        host = parsed.hostname or ""
        allowed = {o.rstrip("/") for o in getattr(settings, "CORS_ALLOWED_ORIGINS", [])}
        same_origin = parsed.netloc and parsed.netloc == request.get_host()
        if same_origin or origin in allowed or (settings.DEBUG and host in ("localhost", "127.0.0.1")):
            return origin
    production = os.environ.get("VERCEL_PROJECT_PRODUCTION_URL", "").strip().rstrip("/")
    if production:
        return production if production.startswith("http") else f"https://{production}"
    return request.build_absolute_uri("/").rstrip("/")


def _email_backend_is_console() -> bool:
    from django.conf import settings

    return "console" in (getattr(settings, "EMAIL_BACKEND", "") or "").lower()


def _password_reset_link(user, request) -> str:
    from urllib.parse import urlencode

    from django.contrib.auth.tokens import default_token_generator
    from django.utils.encoding import force_bytes
    from django.utils.http import urlsafe_base64_encode

    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    return f"{_frontend_base_url(request)}/redefinir-senha?{urlencode({'uid': uid, 'token': token})}"


def _password_reset_email_content(nome: str, link: str, minutes: int) -> tuple[str, str]:
    """Versão texto e HTML do e-mail (HTML com estilos inline, compatível com Gmail/Outlook)."""
    from django.utils.html import escape

    text = (
        f"Olá, {nome}!\n\n"
        "Recebemos um pedido para redefinir a senha da sua conta Scallora.\n\n"
        f"Para criar uma nova senha, acesse o link abaixo (válido por {minutes} minutos e utilizável uma única vez):\n"
        f"{link}\n\n"
        "Se você não fez esse pedido, ignore este e-mail: sua senha atual continua valendo.\n\n"
        "Equipe Scallora"
    )
    safe_link = escape(link)
    html = f"""<!DOCTYPE html>
<html lang="pt-BR"><body style="margin:0;padding:0;background:#f1f5f9;font-family:Arial,Helvetica,sans-serif;color:#0f172a">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f1f5f9;padding:32px 12px">
<tr><td align="center">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:520px;background:#ffffff;border:1px solid #e2e8f0;border-radius:8px">
<tr><td style="padding:28px 32px 0;font-size:20px;font-weight:800;letter-spacing:1px;color:#2563eb">SCALLORA</td></tr>
<tr><td style="padding:20px 32px 0;font-size:22px;font-weight:700;color:#0f172a">Redefina sua senha</td></tr>
<tr><td style="padding:12px 32px 0;font-size:15px;line-height:1.6;color:#334155">
Olá, {escape(nome)}! Recebemos um pedido para redefinir a senha da sua conta Scallora.
Clique no botão abaixo para criar uma nova senha.</td></tr>
<tr><td style="padding:24px 32px"><a href="{safe_link}" style="display:inline-block;background:#2563eb;color:#ffffff;text-decoration:none;font-weight:700;font-size:15px;padding:12px 22px;border-radius:6px">Criar nova senha</a></td></tr>
<tr><td style="padding:0 32px;font-size:13px;line-height:1.6;color:#64748b">
O link vale por {minutes} minutos e só pode ser usado uma vez. Se o botão não funcionar, copie e cole este endereço no navegador:<br>
<a href="{safe_link}" style="color:#2563eb;word-break:break-all">{safe_link}</a></td></tr>
<tr><td style="padding:24px 32px 28px;font-size:13px;line-height:1.6;color:#64748b;border-top:1px solid #e2e8f0">
Não foi você? Ignore este e-mail: sua senha atual continua valendo.</td></tr>
</table></td></tr></table></body></html>"""
    return text, html


def _send_password_reset_email(user, request) -> tuple[str, str]:
    """Envia o link. Devolve (status, link) com status em sent/throttled/failed."""
    import logging

    from django.conf import settings
    from django.core.mail import EmailMultiAlternatives

    from .security import record_security_event

    link = _password_reset_link(user, request)
    recent = SecurityEvent.objects.filter(
        owner=user,
        event_type="PASSWORD_RESET_REQUESTED",
        created_at__gte=timezone.now() - timedelta(seconds=PASSWORD_RESET_RESEND_SECONDS),
    ).exists()
    if recent:
        return "throttled", link
    record_security_event(user, "PASSWORD_RESET_REQUESTED")

    minutes = max(1, int(getattr(settings, "PASSWORD_RESET_TIMEOUT", 3600)) // 60)
    nome = (user.first_name or "").strip() or "afiliado"
    text, html = _password_reset_email_content(nome, link, minutes)
    try:
        email = EmailMultiAlternatives(
            "Redefinição de senha — Scallora",
            text,
            getattr(settings, "DEFAULT_FROM_EMAIL", "no-reply@localhost"),
            [user.email],
        )
        email.attach_alternative(html, "text/html")
        email.send(fail_silently=False)
    except Exception:
        # Não registrar a exceção: o provedor pode ecoar o link secreto.
        logging.getLogger(__name__).warning("Falha ao enviar e-mail de redefinição de senha para a conta %s.", user.pk)
        record_security_event(user, "PASSWORD_RESET_FAILED")
        # Libera um novo pedido imediato depois de uma falha de envio.
        _clear_last_reset_request(user)
        return "failed", link
    return "sent", link


def _clear_last_reset_request(user) -> None:
    last = (
        SecurityEvent.objects.filter(owner=user, event_type="PASSWORD_RESET_REQUESTED")
        .order_by("-created_at").values_list("pk", flat=True).first()
    )
    if last:
        SecurityEvent.objects.filter(pk=last).delete()


def _user_from_reset_link(uid, token):
    from django.contrib.auth import get_user_model
    from django.contrib.auth.tokens import default_token_generator
    from django.utils.encoding import force_str
    from django.utils.http import urlsafe_base64_decode

    User = get_user_model()
    try:
        pk = force_str(urlsafe_base64_decode(str(uid or "")))
        user = User.objects.get(pk=pk, is_active=True)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        return None
    if not default_token_generator.check_token(user, str(token or "")):
        return None
    return user


@csrf_exempt
def frontend_password_reset_request(request):
    """Envia o link de redefinição de senha para o e-mail da conta."""
    from django.conf import settings
    from django.contrib.auth import get_user_model
    from django.core.validators import validate_email

    if request.method != "POST":
        return _error("Use POST.", 405)
    data = _json_body(request)
    if data is None:
        return _error("JSON inválido.")

    if _rate_limited(request, "password-reset", limit=10, window=900):
        return _too_many()
    email = str(data.get("email", "")).strip().lower()
    try:
        validate_email(email)
    except ValidationError:
        return _error("Informe um e-mail válido.", 400, campos={"email": ["Informe um e-mail válido."]})

    User = get_user_model()
    user = User.objects.filter(email__iexact=email, is_active=True).order_by("pk").first()
    if user is None:
        user = User.objects.filter(username__iexact=email, is_active=True).order_by("pk").first()
    if user is None or not user.email or not user.has_usable_password():
        return _error(_RESET_NOT_FOUND, 404, codigo="email_not_found", campos={"email": [_RESET_NOT_FOUND]})

    console = _email_backend_is_console()
    if console and not settings.DEBUG:
        # Em produção sem SMTP o e-mail iria só para o log: melhor avisar do que fingir que enviou.
        return _error(_RESET_NOT_CONFIGURED, 503, codigo="email_not_configured")

    status, link = _send_password_reset_email(user, request)
    payload = {"sucesso": True, "mensagem": _RESET_SENT_MESSAGE}
    if console:
        # Só em DEBUG: o e-mail não sai do computador, então o link vai na resposta para testar o fluxo.
        payload.update(mensagem="Modo desenvolvimento: o e-mail não é enviado de verdade. Use o link abaixo.", dev_link=link)
        return JsonResponse(payload)
    if status == "throttled":
        return _error(_RESET_THROTTLED, 429, codigo="throttled")
    if status == "failed":
        return _error(_RESET_SEND_FAILED, 502, codigo="send_failed")
    return JsonResponse(payload)


@csrf_exempt
def frontend_email_check(request):
    """Valida um e-mail do cadastro: formato, domínio existente e se já tem conta."""
    from django.contrib.auth import get_user_model
    from django.core.validators import validate_email

    from .email_check import email_domain_error

    if request.method != "POST":
        return _error("Use POST.", 405)
    data = _json_body(request)
    if data is None:
        return _error("JSON inválido.")

    if _rate_limited(request, "email-check", limit=30, window=300):
        return _too_many("Muitas verificações seguidas. Aguarde alguns minutos.")

    email = str(data.get("email", "")).strip().lower()
    try:
        validate_email(email)
    except ValidationError:
        return JsonResponse({"sucesso": True, "valido": False, "erro": "Informe um e-mail válido."})

    User = get_user_model()
    if User.objects.filter(Q(email__iexact=email) | Q(username__iexact=email)).exists():
        return JsonResponse({
            "sucesso": True, "valido": False, "codigo": "email_taken",
            "erro": "Já existe uma conta com esse e-mail.",
        })
    domain_error = email_domain_error(email)
    if domain_error:
        return JsonResponse({"sucesso": True, "valido": False, "codigo": "domain_invalid", "erro": domain_error})
    return JsonResponse({"sucesso": True, "valido": True})


@csrf_exempt
def frontend_password_reset_validate(request):
    """Confere se o link ainda vale, para o front mostrar o formulário ou o aviso."""
    if request.method != "POST":
        return _error("Use POST.", 405)
    data = _json_body(request)
    if data is None:
        return _error("JSON inválido.")
    if _user_from_reset_link(data.get("uid"), data.get("token")) is None:
        return _error(_RESET_INVALID_LINK, 400, codigo="invalid_token")
    return JsonResponse({"sucesso": True})


@csrf_exempt
def frontend_password_reset_confirm(request):
    from django.contrib.auth.password_validation import validate_password

    from .security import clear_login_failures, record_security_event

    if request.method != "POST":
        return _error("Use POST.", 405)
    data = _json_body(request)
    if data is None:
        return _error("JSON inválido.")

    user = _user_from_reset_link(data.get("uid"), data.get("token"))
    if user is None:
        return _error(_RESET_INVALID_LINK, 400, codigo="invalid_token")

    password = str(data.get("password", ""))
    confirmation = str(data.get("password_confirm", password))
    if not password:
        return _error("Informe a nova senha.", 400, campos={"password": ["Informe a nova senha."]})
    if password != confirmation:
        return _error("As senhas não coincidem.", 400, campos={"password_confirm": ["As senhas não coincidem."]})
    try:
        validate_password(password, user=user)
    except ValidationError as exc:
        messages = list(exc.messages)
        return _error(messages[0], 400, campos={"password": messages})

    user.set_password(password)
    user.save(update_fields=["password"])
    clear_login_failures(user)
    record_security_event(user, "PASSWORD_RESET_COMPLETED")
    return JsonResponse({"sucesso": True, "mensagem": "Senha redefinida com sucesso. Entre com a nova senha."})
