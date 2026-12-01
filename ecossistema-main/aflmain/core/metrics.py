"""Fórmulas comuns e estados de disponibilidade das métricas Scallora.

Este módulo é deliberadamente independente de modelos Django. As integrações
por domínio fornecem os valores observados; este módulo calcula somente
fórmulas cujos numeradores e denominadores foram informados explicitamente.
"""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

MONEY_QUANTUM = Decimal("0.01")
PERCENT_QUANTUM = Decimal("0.01")
ZERO = Decimal("0")


def as_decimal(value):
    if value is None:
        return None
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"Valor numérico inválido: {value!r}")


def quantize_decimal(value, *, places=2):
    """Padroniza casas decimais usando ROUND_HALF_UP."""
    value = as_decimal(value)
    if value is None:
        return None
    quantum = Decimal("1").scaleb(-int(places))
    return value.quantize(quantum, rounding=ROUND_HALF_UP)


def safe_ratio(numerator, denominator, *, multiplier=Decimal("1"), places=2):
    """Calcula uma razão arredondada; retorna None para dados ausentes/zero."""
    numerator = as_decimal(numerator)
    denominator = as_decimal(denominator)
    if numerator is None or denominator is None or denominator == ZERO:
        return None
    return quantize_decimal((numerator * as_decimal(multiplier)) / denominator, places=places)


def percentage(numerator, denominator):
    return safe_ratio(numerator, denominator, multiplier=Decimal("100"), places=2)


def roi_percentage(net_profit, investment):
    """ROI = lucro líquido / investimento × 100, sem inferir componentes."""
    return percentage(net_profit, investment)


def metric_result(
    key,
    label,
    value=None,
    *,
    status="available",
    formula="",
    source="",
    unit="number",
    currency=None,
    explanation="",
    limitation="",
):
    if status == "available" and value is None:
        status = "insufficient_data"
    return {
        "key": key,
        "label": label,
        "value": value,
        "status": status,
        "formula": formula,
        "source": source,
        "unit": unit,
        "currency": currency,
        "explanation": explanation,
        "limitation": limitation,
    }


def unavailable_metric(key, label, *, formula="", source="", limitation=""):
    return metric_result(
        key,
        label,
        None,
        status="insufficient_data",
        formula=formula,
        source=source,
        limitation=limitation,
    )


METRIC_DEFINITIONS = {
    "checkout_rate": {
        "label": "Taxa de checkout",
        "formula": "checkouts / cliques × 100",
        "unit": "percent",
        "source": "eventos de checkout e cliques com identidade compatível",
    },
    "visitor_conversion_rate": {
        "label": "Taxa de conversão por visitante",
        "formula": "conversões / visitantes × 100",
        "unit": "percent",
        "source": "eventos individuais de visitante e conversão",
    },
    "roi": {
        "label": "ROI",
        "formula": "lucro líquido / investimento × 100",
        "unit": "percent",
        "source": "financeiro.Commission aprovada e financeiro.Expense",
    },
    "cpc": {
        "label": "CPC",
        "formula": "gasto / cliques",
        "unit": "currency",
        "source": "cpa.PerformanceRecord",
    },
    "cpa": {
        "label": "CPA",
        "formula": "gasto / conversões registradas",
        "unit": "currency",
        "source": "cpa.PerformanceRecord",
    },
    "ctr": {
        "label": "CTR",
        "formula": "cliques / impressões × 100",
        "unit": "percent",
        "source": "cpa.PerformanceRecord",
    },
    "ltv": {
        "label": "LTV médio atribuído",
        "formula": "comissões aprovadas atribuídas / aquisições",
        "unit": "currency",
        "source": "ltv.Acquisition e ltv.Commission",
    },
    "total_clicks": {
        "label": "Cliques totais",
        "formula": "soma dos cliques registrados",
        "unit": "count",
        "source": "cpa.PerformanceRecord",
    },
    "total_conversions": {
        "label": "Conversões registradas",
        "formula": "soma das conversões registradas",
        "unit": "count",
        "source": "cpa.PerformanceRecord",
    },
    "ad_spend": {
        "label": "Gasto de anúncios",
        "formula": "soma do gasto de anúncios registrado",
        "unit": "currency",
        "source": "cpa.PerformanceRecord",
    },
    "investment": {
        "label": "Investimento registrado",
        "formula": "soma das despesas registradas no ROI Manager",
        "unit": "currency",
        "source": "financeiro.Expense",
    },
    "click_to_conversion_rate": {
        "label": "Conversões por clique",
        "formula": "conversões registradas / cliques × 100",
        "unit": "percent",
        "source": "cpa.PerformanceRecord (indicador auxiliar; não é conversão por visitante)",
    },
    "net_profit_roi": {
        "label": "Resultado líquido operacional (ROI Manager)",
        "formula": "comissões aprovadas − despesas registradas",
        "unit": "currency",
        "source": "financeiro.Commission aprovada e financeiro.Expense",
    },
    "sales_count": {
        "label": "Vendas identificadas",
        "formula": "contagem de pedidos ou transações com chave homogênea",
        "unit": "count",
        "source": "financeiro.Commission.order_id ou transaction_id",
    },
    "active_affiliate_links": {
        "label": "Links afiliados ativos",
        "formula": "count(Afiliado.status=OK e URL não vazia)",
        "unit": "count",
        "source": "core.Afiliado + core.Produto",
    },
    "gross_revenue": {
        "label": "Faturamento bruto informado",
        "formula": "soma de sale_value em comissões aprovadas identificadas",
        "unit": "currency",
        "source": "financeiro.Commission.sale_value",
    },
    "average_ticket": {
        "label": "Ticket médio informado",
        "formula": "faturamento bruto informado / vendas identificadas",
        "unit": "currency",
        "source": "financeiro.Commission.sale_value + order_id/transaction_id",
    },
    "refund_rate": {
        "label": "Taxa de reembolso",
        "formula": "não definida na fonte de requisitos",
        "unit": "percent",
        "source": "status de comissões, sem fórmula aprovada",
    },
    "products_sold": {
        "label": "Quantidade de produtos vendidos",
        "formula": "não calculável com os campos atuais",
        "unit": "count",
        "source": "quantidade de itens por pedido/transação (campo ausente)",
    },
    "net_profit": {
        "label": "Lucro líquido consolidado",
        "formula": "pendente de definição DEC-02",
        "unit": "currency",
        "source": "composição financeira global pendente de aprovação",
    },
}


# Catálogo de apresentação da RF013. Os valores permanecem sob responsabilidade
# de core.analytics.build_metrics_snapshot; este catálogo só define nomes e ajuda.
ADVANCED_METRIC_CATALOG = (
    {
        "key": "roi", "metric_key": "roi",
        "label": "ROI", "full_name": "Retorno sobre investimentos",
        "help": "Mostra o retorno em relação ao investimento registrado. Nesta tela, o cálculo está restrito ao ROI Manager e não representa lucro líquido consolidado.",
        "formula_help": "A especificação descreve lucro líquido dividido pelo investimento, multiplicado por 100. O valor disponível usa o resultado operacional do ROI Manager, conforme a limitação DEC-02.",
    },
    {
        "key": "checkout_rate", "metric_key": "checkout_rate",
        "label": "Taxa de checkout", "full_name": "Taxa de checkout",
        "help": "Percentual de cliques que chegaram a um evento de checkout. Não há evento de checkout individual registrado na base atual.",
        "formula_help": "Checkouts ÷ cliques × 100. Fórmula transcrita da regra de negócio sem ID na planilha original.",
    },
    {
        "key": "visitor_conversion_rate", "metric_key": "visitor_conversion_rate",
        "label": "Taxa de conversão", "full_name": "Taxa de conversão por visitante",
        "help": "Percentual de visitantes que converteram. Cliques agregados não são visitantes individuais e não podem substituir esse denominador.",
        "formula_help": "Conversões ÷ visitantes × 100. Fórmula transcrita da regra de negócio sem ID na planilha original.",
    },
    {
        "key": "investment", "metric_key": "investment",
        "label": "Valor investido", "full_name": "Investimento registrado no ROI Manager",
        "help": "Soma as despesas registradas no ROI Manager no período. O gasto de anúncios do CPA é mantido separado e não é somado automaticamente.",
        "formula_help": "Soma das despesas do ROI Manager que pertencem ao escopo do filtro.",
    },
    {
        "key": "products_sold", "metric_key": "products_sold",
        "label": "Quantidade de produtos vendidos", "full_name": "Quantidade de produtos vendidos",
        "help": "Conta unidades vendidas. A base atual não possui uma quantidade homogênea de itens por pedido; quantidade de pedidos ou comissões não será tratada como quantidade de produtos.",
        "formula_help": "Não há fórmula calculável com os campos atuais. A métrica permanece indisponível até existir quantidade de itens confiável.",
    },
    {
        "key": "net_profit", "metric_key": "net_profit",
        "label": "Lucro líquido", "full_name": "Lucro líquido consolidado",
        "help": "Resultado final depois de definir todas as receitas, despesas, comissões, reembolsos e atribuições. A composição consolidada ainda depende da decisão DEC-02.",
        "formula_help": "Fórmula global não aprovada. O resultado operacional do ROI Manager é mostrado separadamente e não substitui este indicador.",
    },
    {
        "key": "gross_revenue", "metric_key": "gross_revenue",
        "label": "Faturamento bruto", "full_name": "Faturamento bruto informado em vendas identificadas",
        "help": "Soma os valores de venda informados em comissões aprovadas com pedido ou transação identificável. Não é uma captura universal do faturamento de todos os marketplaces.",
        "formula_help": "Soma de sale_value em comissões aprovadas identificadas, respeitando a cobertura do período e dos filtros.",
    },
    {
        "key": "active_affiliate_links", "metric_key": "active_affiliate_links",
        "label": "Quantidade de links ativos", "full_name": "Links afiliados ativos",
        "help": "Conta links do catálogo com status OK e URL preenchida. Isso não significa que o link recebeu cliques ou gerou vendas.",
        "formula_help": "Contagem de Afiliado.status = OK com URL não vazia.",
    },
    {
        "key": "cpc", "metric_key": "cpc",
        "label": "CPC", "full_name": "Custo por clique",
        "help": "Indica quanto foi gasto em anúncios para cada clique registrado nos dados de desempenho do CPA.",
        "formula_help": "Gasto de anúncios ÷ cliques registrados.",
    },
    {
        "key": "cpa", "metric_key": "cpa",
        "label": "CPA", "full_name": "Custo por aquisição (conversão registrada)",
        "help": "Indica o gasto médio por conversão reportada. O significado da conversão depende do objetivo configurado na campanha e não equivale necessariamente a uma venda aprovada.",
        "formula_help": "Gasto de anúncios ÷ conversões registradas.",
    },
    {
        "key": "total_clicks", "metric_key": "total_clicks",
        "label": "Cliques totais", "full_name": "Cliques totais registrados",
        "help": "Soma os cliques informados pelos registros agregados do CPA. Não representa pessoas únicas ou visitantes individuais.",
        "formula_help": "Soma dos cliques registrados no CPA dentro do período e do escopo aplicável.",
    },
    {
        "key": "refund_rate", "metric_key": "refund_rate",
        "label": "Taxa de reembolso", "full_name": "Taxa de reembolso",
        "help": "Indicaria a proporção de vendas ou valores reembolsados. A fonte não define se a taxa deve ser calculada por quantidade ou por valor.",
        "formula_help": "Fórmula pendente de definição; não calcular até a decisão de negócio ser aprovada.",
    },
)
