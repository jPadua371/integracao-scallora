"""Invalida snapshots de métricas quando fontes financeiras são persistidas."""
from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from cpa.models import PerformanceRecord
from financeiro.models import Commission as FinancialCommission, Expense
from ltv.models import Commission as LTVCommission
from .realtime import publish_metrics_changed


def _schedule(user_id, source):
    if user_id:
        transaction.on_commit(lambda: publish_metrics_changed(user_id, source))


@receiver([post_save, post_delete], sender=FinancialCommission)
def financial_commission_changed(sender, instance, **kwargs):
    _schedule(instance.user_id, "financial_commission")


@receiver([post_save, post_delete], sender=Expense)
def financial_expense_changed(sender, instance, **kwargs):
    _schedule(instance.user_id, "financial_expense")


@receiver([post_save, post_delete], sender=LTVCommission)
def ltv_commission_changed(sender, instance, **kwargs):
    _schedule(instance.user_id, "ltv_commission")


@receiver([post_save, post_delete], sender=PerformanceRecord)
def cpa_performance_changed(sender, instance, **kwargs):
    _schedule(instance.user_id, "cpa_performance")
