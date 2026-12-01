from django.contrib import admin

from .models import PDFReport


@admin.register(PDFReport)
class PDFReportAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "period_type", "start_date", "end_date", "status", "attempt_count", "requested_at")
    list_filter = ("status", "period_type", "requested_at")
    search_fields = ("user__username", "user__email", "platform", "niche")
    readonly_fields = tuple(field.name for field in PDFReport._meta.fields)

    def has_add_permission(self, request):
        return False
