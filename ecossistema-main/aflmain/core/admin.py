from django.contrib import admin
from .models import Produto, Afiliado, Execucao, Mensagem, Oferta, ConfiguracaoCanal, LogExecucao, ConfiguracaoAutomacao, TemplateOferta, AlertaSistema, ProdutoQuente

for model in (Produto, Afiliado, Execucao, Mensagem, Oferta, ConfiguracaoCanal, LogExecucao, ConfiguracaoAutomacao, TemplateOferta, AlertaSistema, ProdutoQuente):
    admin.site.register(model)

from .models import HistoricoPreco, OnboardingTutorial
admin.site.register(HistoricoPreco)


@admin.register(OnboardingTutorial)
class OnboardingTutorialAdmin(admin.ModelAdmin):
    list_display = ("experience_level", "title", "is_active", "updated_at")
    list_filter = ("experience_level", "is_active")
    search_fields = ("title", "video_url")
    fields = ("experience_level", "title", "video_url", "is_active")

from .models import AccountSecuritySettings, TrustedDevice, LoginThrottle, AccountRecoveryToken, SecurityEvent
for model in (AccountSecuritySettings, TrustedDevice, LoginThrottle, AccountRecoveryToken, SecurityEvent):
    admin.site.register(model)


from .models import DataProvenance, DataRelationship


class ProvenanceReadOnlyAdmin(admin.ModelAdmin):
    list_per_page = 50

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(DataProvenance)
class DataProvenanceAdmin(ProvenanceReadOnlyAdmin):
    list_display = ("user", "source_system", "platform", "entity_type", "external_id", "quality_status", "last_seen_at")
    list_filter = ("source_system", "platform", "entity_type", "quality_status")
    search_fields = ("external_id", "source_reference", "import_batch_reference", "user__email")
    readonly_fields = tuple(field.name for field in DataProvenance._meta.fields)


@admin.register(DataRelationship)
class DataRelationshipAdmin(ProvenanceReadOnlyAdmin):
    list_display = ("user", "relationship_type", "match_method", "evidence_reference", "created_at")
    list_filter = ("relationship_type", "match_method")
    search_fields = ("evidence_reference", "user__email")
    readonly_fields = tuple(field.name for field in DataRelationship._meta.fields)
