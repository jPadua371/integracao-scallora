from decimal import Decimal
from django.db.models import Sum
from django.db.models.functions import Coalesce
from financeiro.models import Commission, Expense
from .roi import calculate_result, ZERO

def dashboard_metrics(user, start=None, end=None, marketplace=None, campaign=None, product=None, niche=None, marketplace_name=None):
    """Snapshot financeiro local com cobertura explícita para filtro por nicho.

    Um lançamento sem produto não pode ser classificado em nicho. Quando um
    nicho está selecionado e existem registros financeiros sem produto no
    restante do escopo, os totais filtrados são parciais e recebem estado de
    cobertura incompleta para que a Visão Panorâmica não os apresente como
    resultado completo.
    """
    commissions_base = Commission.objects.filter(user=user, status="approved")
    pending_base = Commission.objects.filter(user=user, status="pending")
    expenses_base = Expense.objects.filter(user=user)

    def apply_common(qs, qs_name):
        date_field = "commission_date" if qs_name != "expenses" else "date"
        if start:
            qs = qs.filter(**{f"{date_field}__gte": start})
        if end:
            qs = qs.filter(**{f"{date_field}__lte": end})
        if marketplace:
            qs = qs.filter(marketplace_id=marketplace)
        if marketplace_name:
            qs = qs.filter(marketplace__name__iexact=marketplace_name)
        if campaign:
            qs = qs.filter(campaign_id=campaign)
        if product:
            qs = qs.filter(product_id=product)
        return qs

    commissions_base = apply_common(commissions_base, "commissions")
    pending_base = apply_common(pending_base, "pending")
    expenses_base = apply_common(expenses_base, "expenses")

    unknown_niche_commissions = bool(niche and commissions_base.filter(product__isnull=True).exists())
    unknown_niche_expenses = bool(niche and expenses_base.filter(product__isnull=True).exists())
    niche_scope_incomplete = unknown_niche_commissions or unknown_niche_expenses

    commissions = commissions_base.filter(product__category__iexact=niche) if niche else commissions_base
    pending = pending_base.filter(product__category__iexact=niche) if niche else pending_base
    expenses = expenses_base.filter(product__category__iexact=niche) if niche else expenses_base

    total = lambda qs, field: qs.aggregate(v=Coalesce(Sum(field), Decimal("0.00")))["v"]
    approved_total = total(commissions, "amount")
    pending_total = total(pending, "amount")
    expense_total = total(expenses, "amount")
    approved_count = commissions.count()
    pending_count = pending.count()
    expense_count = expenses.count()
    result = calculate_result(approved_total, pending_total, expense_total)

    has_any_rows = bool(approved_count or pending_count or expense_count)
    has_complete_inputs = bool(approved_count and expense_count)
    profit_status = (
        "insufficient_data" if niche_scope_incomplete else
        "no_data" if not has_any_rows else
        "available" if has_complete_inputs else
        "insufficient_data"
    )
    roi_status = (
        "insufficient_data" if niche_scope_incomplete else
        "no_data" if not has_any_rows else
        "insufficient_data" if not has_complete_inputs else
        "available" if result.roi is not None else
        "undefined"
    )
    return {
        "result": result,
        "approved_count": approved_count,
        "pending_count": pending_count,
        "expense_count": expense_count,
        "approved": approved_total,
        "pending": pending_total,
        "investment": expense_total,
        "profit": result.profit,
        "roi": result.roi,
        "profit_status": profit_status,
        "roi_status": roi_status,
        "niche_scope_incomplete": niche_scope_incomplete,
        "scope_limitation": (
            "Há comissões ou despesas sem produto vinculado; não é possível determinar se pertencem ao nicho selecionado."
            if niche_scope_incomplete else ""
        ),
    }

