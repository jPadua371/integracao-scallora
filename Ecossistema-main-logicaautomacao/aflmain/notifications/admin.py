from django.contrib import admin

from .models import (
    Notification,
    NotificationEmailOutbox,
    NotificationEmailQuota,
    NotificationSignalState,
    NotificationTransition,
)


class NotificationTransitionInline(admin.TabularInline):
    model = NotificationTransition
    extra = 0
    can_delete = False
    readonly_fields = ("action", "details", "created_at")


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "kind", "title", "is_read", "is_resolved", "occurred_at")
    list_filter = ("kind", "severity", "is_read", "is_resolved")
    search_fields = ("user__username", "user__email", "title", "event_key")
    readonly_fields = ("created_at", "updated_at", "read_at", "resolved_at")
    inlines = (NotificationTransitionInline,)


@admin.register(NotificationSignalState)
class NotificationSignalStateAdmin(admin.ModelAdmin):
    list_display = ("user", "signal_key", "state", "sequence", "last_evaluated_at")
    search_fields = ("user__username", "user__email", "signal_key")
    readonly_fields = tuple(field.name for field in NotificationSignalState._meta.fields)


@admin.register(NotificationEmailOutbox)
class NotificationEmailOutboxAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "notification", "status", "attempts", "available_at", "sent_at")
    list_filter = ("status",)
    readonly_fields = tuple(field.name for field in NotificationEmailOutbox._meta.fields)


@admin.register(NotificationEmailQuota)
class NotificationEmailQuotaAdmin(admin.ModelAdmin):
    list_display = ("user", "last_sent_at", "reserved_until")
    readonly_fields = tuple(field.name for field in NotificationEmailQuota._meta.fields)
