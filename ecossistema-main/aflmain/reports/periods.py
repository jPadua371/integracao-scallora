"""Recortes de calendário usados pelo formulário de relatório."""
import calendar
from datetime import date, timedelta


PERIOD_LABELS = {
    "day": "Dia",
    "week": "Semana",
    "month": "Mês",
    "year": "Ano",
}


class InvalidReportPeriod(ValueError):
    pass


def calculate_period(period_type: str, reference_date: date, *, today: date) -> tuple[date, date]:
    """Retorna um período de calendário, truncado em hoje para não consultar o futuro."""
    if period_type not in PERIOD_LABELS:
        raise InvalidReportPeriod("Selecione dia, semana, mês ou ano.")
    if not isinstance(reference_date, date):
        raise InvalidReportPeriod("A data de referência é inválida.")
    if reference_date > today:
        raise InvalidReportPeriod("A data de referência não pode estar no futuro.")

    if period_type == "day":
        start_date = end_date = reference_date
    elif period_type == "week":
        start_date = reference_date - timedelta(days=reference_date.weekday())
        end_date = start_date + timedelta(days=6)
    elif period_type == "month":
        start_date = reference_date.replace(day=1)
        end_date = reference_date.replace(day=calendar.monthrange(reference_date.year, reference_date.month)[1])
    else:
        start_date = date(reference_date.year, 1, 1)
        end_date = date(reference_date.year, 12, 31)

    return start_date, min(end_date, today)
