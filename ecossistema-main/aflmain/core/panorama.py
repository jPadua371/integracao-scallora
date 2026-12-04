"""Serviços da Visão Panorâmica e seus filtros globais.

Filtros dimensionais compartilham apenas o rótulo selecionado pelo usuário.
Eles não criam vínculo, identidade externa nem atribuição entre modelos.
"""
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone

from core.models import Afiliado, Oferta, Produto


DATE_FORMAT = "%Y-%m-%d"
MAX_FILTER_LABEL_LENGTH = 120


def _unique_labels(values):
    chosen = {}
    for value in values:
        label = str(value or "").strip()
        if not label:
            continue
        key = label.casefold()
        chosen.setdefault(key, label)
    return sorted(chosen.values(), key=str.casefold)


def dashboard_filter_options(user):
    """Lista rótulos disponíveis apenas nos dados do usuário autenticado."""
    from cpa.models import Platform as CPAPlatform
    from financeiro.models import Marketplace as ROIMarketplace, Product as ROIProduct
    from ltv.models import Marketplace as LTVMarketplace, Product as LTVProduct

    platforms = []
    platforms.extend(Produto.objects.filter(owner=user).values_list("marketplace", flat=True).distinct())
    platforms.extend(CPAPlatform.objects.filter(user=user).values_list("name", flat=True).distinct())
    platforms.extend(ROIMarketplace.objects.filter(user=user).values_list("name", flat=True).distinct())
    platforms.extend(LTVMarketplace.objects.filter(user=user).values_list("name", flat=True).distinct())

    niches = []
    niches.extend(Produto.objects.filter(owner=user).values_list("categoria", flat=True).distinct())
    niches.extend(ROIProduct.objects.filter(user=user).values_list("category", flat=True).distinct())
    niches.extend(LTVProduct.objects.filter(user=user).values_list("category", flat=True).distinct())
    profile_niche = getattr(getattr(user, "perfil_local", None), "nicho", "")
    niches.append(profile_niche)
    return {"platforms": _unique_labels(platforms), "niches": _unique_labels(niches)}


def _parse_date(value):
    if not value:
        return None
    try:
        parsed = date.fromisoformat(str(value).strip())
    except (TypeError, ValueError):
        return None
    return parsed


def parse_dashboard_filters(params, user):
    """Valida GET params; início padrão é mês atual até hoje.

    Datas vazias explicitamente permitem histórico completo. Rótulos de
    plataforma/nicho precisam existir entre os dados do próprio usuário.
    """
    today = timezone.localdate()
    first_of_month = today.replace(day=1)
    has_date_query = "start_date" in params or "end_date" in params or params.get("all_time") == "1"
    if not has_date_query:
        start_date, end_date = first_of_month, today
    elif params.get("all_time") == "1":
        start_date, end_date = None, None
    else:
        raw_start = (params.get("start_date") or "").strip()
        raw_end = (params.get("end_date") or "").strip()
        start_date = _parse_date(raw_start) if raw_start else None
        end_date = _parse_date(raw_end) if raw_end else None

    errors = []
    raw_start = (params.get("start_date") or "").strip()
    raw_end = (params.get("end_date") or "").strip()
    if has_date_query and params.get("all_time") != "1":
        if raw_start and start_date is None:
            errors.append("A data inicial é inválida.")
        if raw_end and end_date is None:
            errors.append("A data final é inválida.")
        if start_date and end_date and start_date > end_date:
            errors.append("A data inicial não pode ser posterior à data final.")
        if start_date and start_date > today:
            errors.append("A data inicial não pode estar no futuro.")
        if end_date and end_date > today:
            errors.append("A data final não pode estar no futuro.")
        if errors:
            start_date, end_date = first_of_month, today

    options = dashboard_filter_options(user)

    def match_option(param_name, available):
        raw = (params.get(param_name) or "").strip()
        if not raw:
            return ""
        if len(raw) > MAX_FILTER_LABEL_LENGTH:
            errors.append(f"O filtro {param_name} excede o tamanho permitido.")
            return "__filtro_invalido__"
        match = next((item for item in available if item.casefold() == raw.casefold()), None)
        if match is None:
            errors.append(f"O filtro {param_name} não corresponde a uma opção disponível para esta conta.")
            return raw
        return match

    return {
        "start_date": start_date,
        "end_date": end_date,
        "platform": match_option("platform", options["platforms"]),
        "niche": match_option("niche", options["niches"]),
        "platform_options": options["platforms"],
        "niche_options": options["niches"],
        "errors": errors,
        "all_time": start_date is None and end_date is None,
    }


def _catalog_scope(user, filters):
    qs = Produto.objects.filter(owner=user)
    if filters["start_date"]:
        qs = qs.filter(criado_em__date__gte=filters["start_date"])
    if filters["end_date"]:
        qs = qs.filter(criado_em__date__lte=filters["end_date"])
    if filters["platform"]:
        qs = qs.filter(marketplace__iexact=filters["platform"])
    if filters["niche"]:
        qs = qs.filter(categoria__iexact=filters["niche"])
    return qs


def _build_catalog_summary(user, filters):
    # Produtos e links têm datas próprias: o filtro de período da contagem de
    # produtos usa Produto.criado_em; a contagem de links usa Afiliado.data_criacao.
    products = _catalog_scope(user, filters)

    links = Afiliado.objects.filter(
        produto__owner=user, status="OK", link_afiliado__isnull=False
    ).exclude(link_afiliado="")
    if filters["start_date"]:
        links = links.filter(data_criacao__date__gte=filters["start_date"])
    if filters["end_date"]:
        links = links.filter(data_criacao__date__lte=filters["end_date"])
    if filters["platform"]:
        links = links.filter(produto__marketplace__iexact=filters["platform"])
    if filters["niche"]:
        links = links.filter(produto__categoria__iexact=filters["niche"])

    offers = Oferta.objects.filter(owner=user, produto__owner=user)
    if filters["start_date"]:
        offers = offers.filter(criada_em__date__gte=filters["start_date"])
    if filters["end_date"]:
        offers = offers.filter(criada_em__date__lte=filters["end_date"])
    if filters["platform"]:
        offers = offers.filter(produto__marketplace__iexact=filters["platform"])
    if filters["niche"]:
        offers = offers.filter(produto__categoria__iexact=filters["niche"])

    rows = list(links.values("produto__categoria", "produto__marketplace"))
    category_counts = {}
    marketplace_counts = {}
    for row in rows:
        category = (row["produto__categoria"] or "Outros").strip() or "Outros"
        marketplace = (row["produto__marketplace"] or "Outros").strip() or "Outros"
        category_counts[category] = category_counts.get(category, 0) + 1
        marketplace_counts[marketplace] = marketplace_counts.get(marketplace, 0) + 1

    categories = [["Categoria", "Links"]]
    categories.extend([[name, count] for name, count in sorted(category_counts.items(), key=lambda item: item[0].casefold())])
    marketplaces = [["Marketplace", "Links"]]
    marketplaces.extend([[name, count] for name, count in sorted(marketplace_counts.items(), key=lambda item: item[0].casefold())])
    if len(categories) == 1:
        categories.append(["Sem links no recorte", 0])
    if len(marketplaces) == 1:
        marketplaces.append(["Sem links no recorte", 0])

    return {
        "products_count": products.count(),
        "active_links_count": links.count(),
        "offers_count": offers.count(),
        "offers_sent_count": offers.filter(status="ENVIADA").count(),
        "categories_chart": categories,
        "marketplaces_chart": marketplaces,
        "catalog_count_scope": "produtos por data de cadastro; links por data de criação e status atual OK; ofertas por data de criação",
    }


def _sales_query(user, filters):
    from financeiro.models import Commission

    qs = Commission.objects.filter(user=user, status="approved")
    if filters["start_date"]:
        qs = qs.filter(commission_date__gte=filters["start_date"])
    if filters["end_date"]:
        qs = qs.filter(commission_date__lte=filters["end_date"])
    if filters["platform"]:
        qs = qs.filter(marketplace__name__iexact=filters["platform"])
    if filters["niche"]:
        qs = qs.filter(product__category__iexact=filters["niche"])
    return qs


def _chart_bucket_field(filters):
    start, end = filters["start_date"], filters["end_date"]
    if start and end:
        return "day" if (end - start).days <= 92 else "month"
    return "month"


_SCRIPT_JSON_ESCAPES = {ord("<"): "\\u003C", ord(">"): "\\u003E", ord("&"): "\\u0026"}


def _script_json(value) -> str:
    """JSON seguro para colar dentro de <script> (nomes coletados não fecham a tag)."""
    import json

    return json.dumps(value, ensure_ascii=False).translate(_SCRIPT_JSON_ESCAPES)


def _build_sales_clicks_chart(user, filters):
    from cpa.models import PerformanceRecord
    from financeiro.models import Commission

    sales_base = Commission.objects.filter(user=user, status="approved")
    if filters["start_date"]:
        sales_base = sales_base.filter(commission_date__gte=filters["start_date"])
    if filters["end_date"]:
        sales_base = sales_base.filter(commission_date__lte=filters["end_date"])
    if filters["platform"]:
        sales_base = sales_base.filter(marketplace__name__iexact=filters["platform"])
    unknown_niche_sales = bool(filters["niche"] and sales_base.filter(product__isnull=True).exists())
    sales_qs = _sales_query(user, filters)
    sales_coverage = sales_qs.aggregate(
        rows=Count("id"),
        order_ids=Count("id", filter=~Q(order_id="")),
        transaction_ids=Count("id", filter=~Q(transaction_id="")),
        valued=Count("id", filter=Q(sale_value__isnull=False)),
    )
    total_sales_rows = sales_coverage["rows"] or 0
    identity_complete = bool(
        total_sales_rows and (
            sales_coverage["order_ids"] == total_sales_rows or
            sales_coverage["transaction_ids"] == total_sales_rows
        ) and sales_coverage["valued"] == total_sales_rows
    )
    if unknown_niche_sales:
        sales_status = "insufficient_data"
        sales_reason = "Há comissões aprovadas sem produto vinculado; não é possível determinar se pertencem ao nicho selecionado."
    elif not total_sales_rows:
        sales_status = "no_data"
        sales_reason = "Não há comissões aprovadas no escopo selecionado."
    elif not identity_complete:
        sales_status = "insufficient_data"
        sales_reason = "A série exige ID homogêneo de pedido/transação e valor de venda em todos os registros aprovados do recorte."
    else:
        sales_status = "available"
        sales_reason = "Contagem de registros de venda identificados por comissão; não representa unidades de produto."

    bucket = _chart_bucket_field(filters)
    sales_daily = {}
    if identity_complete and not unknown_niche_sales:
        if bucket == "day":
            sales_rows = sales_qs.values("commission_date").annotate(total=Count("id")).order_by("commission_date")
            sales_daily = {row["commission_date"].isoformat(): row["total"] for row in sales_rows}
        else:
            sales_rows = sales_qs.annotate(bucket=TruncMonth("commission_date")).values("bucket").annotate(total=Count("id")).order_by("bucket")
            sales_daily = {(row["bucket"].date() if hasattr(row["bucket"], "date") else row["bucket"]).isoformat(): row["total"] for row in sales_rows}

    clicks_status = "no_data"
    clicks_reason = "Não há registros CPA no escopo selecionado."
    clicks_daily = {}
    if filters["niche"]:
        clicks_status = "insufficient_data"
        clicks_reason = "Os registros CPA não possuem dimensão de nicho; os cliques foram omitidos para não ignorar o filtro global."
    else:
        clicks_qs = PerformanceRecord.objects.filter(user=user)
        if filters["start_date"]:
            clicks_qs = clicks_qs.filter(date__gte=filters["start_date"])
        if filters["end_date"]:
            clicks_qs = clicks_qs.filter(date__lte=filters["end_date"])
        if filters["platform"]:
            clicks_qs = clicks_qs.filter(campaign__platform__name__iexact=filters["platform"])
        click_count = clicks_qs.count()
        if click_count:
            clicks_status = "available"
            clicks_reason = "Cliques agregados reportados no CPA; não atribuídos às vendas exibidas na outra série."
            if bucket == "day":
                click_rows = clicks_qs.values("date").annotate(total=Sum("clicks")).order_by("date")
                clicks_daily = {row["date"].isoformat(): row["total"] for row in click_rows}
            else:
                click_rows = clicks_qs.annotate(bucket=TruncMonth("date")).values("bucket").annotate(total=Sum("clicks")).order_by("bucket")
                clicks_daily = {(row["bucket"].date() if hasattr(row["bucket"], "date") else row["bucket"]).isoformat(): row["total"] for row in click_rows}

    keys = sorted(set(sales_daily) | set(clicks_daily))
    chart_data = [["Período", "Vendas identificadas (ROI)", "Cliques registrados (CPA)"]]
    for key in keys:
        parsed = date.fromisoformat(key)
        label = parsed.strftime("%m/%Y" if bucket == "month" else "%d/%m")
        chart_data.append([label, sales_daily.get(key), clicks_daily.get(key)])
    if len(chart_data) == 1:
        chart_data.append(["Sem dados no recorte", None, None])
    return {
        "data": chart_data,
        "granularity": bucket,
        "sales_status": sales_status,
        "sales_reason": sales_reason,
        "clicks_status": clicks_status,
        "clicks_reason": clicks_reason,
    }


def _build_best_profitable_product(user, filters):
    from financeiro.models import Commission, Expense

    commissions = Commission.objects.filter(user=user, status="approved")
    expenses = Expense.objects.filter(user=user)
    if filters["start_date"]:
        commissions = commissions.filter(commission_date__gte=filters["start_date"])
        expenses = expenses.filter(date__gte=filters["start_date"])
    if filters["end_date"]:
        commissions = commissions.filter(commission_date__lte=filters["end_date"])
        expenses = expenses.filter(date__lte=filters["end_date"])
    if filters["platform"]:
        commissions = commissions.filter(marketplace__name__iexact=filters["platform"])
        expenses = expenses.filter(marketplace__name__iexact=filters["platform"])
    unknown_niche_commissions = bool(filters["niche"] and commissions.filter(product__isnull=True).exists())
    unknown_niche_expenses = bool(filters["niche"] and expenses.filter(product__isnull=True).exists())
    if unknown_niche_commissions or unknown_niche_expenses:
        return {"status": "insufficient_data", "reason": "Há comissões/despesas sem produto vinculado; não é possível classificá-las no nicho selecionado."}
    if filters["niche"]:
        commissions = commissions.filter(product__category__iexact=filters["niche"])
        expenses = expenses.filter(product__category__iexact=filters["niche"])

    total_commissions = commissions.count()
    total_expenses = expenses.count()
    if not total_commissions or not total_expenses:
        return {"status": "no_data" if not total_commissions and not total_expenses else "insufficient_data", "reason": "É necessário haver comissões aprovadas e despesas no recorte para comparar resultado por produto."}

    unassigned_commissions = commissions.filter(product__isnull=True).count()
    unassigned_expenses = expenses.filter(product__isnull=True).count()
    if unassigned_commissions or unassigned_expenses:
        return {"status": "insufficient_data", "reason": "Há comissões ou despesas sem produto financeiro vinculado. O ranking foi ocultado para não atribuir custos ou receitas por aproximação."}

    commission_rows = commissions.values("product_id", "product__name", "product__url", "product__marketplace__name").annotate(total=Sum("amount"), entries=Count("id"))
    expense_rows = expenses.values("product_id").annotate(total=Sum("amount"), entries=Count("id"))
    by_commission = {row["product_id"]: row for row in commission_rows}
    by_expense = {row["product_id"]: row for row in expense_rows}
    all_product_ids = set(by_commission) | set(by_expense)
    if not all_product_ids or any(pid not in by_commission or pid not in by_expense for pid in all_product_ids):
        return {"status": "insufficient_data", "reason": "Cada produto comparado precisa de comissão aprovada e despesa diretamente vinculadas no mesmo cadastro ROI."}

    results = []
    for product_id in all_product_ids:
        commission_row = by_commission[product_id]
        expense_row = by_expense[product_id]
        results.append({
            "id": product_id,
            "name": commission_row["product__name"],
            "url": commission_row["product__url"],
            "marketplace": commission_row["product__marketplace__name"],
            "commission_total": commission_row["total"] or Decimal("0.00"),
            "expense_total": expense_row["total"] or Decimal("0.00"),
            "profit": (commission_row["total"] or Decimal("0.00")) - (expense_row["total"] or Decimal("0.00")),
        })
    winner = sorted(results, key=lambda row: (row["profit"], row["name"].casefold()), reverse=True)[0]

    catalog_product = None
    if winner["url"]:
        catalog_product = Produto.objects.filter(owner=user, url_produto=winner["url"]).first()
    winner["image_url"] = catalog_product.imagem_url if catalog_product and catalog_product.imagem_url else ""
    winner["current_price"] = catalog_product.preco_atual if catalog_product else None
    winner["conversion_rate"] = None
    return {
        "status": "available",
        "product": winner,
        "reason": "Ranking restrito a produtos ROI com comissão aprovada e despesas diretamente vinculadas. A imagem/preço só vêm do catálogo quando a URL é idêntica; conversão por visitante não está disponível.",
        "conversion_status": "insufficient_data",
        "conversion_reason": "Não existem eventos de visitantes e conversões individuais no modelo atual.",
    }


def _build_financial_thermometer(snapshot, profile, filters):
    roi = snapshot["domains"]["roi"]
    start, end = filters["start_date"], filters["end_date"]
    same_month = bool(start and end and start.year == end.year and start.month == end.month)
    if not same_month:
        return {"status": "insufficient_data", "reason": "A meta cadastrada é mensal. Selecione um intervalo dentro de um único mês para compará-la corretamente."}
    if roi.get("niche_scope_incomplete"):
        return {"status": "insufficient_data", "reason": roi.get("scope_limitation") or "O recorte por nicho possui registros sem produto vinculado."}
    if not roi["approved_count"] and not roi["expense_count"]:
        return {"status": "no_data", "reason": "Não há comissões aprovadas e despesas no intervalo selecionado."}
    if not roi["approved_count"] or not roi["expense_count"]:
        return {"status": "insufficient_data", "reason": "O termômetro exige comissões aprovadas e despesas registradas no ROI Manager."}

    returned = Decimal(roi["approved"] or 0)
    cost = Decimal(roi["investment"] or 0)
    profit = returned - cost
    goal = profile.meta_retorno_mensal
    if returned < cost:
        tone = "red"
        label = "Abaixo do capital investido"
    elif goal is not None and goal > 0 and returned >= goal:
        tone = "green"
        label = "Meta mensal de retorno alcançada"
    else:
        tone = "yellow"
        label = "Operação gerando resultado positivo" if profit > 0 else "Capital recuperado"

    scale = max(returned, cost, goal or Decimal("0.00"), Decimal("1.00"))
    return {
        "status": "available",
        "tone": tone,
        "label": label,
        "returned": returned,
        "cost": cost,
        "profit": profit,
        "goal": goal,
        "goal_configured": bool(goal is not None and goal > 0),
        "investment_goal": profile.meta_investimento_mensal,
        "value_percent": min(Decimal("100"), returned / scale * Decimal("100")),
        "cost_percent": min(Decimal("100"), cost / scale * Decimal("100")),
        "goal_percent": min(Decimal("100"), goal / scale * Decimal("100")) if goal is not None and goal > 0 else None,
        "scale": scale,
        "reason": "Retorno = comissões aprovadas no ROI Manager; custo = despesas no mesmo período; resultado = retorno − custo. Não é lucro líquido consolidado (DEC-02 pendente).",
    }


def build_panorama_context(user, params, profile):
    """Monta a visão panorâmica com escopos aplicáveis e limitações explícitas."""
    import json
    from .analytics import build_metrics_snapshot

    filters = parse_dashboard_filters(params, user)
    snapshot = build_metrics_snapshot(
        user,
        start_date=filters["start_date"],
        end_date=filters["end_date"],
        platform_label=filters["platform"],
        niche=filters["niche"],
        include_cpa_details=False,
        cpa_default_last_30_days=False,
    )
    catalog = _build_catalog_summary(user, filters)
    sales_clicks = _build_sales_clicks_chart(user, filters)
    best_product = _build_best_profitable_product(user, filters)
    thermometer = _build_financial_thermometer(snapshot, profile, filters)

    return {
        "dashboard_filters": filters,
        "dashboard_period_label": (
            "Todo o histórico" if filters["all_time"] else
            f"{filters['start_date'].strftime('%d/%m/%Y') if filters['start_date'] else 'Início'} a {filters['end_date'].strftime('%d/%m/%Y') if filters['end_date'] else 'hoje'}"
        ),
        "products": catalog["products_count"],
        "produtos": catalog["products_count"],  # alias legado utilizado pelo template Home
        "links": catalog["active_links_count"],
        "ofertas": catalog["offers_count"],
        "enviadas": catalog["offers_sent_count"],
        "categorias_chart": _script_json(catalog["categories_chart"]),
        "marketplaces_chart": _script_json(catalog["marketplaces_chart"]),
        "sales_clicks_chart": _script_json(sales_clicks["data"]),
        "sales_clicks": sales_clicks,
        "best_profitable_product": best_product,
        "financial_thermometer": thermometer,
        "metrics_snapshot": snapshot,
        "ltv_metrics": snapshot["domains"]["ltv"],
        "cpa_metrics": snapshot["domains"]["cpa"],
        "roi_metrics": snapshot["domains"]["roi"],
        "active_filter_labels": [x for x in (filters["platform"], filters["niche"]) if x],
    }
