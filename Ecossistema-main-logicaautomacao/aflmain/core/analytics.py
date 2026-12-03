"""Fachada de métricas reutilizável por Home, Avançado, relatórios e alertas.

Os domínios CPA, ROI e LTV são calculados separadamente. Não há soma ou
atribuição cruzada entre gasto de anúncio, despesas, vendas e comissões.
"""
from django.db.models import Count, Q, Sum

from .metrics import (
    METRIC_DEFINITIONS,
    metric_result,
    percentage,
    safe_ratio,
    unavailable_metric,
)


def _ratio_status(*, source_count, denominator, value, source_complete=True):
    """Distingue ausência de origem, dado incompleto e denominador zero."""
    if not source_count:
        return "no_data"
    if not source_complete:
        return "insufficient_data"
    if denominator is None:
        return "insufficient_data"
    if denominator == 0:
        return "undefined"
    return "available" if value is not None else "insufficient_data"


def _sales_metrics(user, *, start=None, end=None, marketplace=None, marketplace_name=None, campaign=None, product=None, niche=None):
    """Usa sale_value somente quando toda comissão aprovada tem ID de venda.

    Commission não é uma entidade Sale universal. Esta métrica permanece no
    domínio ROI e só é liberada quando todas as linhas aprovadas possuem um
    identificador estável (pedido/transação) e sale_value preenchido.
    """
    from financeiro.models import Commission

    approved = Commission.objects.filter(user=user, status="approved")
    if start:
        approved = approved.filter(commission_date__gte=start)
    if end:
        approved = approved.filter(commission_date__lte=end)
    if marketplace:
        approved = approved.filter(marketplace_id=marketplace)
    if marketplace_name:
        approved = approved.filter(marketplace__name__iexact=marketplace_name)
    if campaign:
        approved = approved.filter(campaign_id=campaign)
    if product:
        approved = approved.filter(product_id=product)
    niche_scope_incomplete = bool(niche and approved.filter(product__isnull=True).exists())
    if niche:
        approved = approved.filter(product__category__iexact=niche)
    if niche_scope_incomplete:
        limitation = "Há comissões aprovadas sem produto vinculado; não é possível determinar se pertencem ao nicho selecionado."
        return (
            metric_result("gross_revenue", "Faturamento bruto informado", None, status="insufficient_data", formula=METRIC_DEFINITIONS["gross_revenue"]["formula"], source="financeiro.Commission.sale_value", unit="currency", currency="BRL", limitation=limitation),
            metric_result("average_ticket", "Ticket médio informado", None, status="insufficient_data", formula=METRIC_DEFINITIONS["average_ticket"]["formula"], source="financeiro.Commission", unit="currency", currency="BRL", limitation=limitation),
            metric_result("sales_count", "Vendas identificadas", None, status="insufficient_data", formula="contagem de linhas com pedido/transação identificável", source="financeiro.Commission", unit="count", limitation=limitation),
        )
    coverage = approved.aggregate(
        total_rows=Count("id"),
        order_id_rows=Count("id", filter=~Q(order_id="")),
        transaction_id_rows=Count("id", filter=~Q(transaction_id="")),
        valued_rows=Count("id", filter=Q(sale_value__isnull=False)),
        gross_total=Sum("sale_value"),
    )
    total_rows = coverage["total_rows"] or 0
    if not total_rows:
        return (
            metric_result("gross_revenue", "Faturamento bruto informado", None, status="no_data", formula=METRIC_DEFINITIONS["gross_revenue"]["formula"], source="financeiro.Commission.sale_value", unit="currency", currency="BRL"),
            metric_result("average_ticket", "Ticket médio informado", None, status="no_data", formula=METRIC_DEFINITIONS["average_ticket"]["formula"], source="financeiro.Commission", unit="currency", currency="BRL"),
            metric_result("sales_count", "Vendas identificadas", None, status="no_data", formula="contagem de linhas com pedido/transação identificável", source="financeiro.Commission", unit="count"),
        )

    # Os identificadores order_id e transaction_id não são intercambiáveis.
    # Só aceitamos uma chave homogênea no lote para evitar duplicidade entre esquemas.
    if coverage["order_id_rows"] == total_rows:
        identity_field = "order_id"
    elif coverage["transaction_id_rows"] == total_rows:
        identity_field = "transaction_id"
    else:
        identity_field = None
    identified_count = total_rows if identity_field else 0
    valued_count = coverage["valued_rows"] or 0
    is_complete = identity_field is not None and valued_count == total_rows
    if not is_complete:
        reason = (
            "Cobertura incompleta ou identificadores heterogêneos: todos os registros aprovados precisam usar "
            "a mesma chave estável (order_id ou transaction_id) e possuir sale_value."
        )
        status = "insufficient_data"
        gross = None
        average = None
        count_value = None
    else:
        status = "available"
        gross = coverage["gross_total"]
        count_value = identified_count
        average = safe_ratio(gross, count_value) if count_value else None
        reason = f"Calculado apenas com comissões aprovadas identificadas por {identity_field} e com sale_value; não combina esquemas de ID."

    return (
        metric_result("gross_revenue", "Faturamento bruto informado", gross, status=status, formula=METRIC_DEFINITIONS["gross_revenue"]["formula"], source="financeiro.Commission.sale_value", unit="currency", currency="BRL", limitation=reason),
        metric_result("average_ticket", "Ticket médio informado", average, status=status, formula=METRIC_DEFINITIONS["average_ticket"]["formula"], source="financeiro.Commission.sale_value + order_id/transaction_id", unit="currency", currency="BRL", limitation=reason),
        metric_result("sales_count", "Vendas identificadas", count_value, status=status, formula="contagem de linhas com pedido/transação identificável", source="financeiro.Commission", unit="count", limitation=reason),
    )


def build_metrics_snapshot(
    user, *, start_date=None, end_date=None, platform_label=None, niche=None,
    cpa_start_date=None, cpa_end_date=None, ad_platform_id=None, ad_platform_name=None, ad_channel_id=None,
    roi_start=None, roi_end=None, roi_marketplace_id=None, roi_marketplace_name=None, roi_campaign_id=None, roi_product_id=None, roi_niche=None,
    ltv_start=None, ltv_end=None, ltv_marketplace_id=None, ltv_marketplace_name=None, ltv_product_id=None, ltv_campaign_id=None, ltv_channel_id=None, ltv_niche=None,
    include_cpa_details=False, cpa_default_last_30_days=True,
):
    """Retorna métricas e painéis por domínio, sem criar uma fonte financeira falsa.

    Quando informado, start_date/end_date/platform_label/niche representam os
    filtros globais da Visão Panorâmica. Cada domínio aplica apenas dimensões
    que existem em seu próprio modelo; CPA não possui nicho e fica indisponível
    nesse recorte em vez de exibir valores não filtrados. Chamadas antigas
    continuam compatíveis por meio dos argumentos específicos de domínio.
    """
    from core.models import Afiliado
    from cpa.analytics import build_dashboard_data
    from financeiro.services.indicadores import dashboard_metrics as roi_dashboard_metrics
    from ltv.analytics.metrics import dashboard_metrics as ltv_dashboard_metrics

    cpa_start_date = cpa_start_date if cpa_start_date is not None else start_date
    cpa_end_date = cpa_end_date if cpa_end_date is not None else end_date
    ad_platform_name = ad_platform_name or platform_label
    roi_start = roi_start if roi_start is not None else start_date
    roi_end = roi_end if roi_end is not None else end_date
    roi_marketplace_name = roi_marketplace_name or platform_label
    roi_niche = roi_niche or niche
    ltv_start = ltv_start if ltv_start is not None else start_date
    ltv_end = ltv_end if ltv_end is not None else end_date
    ltv_marketplace_name = ltv_marketplace_name or platform_label
    ltv_niche = ltv_niche or niche

    cpa_niche_unavailable = bool(niche)
    if cpa_niche_unavailable:
        cpa_data = {
            "start_date": cpa_start_date, "end_date": cpa_end_date,
            "totals": {"spend": None, "clicks": None, "conversions": None, "impressions": None,
                       "record_count": 0, "impressions_records": 0, "cpc": None, "cpa": None,
                       "conversion_rate": None, "click_to_conversion_rate": None, "ctr": None},
            "daily": [], "campaigns": [], "record_count": 0,
            "scope_status": "insufficient_data",
            "scope_limitation": "PerformanceRecord/CPA não possui dimensão de nicho; valores não filtrados foram omitidos.",
        }
    else:
        cpa_data = build_dashboard_data(
            user, start_date=cpa_start_date, end_date=cpa_end_date,
            include_details=include_cpa_details, platform_id=ad_platform_id,
            platform_name=ad_platform_name, channel_id=ad_channel_id,
            default_last_30_days=cpa_default_last_30_days,
        )
    roi_data = roi_dashboard_metrics(
        user, roi_start, roi_end, roi_marketplace_id, roi_campaign_id, roi_product_id,
        niche=roi_niche, marketplace_name=roi_marketplace_name,
    )
    ltv_data = ltv_dashboard_metrics(
        user, marketplace=ltv_marketplace_id, product=ltv_product_id,
        campaign=ltv_campaign_id, channel=ltv_channel_id, niche=ltv_niche,
        marketplace_name=ltv_marketplace_name, start_date=ltv_start, end_date=ltv_end,
    )
    roi_niche_scope_incomplete = bool(roi_data.get("niche_scope_incomplete"))
    ltv_niche_scope_incomplete = bool(ltv_data.get("niche_scope_incomplete"))

    cpa_totals = cpa_data["totals"]
    has_cpa = bool(cpa_totals.get("record_count", 0))
    cpc = cpa_totals.get("cpc")
    cpa = cpa_totals.get("cpa")
    clicks = cpa_totals.get("clicks", 0)
    conversions = cpa_totals.get("conversions", 0)
    impressions = cpa_totals.get("impressions")
    impressions_records = cpa_totals.get("impressions_records", 0)
    record_count = cpa_totals.get("record_count", 0)
    cpa_unsupported_reason = cpa_data.get("scope_limitation", "")

    roi_has_any_rows = bool(roi_data["approved_count"] or roi_data["expense_count"] or roi_data["pending_count"])
    roi_has_complete_inputs = bool(roi_data["approved_count"] and roi_data["expense_count"])
    metrics = {
        "checkout_rate": unavailable_metric(
            "checkout_rate", "Taxa de checkout",
            formula=METRIC_DEFINITIONS["checkout_rate"]["formula"],
            source="eventos de checkout e cliques",
            limitation="Não existe evento/modelo transversal de checkout na base auditada.",
        ),
        "visitor_conversion_rate": unavailable_metric(
            "visitor_conversion_rate", "Taxa de conversão por visitante",
            formula=METRIC_DEFINITIONS["visitor_conversion_rate"]["formula"],
            source="eventos individuais de visitante e conversão",
            limitation="CPA armazena conversões agregadas e cliques; clique não será tratado como visitante.",
        ),
        "cpc": metric_result(
            "cpc", "CPC", cpc,
            status="insufficient_data" if cpa_niche_unavailable else _ratio_status(source_count=record_count, denominator=clicks, value=cpc),
            limitation=cpa_unsupported_reason,
            formula="gasto / cliques", source="cpa.PerformanceRecord",
            unit="currency", currency="BRL", explanation="Gasto de anúncios dividido pelos cliques registrados.",
        ),
        "cpa": metric_result(
            "cpa", "CPA", cpa,
            status="insufficient_data" if cpa_niche_unavailable else _ratio_status(source_count=record_count, denominator=conversions, value=cpa),
            limitation=cpa_unsupported_reason,
            formula="gasto / conversões registradas", source="cpa.PerformanceRecord",
            unit="currency", currency="BRL", explanation="Custo por conversão registrada no módulo CPA; o tipo depende do objetivo da campanha.",
        ),
        "total_clicks": metric_result(
            "total_clicks", "Cliques totais", clicks if has_cpa and not cpa_niche_unavailable else None,
            status="insufficient_data" if cpa_niche_unavailable else "available" if has_cpa else "no_data",
            formula=METRIC_DEFINITIONS["total_clicks"]["formula"],
            source="cpa.PerformanceRecord", unit="count", limitation=cpa_unsupported_reason,
            explanation="Soma dos cliques no recorte atualmente aplicado ao CPA.",
        ),
        "total_conversions": metric_result(
            "total_conversions", "Conversões registradas", conversions if has_cpa and not cpa_niche_unavailable else None,
            status="insufficient_data" if cpa_niche_unavailable else "available" if has_cpa else "no_data",
            formula=METRIC_DEFINITIONS["total_conversions"]["formula"],
            source="cpa.PerformanceRecord", unit="count", limitation=cpa_unsupported_reason,
            explanation="Soma das conversões reportadas pelas campanhas no recorte CPA; não significa venda ou comissão confirmada.",
        ),
        "ad_spend": metric_result(
            "ad_spend", "Gasto de anúncios", cpa_totals.get("spend") if has_cpa and not cpa_niche_unavailable else None,
            status="insufficient_data" if cpa_niche_unavailable else "available" if has_cpa else "no_data",
            formula=METRIC_DEFINITIONS["ad_spend"]["formula"],
            source="cpa.PerformanceRecord", unit="currency", currency="BRL",
            explanation="Gasto informado no CPA. Não é combinado automaticamente com despesas do ROI Manager.", limitation=cpa_unsupported_reason,
        ),
        "investment": metric_result(
            "investment", "Investimento registrado", roi_data["investment"] if roi_data["expense_count"] and not roi_niche_scope_incomplete else None,
            status="insufficient_data" if roi_niche_scope_incomplete else "available" if roi_data["expense_count"] else "no_data",
            formula=METRIC_DEFINITIONS["investment"]["formula"],
            source="financeiro.Expense", unit="currency", currency="BRL",
            explanation="Soma apenas despesas lançadas no ROI Manager; gasto de anúncio do CPA não é somado automaticamente.",
            limitation=roi_data.get("scope_limitation") or "Sem despesas registradas, ausência de lançamento não é interpretada como investimento comprovadamente zero.",
        ),
        "ctr": metric_result(
            "ctr", "CTR", percentage(clicks, impressions) if impressions is not None and record_count and impressions_records == record_count else None,
            status="insufficient_data" if cpa_niche_unavailable else _ratio_status(
                source_count=record_count,
                denominator=impressions,
                value=percentage(clicks, impressions) if impressions is not None else None,
                source_complete=bool(record_count and impressions_records == record_count),
            ),
            formula="cliques / impressões × 100", source="cpa.PerformanceRecord",
            unit="percent", explanation="Cliques divididos por impressões.",
            limitation=cpa_unsupported_reason or "Exige impressões preenchidas em todos os registros do período; não trata ausência como zero.",
        ),
        "click_to_conversion_rate": metric_result(
            "click_to_conversion_rate", "Conversões por clique", percentage(conversions, clicks),
            status="insufficient_data" if cpa_niche_unavailable else _ratio_status(source_count=record_count, denominator=clicks, value=percentage(conversions, clicks)),
            formula="conversões registradas / cliques × 100", source="cpa.PerformanceRecord",
            unit="percent", explanation="Indicador auxiliar do CPA; não substitui a taxa de conversão por visitante exigida na especificação.", limitation=cpa_unsupported_reason,
        ),
        "roi": metric_result(
            "roi", "ROI (ROI Manager; escopo restrito)", roi_data["roi"],
            status=(
                "insufficient_data" if roi_niche_scope_incomplete else
                "no_data" if not roi_has_any_rows else
                "insufficient_data" if not roi_has_complete_inputs else
                "available" if roi_data["roi"] is not None else "undefined"
            ),
            formula="lucro operacional do ROI Manager / investimento × 100",
            source="financeiro.Commission aprovada e financeiro.Expense",
            unit="percent", explanation="Mantém a regra já usada no ROI Manager: comissões aprovadas menos despesas, dividido pelo investimento.",
            limitation=roi_data.get("scope_limitation") or "Não é ROI consolidado de todos os módulos. A composição global do lucro líquido depende da DEC-02.",
        ),
        "net_profit_roi": metric_result(
            "net_profit_roi", "Resultado operacional (ROI Manager)", roi_data["profit"] if roi_has_complete_inputs and not roi_niche_scope_incomplete else None,
            status=("insufficient_data" if roi_niche_scope_incomplete else "no_data" if not roi_has_any_rows else "available" if roi_has_complete_inputs else "insufficient_data"), formula="comissões aprovadas − despesas registradas",
            source="financeiro.Commission aprovada e financeiro.Expense", unit="currency", currency="BRL",
            explanation="Resultado restrito aos registros do ROI Manager; comissões pendentes não entram.",
            limitation=roi_data.get("scope_limitation") or "Exige ao menos um lançamento de comissão aprovada e uma despesa no recorte. Não representa lucro líquido consolidado da Scallora; DEC-02 ainda exige aprovação do produto/financeiro.",
        ),
        "ltv": metric_result(
            "ltv", "LTV médio atribuído", ltv_data["average_ltv"] if ltv_data["acquisition_count"] and ltv_data["attributed_count"] else None,
            status=("insufficient_data" if ltv_niche_scope_incomplete else "no_data" if not ltv_data["acquisition_count"] else "available" if ltv_data["attributed_count"] else "insufficient_data"),
            formula="comissões aprovadas atribuídas / aquisições cadastradas",
            source="ltv.Acquisition e ltv.Commission", unit="currency", currency="BRL",
            explanation="Mantém a fórmula do módulo LTV e considera somente comissões aprovadas atribuídas no numerador.",
            limitation=ltv_data.get("scope_limitation") or "Aquisições sem comissão aprovada atribuída não são convertidas em LTV zero; o resultado fica insuficiente até haver dado de comissão.",
        ),
        "refund_rate": unavailable_metric(
            "refund_rate", "Taxa de reembolso",
            formula="não definida na planilha de requisitos", source="status das comissões",
            limitation="A planilha pede a métrica, mas não determina taxa por quantidade ou por valor; não escolher uma fórmula sem DEC-02.",
        ),
    }
    # RF013 exige quantidade de unidades e lucro líquido. Os modelos atuais não
    # sustentam esses totais: pedidos identificados não são unidades, e DEC-02
    # ainda não aprovou a composição do lucro líquido global.
    metrics["products_sold"] = unavailable_metric(
        "products_sold", "Quantidade de produtos vendidos",
        formula="não calculável com os campos atuais",
        source="ausência de quantidade de itens por pedido/transação",
        limitation="A base não registra quantidade homogênea de unidades por venda; vendas identificadas não serão tratadas como produtos vendidos.",
    )
    metrics["net_profit"] = unavailable_metric(
        "net_profit", "Lucro líquido consolidado",
        formula="pendente de definição DEC-02",
        source="comissões, despesas, taxas, reembolsos e atribuição entre domínios",
        limitation="A composição global de receitas, despesas, comissões, reembolsos e atribuição ainda não foi aprovada. O resultado operacional do ROI Manager fica separado.",
    )

    gross_revenue, average_ticket, sales_count = _sales_metrics(
        user, start=roi_start, end=roi_end, marketplace=roi_marketplace_id,
        marketplace_name=roi_marketplace_name, campaign=roi_campaign_id, product=roi_product_id, niche=roi_niche,
    )
    metrics["gross_revenue"] = gross_revenue
    metrics["average_ticket"] = average_ticket
    metrics["sales_count"] = sales_count

    active_links_qs = Afiliado.objects.filter(
        produto__owner=user, status="OK", link_afiliado__isnull=False
    ).exclude(link_afiliado="")
    if platform_label:
        active_links_qs = active_links_qs.filter(produto__marketplace__iexact=platform_label)
    if niche:
        active_links_qs = active_links_qs.filter(produto__categoria__iexact=niche)
    if start_date:
        active_links_qs = active_links_qs.filter(data_criacao__date__gte=start_date)
    if end_date:
        active_links_qs = active_links_qs.filter(data_criacao__date__lte=end_date)
    active_links = active_links_qs.count()
    metrics["active_affiliate_links"] = metric_result(
        "active_affiliate_links", "Links afiliados ativos", active_links,
        status="available", formula="contagem de Afiliado.status=OK com URL não vazia",
        source="core.Afiliado + core.Produto", unit="count",
        explanation="Contagem do catálogo local; não prova cliques ou vendas.",
    )

    return {
        "domains": {"cpa": cpa_data, "roi": roi_data, "ltv": ltv_data},
        "metrics": metrics,
        "definitions": METRIC_DEFINITIONS,
        "scopes": {
            "global": {"start": start_date, "end": end_date, "platform_label": platform_label, "niche": niche},
            "cpa": {"start": cpa_data["start_date"], "end": cpa_data["end_date"], "platform_id": ad_platform_id, "platform_name": ad_platform_name, "channel_id": ad_channel_id, "niche_applied": not cpa_niche_unavailable, "limitation": cpa_unsupported_reason},
            "roi": {"start": roi_start, "end": roi_end, "marketplace_id": roi_marketplace_id, "marketplace_name": roi_marketplace_name, "campaign_id": roi_campaign_id, "product_id": roi_product_id, "niche": roi_niche},
            "ltv": {"start": ltv_start, "end": ltv_end, "marketplace_id": ltv_marketplace_id, "marketplace_name": ltv_marketplace_name, "product_id": ltv_product_id, "campaign_id": ltv_campaign_id, "channel_id": ltv_channel_id, "niche": ltv_niche, "date_semantics": "coorte pela data de aquisição; comissões atribuídas no período"},
        },
    }


def build_advanced_metrics_catalog(snapshot):
    """Combina metadados da RF013 com valores/status da fachada central.

    A função não recalcula métricas nem inventa valores: apenas projeta, em
    ordem estável, os resultados já produzidos por build_metrics_snapshot.
    """
    from .metrics import ADVANCED_METRIC_CATALOG

    results = (snapshot or {}).get("metrics", {})
    status_labels = {
        "available": "Disponível",
        "no_data": "Sem dados no período",
        "undefined": "Não calculável (denominador zero)",
        "insufficient_data": "Dados insuficientes",
    }
    catalog = []
    for definition in ADVANCED_METRIC_CATALOG:
        result = results.get(definition["metric_key"], {})
        status = result.get("status", "insufficient_data")
        item = dict(definition)
        item.update({
            "value": result.get("value"),
            "status": status,
            "status_label": status_labels.get(status, "Dados insuficientes"),
            "unit": result.get("unit", "number"),
            "currency": result.get("currency"),
            "source": result.get("source", ""),
            "formula": result.get("formula", ""),
            "explanation": result.get("explanation", ""),
            "limitation": result.get("limitation", ""),
        })
        catalog.append(item)
    return catalog
