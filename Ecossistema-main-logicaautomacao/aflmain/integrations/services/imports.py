from __future__ import annotations

import hashlib

from django.core.exceptions import ValidationError
from django.utils.text import slugify

from ltv.models import ImportBatch
from ltv.services.importer import preview_import, commit_import
from integrations.models import IntegrationSyncRun


PROVIDER_LABELS = {
    "amazon": "Amazon",
    "magalu": "Magalu",
    "mercado_livre": "Mercado Livre",
    "shopee": "Shopee",
}


def preview_historical_file(uploaded_file, user, provider):
    provider = str(provider or "").strip()
    if provider not in PROVIDER_LABELS:
        raise ValidationError("Marketplace inválido.")
    if not uploaded_file.name.lower().endswith((".csv", ".xlsx")):
        raise ValidationError("Formato não aceito. Envie CSV ou XLSX no modelo Scallora.")
    raw = uploaded_file.read()
    if not raw:
        raise ValidationError("O arquivo está vazio.")
    if len(raw) > 10 * 1024 * 1024:
        raise ValidationError("O arquivo excede o limite de 10 MB.")
    file_digest = hashlib.sha256(raw).hexdigest()
    digest = hashlib.sha256(f"{provider}:{file_digest}".encode()).hexdigest()
    uploaded_file.seek(0)
    existing = IntegrationSyncRun.objects.filter(user=user, idempotency_key=digest).first()
    if existing:
        return {"existing": existing, "digest": digest}
    rows = preview_import(uploaded_file, max_rows=2000)
    errors = 0
    seen_external_ids = set()
    for row in rows:
        row["marketplace"] = PROVIDER_LABELS[provider]
        external_id = str(row.get("external_id") or "").strip()
        if external_id:
            if external_id in seen_external_ids:
                row.setdefault("errors", []).append(
                    "ID externo repetido em outra linha deste arquivo; cada comissão precisa de um identificador único."
                )
            else:
                seen_external_ids.add(external_id)
        # O modelo financeiro LTV atual não armazena moeda. Para não misturar
        # valores, apenas BRL explícito pode alimentar este domínio.
        currency = str(row.get("currency") or "").strip().upper()
        if currency != "BRL":
            row.setdefault("errors", []).append("moeda ausente ou diferente de BRL; conversão multi-moeda não implementada")
        if not row.get("external_id"):
            row.setdefault("errors", []).append("ID externo estável obrigatório para deduplicação")
        errors += bool(row.get("errors"))
    batch = ImportBatch.objects.create(
        user=user,
        filename=uploaded_file.name[:255],
        status="preview",
        total_rows=len(rows),
        preview_json=rows,
        summary="Prévia criada pela Central de Integrações. Revise os erros antes de confirmar.",
    )
    run = IntegrationSyncRun.objects.create(
        user=user, provider=provider, source="file", operation="history_import",
        status="preview", idempotency_key=digest, total_items=len(rows),
        error_items=errors,
        checkpoint={"ltv_import_batch_id": batch.pk, "file_sha256": file_digest},
        summary={"filename": uploaded_file.name, "preview_errors": errors, "file_sha256": file_digest},
    )
    return {"batch": batch, "run": run, "digest": digest}


def confirm_historical_file(run: IntegrationSyncRun, user):
    if run.user_id != user.pk or run.operation != "history_import":
        raise ValidationError("Importação não encontrada para esta conta.")
    if run.status != "preview":
        raise ValidationError("Esta prévia não está aguardando confirmação.")
    batch_id = (run.checkpoint or {}).get("ltv_import_batch_id")
    batch = ImportBatch.objects.filter(pk=batch_id, user=user, status="preview").first()
    if not batch:
        raise ValidationError("A prévia interna da importação não está mais disponível.")
    errors = sum(bool(row.get("errors")) for row in batch.preview_json)
    if errors:
        raise ValidationError("Corrija o arquivo e envie novamente: ainda existem linhas com erro.")
    result = commit_import(batch, user)
    run.finish(
        "success", total_items=len(batch.preview_json),
        created_items=result["imported"], updated_items=result["updated"],
        skipped_items=result["skipped"], error_items=result["errors"],
    )
    run.summary = {
        **(run.summary or {}), "ltv_import_batch_id": batch.pk,
        "result": result,
        "currency_policy": "BRL-only; LTV Commission has no currency field",
    }
    run.save(update_fields=["summary"])
    return result
