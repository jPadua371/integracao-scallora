"""Serviços compartilhados para identidade externa, proveniência e vínculos.

Os serviços nunca inferem ligações por nome, valor ou proximidade de datas.
Quando a origem não fornece identificador estável, a chamada não cria uma
chave de deduplicação artificial.
"""

import hashlib
import json
import re
from collections import Counter

from django.contrib.contenttypes.models import ContentType
from django.db import IntegrityError, transaction
from django.db.models import Q, Count
from django.utils import timezone
from django.utils.text import slugify

from .models import DataProvenance, DataRelationship


class DataOwnershipError(ValueError):
    """O objeto não pertence ao usuário informado."""


class DataIdentityConflict(ValueError):
    """Uma identidade externa já está associada a outro objeto."""


def resolve_record_owner_id(record):
    """Resolve a propriedade pelos campos diretos ou relações explícitas atuais.

    Os caminhos encadeados cobrem os modelos sem campo direto de usuário:
    ads_manager.AdAccount/Campaign, core.Afiliado e registros filhos de core.
    Não tenta descobrir proprietário por nome, URL ou qualquer valor de negócio.
    """
    if record is None:
        return None
    for field in ("owner_id", "user_id"):
        value = getattr(record, field, None)
        if value is not None:
            return value
    for relation in ("connection", "ad_account", "produto", "execucao", "commission"):
        try:
            related = getattr(record, relation, None)
        except Exception:
            related = None
        if related is not None and related is not record:
            owner_id = resolve_record_owner_id(related)
            if owner_id is not None:
                return owner_id
    return None


def build_deduplication_key(**identity_parts):
    """Gera SHA-256 somente a partir de componentes estáveis fornecidos pelo chamador."""
    if not identity_parts or not any(value not in (None, "") for value in identity_parts.values()):
        raise ValueError("Informe ao menos um componente estável para gerar a chave de deduplicação.")
    canonical = json.dumps(identity_parts, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def payload_sha256(payload):
    """Gera o hash do payload sanitizado sem persistir seu conteúdo bruto."""
    if payload in (None, ""):
        return ""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _normalize_slug(value, field_name, max_length):
    result = slugify(str(value or "").strip())[:max_length]
    if not result:
        raise ValueError(f"{field_name} deve identificar uma origem de forma estável.")
    return result


def record_provenance(
    record,
    *,
    user,
    source_system,
    entity_type,
    platform="",
    external_id="",
    deduplication_key="",
    import_batch_reference="",
    source_reference="",
    payload=None,
    quality_status="imported",
    quality_note="",
):
    """Registra ou atualiza a proveniência sem reatribuir identidade existente.

    Retorna (registro, created). Uma identidade externa ou chave de dedupe já
    vinculada a outro objeto gera DataIdentityConflict em vez de mover o vínculo.
    Sem ID/chave, cada chamada cria uma linha, preservando a ausência de
    informação suficiente para deduplicar.
    """
    if not getattr(user, "pk", None):
        raise DataOwnershipError("É necessário informar um usuário persistido.")
    if not getattr(record, "pk", None):
        raise ValueError("Salve o registro de negócio antes de registrar sua proveniência.")
    record_owner_id = resolve_record_owner_id(record)
    if record_owner_id != user.pk:
        raise DataOwnershipError("O registro de negócio não pertence ao usuário informado.")

    source_system = _normalize_slug(source_system, "source_system", 80)
    entity_type = _normalize_slug(entity_type, "entity_type", 60)
    platform = slugify(str(platform or "").strip())[:80]
    external_id = str(external_id or "").strip()
    if len(external_id) > 180:
        raise ValueError("external_id excede 180 caracteres.")
    if deduplication_key and not re.fullmatch(r"[0-9a-f]{64}", deduplication_key):
        raise ValueError("deduplication_key deve ser um SHA-256 hexadecimal de 64 caracteres.")

    content_type = ContentType.objects.get_for_model(record, for_concrete_model=False)
    now = timezone.now()
    source_hash = payload_sha256(payload)

    base = DataProvenance.objects.filter(
        user=user,
        source_system=source_system,
        platform=platform,
        entity_type=entity_type,
    )
    identity_filter = Q(pk__in=[])
    if external_id:
        identity_filter |= Q(external_id=external_id)
    if deduplication_key:
        identity_filter |= Q(deduplication_key=deduplication_key)

    if external_id or deduplication_key:
        matches = list(base.filter(identity_filter).order_by("pk")[:3])
        if len(matches) > 1:
            raise DataIdentityConflict("O identificador externo e a chave de deduplicação apontam para proveniências diferentes.")
        if matches:
            existing = matches[0]
            same_object = existing.content_type_id == content_type.pk and existing.object_id == record.pk
            if not same_object:
                raise DataIdentityConflict("Esta identidade da origem já está vinculada a outro registro; não foi reatribuída.")
            if existing.external_id and external_id and existing.external_id != external_id:
                raise DataIdentityConflict("O registro já possui outro identificador externo nesta origem.")
            if existing.deduplication_key and deduplication_key and existing.deduplication_key != deduplication_key:
                raise DataIdentityConflict("O registro já possui outra chave de deduplicação nesta origem.")
            changed_fields = ["last_seen_at", "updated_at"]
            existing.last_seen_at = now
            if external_id and not existing.external_id:
                existing.external_id = external_id
                changed_fields.append("external_id")
            if deduplication_key and not existing.deduplication_key:
                existing.deduplication_key = deduplication_key
                changed_fields.append("deduplication_key")
            if import_batch_reference:
                existing.import_batch_reference = str(import_batch_reference)[:100]
                changed_fields.append("import_batch_reference")
            if source_reference:
                existing.source_reference = str(source_reference)[:500]
                changed_fields.append("source_reference")
            if source_hash:
                existing.payload_sha256 = source_hash
                changed_fields.append("payload_sha256")
            # Uma sincronização posterior não desfaz uma revisão humana.
            if existing.quality_status not in {"confirmed", "invalid", "duplicate"} and quality_status:
                if existing.quality_status != quality_status:
                    existing.quality_status = quality_status
                    changed_fields.append("quality_status")
            existing.save(update_fields=list(dict.fromkeys(changed_fields)))
            return existing, False

    try:
        with transaction.atomic():
            item = DataProvenance.objects.create(
                user=user,
                source_system=source_system,
                platform=platform,
                entity_type=entity_type,
                content_object=record,
                external_id=external_id,
                deduplication_key=deduplication_key,
                import_batch_reference=str(import_batch_reference or "")[:100],
                source_reference=str(source_reference or "")[:500],
                payload_sha256=source_hash,
                quality_status=quality_status,
                quality_note=str(quality_note or ""),
                first_seen_at=now,
                last_seen_at=now,
            )
            return item, True
    except IntegrityError:
        # Trata concorrência sem mascarar uma identidade conflitante.
        if external_id or deduplication_key:
            matches = list(base.filter(identity_filter).order_by("pk")[:2])
            if len(matches) == 1:
                existing = matches[0]
                if existing.content_type_id == content_type.pk and existing.object_id == record.pk:
                    return existing, False
                raise DataIdentityConflict("Uma execução concorrente vinculou a identidade a outro registro.")
        raise



def find_provenance_target(
    *, user, source_system, entity_type, platform="", external_id="", deduplication_key=""
):
    """Localiza o objeto já associado a uma identidade forte da mesma origem.

    Retorna None quando não há identificador consultável. Não tenta encontrar
    registros por nome, valor, data ou semelhança de payload.
    """
    if not getattr(user, "pk", None):
        raise DataOwnershipError("É necessário informar um usuário persistido.")
    external_id = str(external_id or "").strip()
    if deduplication_key and not re.fullmatch(r"[0-9a-f]{64}", deduplication_key):
        raise ValueError("deduplication_key deve ser um SHA-256 hexadecimal de 64 caracteres.")
    if not external_id and not deduplication_key:
        return None
    base = DataProvenance.objects.filter(
        user=user,
        source_system=_normalize_slug(source_system, "source_system", 80),
        platform=slugify(str(platform or "").strip())[:80],
        entity_type=_normalize_slug(entity_type, "entity_type", 60),
    )
    identity_filter = Q(pk__in=[])
    if external_id:
        identity_filter |= Q(external_id=external_id)
    if deduplication_key:
        identity_filter |= Q(deduplication_key=deduplication_key)
    matches = list(base.filter(identity_filter).select_related("content_type")[:3])
    if len(matches) > 1:
        raise DataIdentityConflict("A identidade informada aponta para mais de uma proveniência.")
    if not matches:
        return None
    target = matches[0].content_object
    if target is None:
        raise DataIdentityConflict("A proveniência encontrada não possui mais um registro de negócio válido.")
    if resolve_record_owner_id(target) != user.pk:
        raise DataOwnershipError("O registro associado à proveniência não pertence ao usuário informado.")
    return target

def mark_provenance_duplicate(provenance, canonical):
    if provenance.pk == canonical.pk:
        raise ValueError("Uma proveniência não pode ser duplicada de si mesma.")
    if provenance.user_id != canonical.user_id:
        raise DataOwnershipError("A duplicidade só pode ser registrada dentro da mesma conta.")
    same_scope = (
        provenance.source_system == canonical.source_system
        and provenance.platform == canonical.platform
        and provenance.entity_type == canonical.entity_type
        and provenance.content_type_id == canonical.content_type_id
    )
    if not same_scope:
        raise ValueError("A duplicidade exige a mesma fonte, plataforma, entidade e tipo de objeto.")
    if canonical.quality_status == "duplicate":
        raise ValueError("O registro canônico não pode estar marcado como duplicado.")
    provenance.quality_status = "duplicate"
    provenance.duplicate_of = canonical
    provenance.save(update_fields=["quality_status", "duplicate_of", "updated_at"])
    return provenance


def create_data_relationship(
    source,
    target,
    *,
    user,
    relationship_type,
    match_method,
    evidence_reference,
    confidence=None,
):
    if not getattr(user, "pk", None):
        raise DataOwnershipError("É necessário informar um usuário persistido.")
    if not getattr(source, "pk", None) or not getattr(target, "pk", None):
        raise ValueError("Os dois registros precisam estar salvos antes da criação do vínculo.")
    if resolve_record_owner_id(source) != user.pk or resolve_record_owner_id(target) != user.pk:
        raise DataOwnershipError("Os dois registros precisam pertencer ao usuário informado.")
    if source._meta.label_lower == target._meta.label_lower and source.pk == target.pk:
        raise ValueError("Um registro não pode ser relacionado a ele próprio.")
    evidence_reference = str(evidence_reference or "").strip()
    if not evidence_reference:
        raise ValueError("O vínculo exige evidência explícita.")

    source_type = ContentType.objects.get_for_model(source, for_concrete_model=False)
    target_type = ContentType.objects.get_for_model(target, for_concrete_model=False)
    lookup = {
        "user": user,
        "source_content_type": source_type,
        "source_object_id": source.pk,
        "target_content_type": target_type,
        "target_object_id": target.pk,
        "relationship_type": relationship_type,
    }
    existing = DataRelationship.objects.filter(**lookup).first()
    if existing:
        # Não substitui a evidência original silenciosamente.
        if existing.match_method != match_method or existing.evidence_reference != evidence_reference:
            raise DataIdentityConflict("O vínculo já existe com uma evidência diferente; revise-o explicitamente.")
        return existing, False
    relationship, created = DataRelationship.objects.get_or_create(
        **lookup,
        defaults={
            "match_method": match_method,
            "evidence_reference": evidence_reference,
            "confidence": confidence,
        },
    )
    if not created and (
        relationship.match_method != match_method
        or relationship.evidence_reference != evidence_reference
    ):
        raise DataIdentityConflict("O vínculo já existe com uma evidência diferente; revise-o explicitamente.")
    return relationship, created


def provenance_queryset(user, *, record=None, source_system=None, platform=None, entity_type=None, quality_status=None):
    """Consulta proveniências sempre escopadas ao usuário informado."""
    if not getattr(user, "pk", None):
        raise DataOwnershipError("É necessário informar um usuário persistido.")
    queryset = DataProvenance.objects.filter(user=user)
    if record is not None:
        if resolve_record_owner_id(record) != user.pk:
            raise DataOwnershipError("O registro não pertence ao usuário informado.")
        content_type = ContentType.objects.get_for_model(record, for_concrete_model=False)
        queryset = queryset.filter(content_type=content_type, object_id=record.pk)
    if source_system:
        queryset = queryset.filter(source_system=_normalize_slug(source_system, "source_system", 80))
    if platform:
        queryset = queryset.filter(platform=slugify(str(platform))[:80])
    if entity_type:
        queryset = queryset.filter(entity_type=_normalize_slug(entity_type, "entity_type", 60))
    if quality_status:
        queryset = queryset.filter(quality_status=quality_status)
    return queryset.select_related("content_type", "duplicate_of")


def relationship_queryset(user, *, record=None, relationship_type=None):
    """Consulta vínculos de uma conta; não expõe objetos de outras contas."""
    if not getattr(user, "pk", None):
        raise DataOwnershipError("É necessário informar um usuário persistido.")
    queryset = DataRelationship.objects.filter(user=user)
    if record is not None:
        if resolve_record_owner_id(record) != user.pk:
            raise DataOwnershipError("O registro não pertence ao usuário informado.")
        content_type = ContentType.objects.get_for_model(record, for_concrete_model=False)
        queryset = queryset.filter(
            Q(source_content_type=content_type, source_object_id=record.pk)
            | Q(target_content_type=content_type, target_object_id=record.pk)
        )
    if relationship_type:
        queryset = queryset.filter(relationship_type=relationship_type)
    return queryset.select_related("source_content_type", "target_content_type")


def data_quality_summary(user):
    """Resumo compartilhado por status e origem, limitado à conta solicitante."""
    if not getattr(user, "pk", None):
        raise DataOwnershipError("É necessário informar um usuário persistido.")
    statuses = {key: 0 for key, _label in DataProvenance.QUALITY_STATUSES}
    for row in provenance_queryset(user).values("quality_status").annotate(total=Count("pk")):
        statuses[row["quality_status"]] = row["total"]
    sources = list(
        provenance_queryset(user)
        .values("source_system", "platform")
        .annotate(total=Count("pk"))
        .order_by("source_system", "platform")
    )
    return {"statuses": statuses, "sources": sources}
