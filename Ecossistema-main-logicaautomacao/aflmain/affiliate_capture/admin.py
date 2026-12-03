from django.contrib import admin
from .models import (
    AffiliateCaptureSettings, AffiliateCategory, AffiliateSource, AffiliateDestination,
    AffiliateReference, AffiliateOfferTemplate, AffiliateProcessedMessage,
    AffiliateDestinationReceipt, AffiliateConversionLog, AffiliateCaptureLog, AffiliateRuntimeState,
)


class SuperuserOnlyModelAdmin(admin.ModelAdmin):
    def has_module_permission(self, request):
        return bool(request.user.is_active and request.user.is_superuser)

    def has_view_permission(self, request, obj=None):
        return bool(request.user.is_active and request.user.is_superuser)

    def has_add_permission(self, request):
        return bool(request.user.is_active and request.user.is_superuser)

    def has_change_permission(self, request, obj=None):
        return bool(request.user.is_active and request.user.is_superuser)

    def has_delete_permission(self, request, obj=None):
        return bool(request.user.is_active and request.user.is_superuser)


@admin.register(AffiliateCaptureSettings)
class AffiliateCaptureSettingsAdmin(SuperuserOnlyModelAdmin):
    list_display = ("owner", "telegram_phone", "conversion_enabled", "auto_backfill", "delay_mode", "updated_at")
    search_fields = ("owner__username", "telegram_phone")
    readonly_fields = ("created_at", "updated_at")


@admin.register(AffiliateCategory)
class AffiliateCategoryAdmin(SuperuserOnlyModelAdmin):
    list_display = ("owner", "name", "slug", "is_native", "enabled")
    list_filter = ("enabled", "is_native")
    search_fields = ("owner__username", "name", "slug")


@admin.register(AffiliateSource)
class AffiliateSourceAdmin(SuperuserOnlyModelAdmin):
    list_display = ("owner", "category", "display_name", "chat_ref", "enabled")
    list_filter = ("enabled", "category")
    search_fields = ("owner__username", "chat_ref", "display_name")


@admin.register(AffiliateDestination)
class AffiliateDestinationAdmin(SuperuserOnlyModelAdmin):
    list_display = ("owner", "name", "chat_id", "enabled")
    list_filter = ("enabled",)
    search_fields = ("owner__username", "name", "chat_id")


@admin.register(AffiliateReference)
class AffiliateReferenceAdmin(SuperuserOnlyModelAdmin):
    list_display = ("owner", "marketplace", "product_key", "created_at")
    list_filter = ("marketplace",)
    search_fields = ("owner__username", "product_key", "source_url")


@admin.register(AffiliateOfferTemplate)
class AffiliateOfferTemplateAdmin(SuperuserOnlyModelAdmin):
    list_display = ("owner", "category", "name", "is_native", "active")
    list_filter = ("category", "is_native", "active")
    search_fields = ("owner__username", "name", "body")


@admin.register(AffiliateProcessedMessage)
class AffiliateProcessedMessageAdmin(SuperuserOnlyModelAdmin):
    list_display = ("owner", "event_key", "source_chat", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("owner__username", "event_key", "source_chat")


@admin.register(AffiliateDestinationReceipt)
class AffiliateDestinationReceiptAdmin(SuperuserOnlyModelAdmin):
    list_display = ("event", "destination", "status", "updated_at")
    list_filter = ("status",)


@admin.register(AffiliateConversionLog)
class AffiliateConversionLogAdmin(SuperuserOnlyModelAdmin):
    list_display = ("owner", "marketplace", "success", "status", "created_at")
    list_filter = ("marketplace", "success", "status")
    search_fields = ("owner__username", "original_url", "affiliate_url")


@admin.register(AffiliateCaptureLog)
class AffiliateCaptureLogAdmin(SuperuserOnlyModelAdmin):
    list_display = ("owner", "level", "created_at", "message")
    list_filter = ("level",)
    search_fields = ("owner__username", "message")


@admin.register(AffiliateRuntimeState)
class AffiliateRuntimeStateAdmin(SuperuserOnlyModelAdmin):
    list_display = ("owner", "status", "pid", "last_heartbeat", "updated_at")
    list_filter = ("status",)
    search_fields = ("owner__username",)
