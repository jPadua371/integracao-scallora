from decimal import Decimal, InvalidOperation
from datetime import timedelta
from django.utils import timezone
from django.db import transaction
from django.utils.text import slugify
from core.data_provenance import build_deduplication_key, record_provenance, create_data_relationship
from core.models import Produto, Afiliado, Execucao, LogExecucao, HistoricoPreco, ProgressoColeta


def decimal_or_none(value):
    if value in (None, ""):
        return None
    if isinstance(value, (int, float, Decimal)):
        return Decimal(str(value))
    text = str(value).replace("R$", "").replace(" ", "").replace(".", "").replace(",", ".")
    try:
        return Decimal(text)
    except (InvalidOperation, ValueError):
        return None


def registrar_log(execucao_id, mensagem, nivel="INFO"):
    if not execucao_id:
        return
    try:
        LogExecucao.objects.create(execucao_id=execucao_id, nivel=nivel, mensagem=str(mensagem)[:2000])
    except Exception:
        # Logging jamais pode derrubar o coletor.
        pass


def atualizar_execucao(execucao_id, **kwargs):
    if not execucao_id:
        return
    campos = {}
    for key in ("estado", "produtos_processados", "produtos_total", "links_obtidos", "erro", "fim"):
        if key in kwargs:
            campos[key] = kwargs[key]
    if campos:
        Execucao.objects.filter(pk=execucao_id).update(**campos)


def salvar_produto_resultado(execucao_id, categoria, url_produto, dados, numero=None, owner_id=None):
    if not url_produto:
        return None
    nome = dados.get("nome") or url_produto.rstrip("/").rsplit("/", 1)[-1]
    preco_anterior = decimal_or_none(dados.get("preco_anterior"))
    preco_atual = decimal_or_none(dados.get("preco_atual"))
    link = dados.get("link_afiliado")
    status = dados.get("status") or ("OK" if link else "REVISAR")
    comissao_porcentagem = decimal_or_none(dados.get("comissao_porcentagem")) or Decimal("0.00")
    comissao_valor = decimal_or_none(dados.get("comissao_valor")) or Decimal("0.00")

    with transaction.atomic():
        product_defaults = {
            "marketplace": dados.get("marketplace") or "MAGALU",
            "categoria": categoria or "",
            "nome": nome,
            "preco_anterior": preco_anterior,
            "preco_atual": preco_atual,
            "imagem_url": dados.get("imagem_url") or "",
        }
        # Sem leitura nesta coleta (0) não apaga o que já existe: nem o valor real lido
        # antes do selo do Parceiro Magalu, nem a taxa que o usuário digitou na tela.
        if comissao_porcentagem > 0:
            product_defaults["comissao_porcentagem"] = comissao_porcentagem
        if comissao_valor > 0:
            product_defaults["comissao_valor"] = comissao_valor
        if str(dados.get("descricao") or "").strip():
            product_defaults["descricao"] = str(dados["descricao"]).strip()[:5000]
        if dados.get("vendas_count") not in (None, ""):
            try:
                sales_count = int(dados["vendas_count"])
                if sales_count >= 0:
                    product_defaults["vendas_count"] = sales_count
            except (TypeError, ValueError):
                pass
        produto, _ = Produto.objects.update_or_create(
            owner_id=owner_id,
            url_produto=url_produto,
            defaults=product_defaults,
        )
        afiliado, _ = Afiliado.objects.update_or_create(
            produto=produto,
            defaults={"link_afiliado": link, "status": status},
        )

        # Só existe proveniência quando há proprietário identificável.
        # A URL do produto é a mesma identidade estável usada pelo modelo.
        if produto.owner_id:
            platform = slugify(produto.marketplace or "")[:80]
            record_provenance(
                produto,
                user=produto.owner,
                source_system="collector_catalog",
                platform=platform,
                entity_type="product",
                deduplication_key=build_deduplication_key(url_produto=produto.url_produto),
                source_reference=produto.url_produto[:500],
                payload={
                    "marketplace": produto.marketplace,
                    "categoria": produto.categoria,
                    "nome": produto.nome,
                    "preco_atual": str(produto.preco_atual or ""),
                },
            )
            if link:
                record_provenance(
                    afiliado,
                    user=produto.owner,
                    source_system="affiliate_link_capture",
                    platform=platform,
                    entity_type="affiliate_link",
                    deduplication_key=build_deduplication_key(product_id=produto.pk, relation="affiliate_link"),
                    source_reference=f"core.Afiliado:{afiliado.pk}",
                    payload={"link_afiliado": link, "status": status},
                )
                create_data_relationship(
                    produto,
                    afiliado,
                    user=produto.owner,
                    relationship_type="product_link",
                    match_method="internal_fk",
                    evidence_reference=f"core.Afiliado.produto_id={produto.pk}",
                )

        if preco_atual is not None:
            HistoricoPreco.objects.create(produto=produto, preco=preco_atual)
        if execucao_id:
            Execucao.objects.filter(pk=execucao_id).update(
                produtos_processados=numero or 0,
            )
    return produto


def finalizar_execucao(execucao_id, estado, erro=""):
    if not execucao_id:
        return
    Execucao.objects.filter(pk=execucao_id).update(
        estado=estado, erro=erro or "", fim=timezone.now()
    )


def obter_progresso_coleta(owner_id, tipo_alvo, alvo, marketplace="MAGALU", recente_horas=12):
    """Retorna cursor recente do alvo; progresso antigo reinicia na página 1."""
    if not owner_id or not alvo:
        return {"pagina": 1, "familias_recentes": [], "retomado": False}

    progresso = ProgressoColeta.objects.filter(
        owner_id=owner_id,
        marketplace=marketplace,
        tipo_alvo=tipo_alvo,
        alvo=alvo,
    ).first()

    if not progresso:
        return {"pagina": 1, "familias_recentes": [], "retomado": False}

    limite = timezone.now() - timedelta(hours=recente_horas)
    if progresso.atualizado_em < limite:
        return {"pagina": 1, "familias_recentes": [], "retomado": False}

    return {
        "pagina": max(1, int(progresso.proxima_pagina or 1)),
        "familias_recentes": list(progresso.familias_recentes or []),
        "retomado": True,
    }


def salvar_progresso_coleta(owner_id, tipo_alvo, alvo, proxima_pagina, familias_recentes=None, marketplace="MAGALU"):
    if not owner_id or not alvo:
        return
    defaults = {"proxima_pagina": max(1, int(proxima_pagina or 1))}
    if familias_recentes is not None:
        defaults["familias_recentes"] = list(familias_recentes)[-8:]
    ProgressoColeta.objects.update_or_create(
        owner_id=owner_id,
        marketplace=marketplace,
        tipo_alvo=tipo_alvo,
        alvo=alvo,
        defaults=defaults,
    )
