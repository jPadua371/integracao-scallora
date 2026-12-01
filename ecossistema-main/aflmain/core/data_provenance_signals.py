"""Limpa metadados genéricos quando um registro de negócio é removido.

A proveniência acompanha a vida do registro relacionado. O signal evita que
GenericForeignKey deixe referências órfãs após exclusões legítimas.
"""

from django.contrib.contenttypes.models import ContentType
from django.db.models import Q
from django.db.models.signals import post_delete
from django.dispatch import receiver


@receiver(post_delete)
def remove_generic_metadata_for_deleted_record(sender, instance, **kwargs):
    if sender._meta.app_label == "contenttypes":
        return
    if sender._meta.app_label == "core" and sender._meta.model_name in {"dataprovenance", "datarelationship"}:
        return
    if not getattr(instance, "pk", None):
        return
    # DataProvenance/DataRelationship usam object_id inteiro; models com PK de
    # texto (ex.: django.contrib.sessions.Session) não podem ter proveniência.
    if not isinstance(instance.pk, int):
        return

    from .models import DataProvenance, DataRelationship

    content_type = ContentType.objects.get_for_model(sender, for_concrete_model=False)
    DataProvenance.objects.filter(content_type=content_type, object_id=instance.pk).delete()
    DataRelationship.objects.filter(
        Q(source_content_type=content_type, source_object_id=instance.pk)
        | Q(target_content_type=content_type, target_object_id=instance.pk)
    ).delete()
