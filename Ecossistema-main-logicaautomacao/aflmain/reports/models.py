from django.conf import settings
from django.db import models

from .storage import PrivateReportStorage


private_report_storage = PrivateReportStorage()


class PDFReport(models.Model):
    PERIOD_DAY = "day"
    PERIOD_WEEK = "week"
    PERIOD_MONTH = "month"
    PERIOD_YEAR = "year"
    PERIOD_CHOICES = [
        (PERIOD_DAY, "Dia"),
        (PERIOD_WEEK, "Semana"),
        (PERIOD_MONTH, "Mês"),
        (PERIOD_YEAR, "Ano"),
    ]

    STATUS_QUEUED = "queued"
    STATUS_PROCESSING = "processing"
    STATUS_READY = "ready"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = [
        (STATUS_QUEUED, "Na fila"),
        (STATUS_PROCESSING, "Em geração"),
        (STATUS_READY, "Disponível"),
        (STATUS_FAILED, "Falhou"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="pdf_reports",
    )
    period_type = models.CharField(max_length=8, choices=PERIOD_CHOICES)
    start_date = models.DateField()
    end_date = models.DateField()
    platform = models.CharField(max_length=120, blank=True)
    niche = models.CharField(max_length=120, blank=True)
    metric_keys = models.JSONField(default=list)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default=STATUS_QUEUED, db_index=True)
    file = models.FileField(
        upload_to="pdf_reports/",
        storage=private_report_storage,
        blank=True,
    )
    attempt_count = models.PositiveSmallIntegerField(default=0)
    error_message = models.CharField(max_length=500, blank=True)
    requested_at = models.DateTimeField(auto_now_add=True)
    generated_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-requested_at", "-pk"]
        indexes = [
            models.Index(fields=["user", "status", "requested_at"], name="reports_user_st_dt_idx"),
        ]

    def __str__(self):
        return f"Relatório PDF #{self.pk} — {self.get_status_display()}"

    @property
    def is_downloadable(self):
        return self.status == self.STATUS_READY and bool(self.file and self.file.name)
