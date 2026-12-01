from django.contrib import admin
from .models import AffiliateLinkAction, IntegrationSyncRun, IntegrationTutorial, MarketplaceConnection, MarketplaceRecord


@admin.register(MarketplaceConnection)
class MarketplaceConnectionAdmin(admin.ModelAdmin):
    list_display = ("user", "provider", "status", "account_label", "last_validated_at", "last_sync_at")
    list_filter = ("provider", "status")
    search_fields = ("user__username", "user__email", "account_label", "external_account_id")
    exclude = ("access_token", "refresh_token", "credential_payload", "credentials_ciphertext", "access_token_ciphertext", "refresh_token_ciphertext")
    readonly_fields = ("created_at", "updated_at", "last_validated_at", "last_sync_at")


@admin.register(IntegrationSyncRun)
class IntegrationSyncRunAdmin(admin.ModelAdmin):
    list_display = ("user", "provider", "operation", "status", "total_items", "started_at", "finished_at")
    list_filter = ("provider", "operation", "status")
    search_fields = ("user__username", "error_message")
    readonly_fields = tuple(field.name for field in IntegrationSyncRun._meta.fields)


@admin.register(MarketplaceRecord)
class MarketplaceRecordAdmin(admin.ModelAdmin):
    list_display = ("user", "connection", "entity_type", "external_id", "status", "currency", "occurred_at")
    list_filter = ("entity_type", "status", "currency")
    search_fields = ("external_id",)
    readonly_fields = tuple(field.name for field in MarketplaceRecord._meta.fields)


@admin.register(AffiliateLinkAction)
class AffiliateLinkActionAdmin(admin.ModelAdmin):
    list_display = ("user", "provider", "product", "state", "created_at")
    list_filter = ("provider", "state")
    search_fields = ("product__nome", "external_reference")
    readonly_fields = tuple(field.name for field in AffiliateLinkAction._meta.fields)


@admin.register(IntegrationTutorial)
class IntegrationTutorialAdmin(admin.ModelAdmin):
    list_display = ("provider", "title", "active", "updated_at")
    list_filter = ("provider", "active")
    search_fields = ("title", "notice")
