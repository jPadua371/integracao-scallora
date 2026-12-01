from datetime import timedelta
from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone
from django.db.models import Count

from core.metrics import percentage, safe_ratio
from .models import PerformanceRecord

ZERO = Decimal("0.00")


def aggregate_metrics(records):
    totals = records.aggregate(
        spend=Sum("spend"),
        clicks=Sum("clicks"),
        conversions=Sum("conversions"),
        impressions_total=Sum("impressions"),
        record_count=Count("id"),
        impressions_records=Count("impressions"),
    )
    spend = totals["spend"] or ZERO
    clicks = totals["clicks"] or 0
    conversions = totals["conversions"] or 0
    impressions = totals["impressions_total"] or 0
    return {
        "spend": spend,
        "clicks": clicks,
        "conversions": conversions,
        "impressions": impressions,
        "record_count": totals["record_count"] or 0,
        "impressions_records": totals["impressions_records"] or 0,
        "cpc": safe_ratio(spend, clicks),
        "cpa": safe_ratio(spend, conversions),
        # Compatibilidade histórica: este campo mede conversões por clique,
        # não conversões por visitante (a base CPA não possui visitantes).
        "conversion_rate": percentage(conversions, clicks),
        "click_to_conversion_rate": percentage(conversions, clicks),
        "ctr": percentage(clicks, impressions) if totals["record_count"] and totals["impressions_records"] == totals["record_count"] else None,
    }


def build_dashboard_data(user, start_date=None, end_date=None, *, include_details=True, platform_id=None, platform_name=None, channel_id=None, default_last_30_days=True):
    """Agrega métricas no banco; limita o volume transferido ao Python.

    CPC/CPA usam razão entre somas, nunca média dos custos individuais.
    """
    today = timezone.localdate()
    if default_last_30_days:
        start_date = start_date or (today - timedelta(days=29))
        end_date = end_date or today
    qs = PerformanceRecord.objects.filter(user=user)
    if start_date:
        qs = qs.filter(date__gte=start_date)
    if end_date:
        qs = qs.filter(date__lte=end_date)
    if platform_id:
        qs = qs.filter(campaign__platform_id=platform_id)
    if platform_name:
        qs = qs.filter(campaign__platform__name__iexact=platform_name)
    if channel_id:
        qs = qs.filter(campaign__channel_id=channel_id)

    totals = aggregate_metrics(qs)
    if not include_details:
        # A Home só precisa dos totais: evita GROUP BY diário/campanha e COUNT
        # de registros detalhados em cada acesso ao Workspace.
        return {
            "start_date": start_date,
            "end_date": end_date,
            "totals": totals,
            "daily": [],
            "campaigns": [],
            "record_count": totals["record_count"],
        }

    daily_data = {
        row["date"].isoformat(): row
        for row in qs.values("date").annotate(
            spend=Sum("spend"),
            clicks=Sum("clicks"),
            conversions=Sum("conversions"),
        ).order_by("date")
    }
    daily_rows = []
    if start_date and end_date:
        current_day = start_date
        while current_day <= end_date:
            key = current_day.isoformat()
            vals = daily_data.get(key) or {"spend": ZERO, "clicks": 0, "conversions": 0}
            spend = vals["spend"] or ZERO
            clicks = vals["clicks"] or 0
            conversions = vals["conversions"] or 0
            daily_rows.append({
                "date": key,
                "spend": float(spend),
                "clicks": clicks,
                "conversions": conversions,
                "cpc": float(safe_ratio(spend, clicks)) if clicks else None,
                "cpa": float(safe_ratio(spend, conversions)) if conversions else None,
            })
            current_day += timedelta(days=1)
    else:
        # Em histórico ilimitado, não gera uma sequência artificial de datas;
        # devolve somente os dias que possuem registros agregados.
        for key, vals in sorted(daily_data.items()):
            spend = vals["spend"] or ZERO
            clicks = vals["clicks"] or 0
            conversions = vals["conversions"] or 0
            daily_rows.append({
                "date": key,
                "spend": float(spend),
                "clicks": clicks,
                "conversions": conversions,
                "cpc": float(safe_ratio(spend, clicks)) if clicks else None,
                "cpa": float(safe_ratio(spend, conversions)) if conversions else None,
            })

    campaign_rows = qs.values(
        "campaign__id",
        "campaign__name",
        "campaign__integration_key",
        "campaign__external_id",
        "campaign__platform__name",
        "campaign__channel__name",
        "campaign__objective",
        "campaign__conversion_label",
    ).annotate(
        spend=Sum("spend"),
        clicks=Sum("clicks"),
        conversions=Sum("conversions"),
    ).order_by("-spend", "campaign__name")

    campaigns = []
    for row in campaign_rows:
        spend = row["spend"] or ZERO
        clicks = row["clicks"] or 0
        conversions = row["conversions"] or 0
        campaigns.append({
            "id": row["campaign__id"],
            "name": row["campaign__name"],
            "integration_key": row["campaign__integration_key"],
            "external_id": row["campaign__external_id"],
            "platform": row["campaign__platform__name"],
            "channel": row["campaign__channel__name"],
            "objective": row["campaign__objective"],
            "conversion_label": row["campaign__conversion_label"],
            "spend": float(spend),
            "clicks": clicks,
            "conversions": conversions,
            "cpc": float(safe_ratio(spend, clicks)) if clicks else None,
            "cpa": float(safe_ratio(spend, conversions)) if conversions else None,
        })

    return {
        "start_date": start_date,
        "end_date": end_date,
        "totals": totals,
        "daily": daily_rows,
        "campaigns": campaigns,
        "record_count": qs.count(),
    }
