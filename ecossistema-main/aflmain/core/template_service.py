from __future__ import annotations

from .models import TemplateOferta
from .recommendations import atualizar_produtos_quentes
from .marketing import desconto
from magalu_bot.config.config import CATEGORIAS_PRINCIPAIS

DEFAULTS = {
    "cozinha": [
        "🍳 Achadinho para sua cozinha!",
        "🥘 Uma utilidade que pode facilitar sua rotina na cozinha!",
        "✨ Upgrade simples para deixar a cozinha ainda melhor!",
        "👩‍🍳 Encontramos um item interessante para quem ama praticidade na cozinha!",
        "🛒 Garimpo do dia para sua cozinha — vale conferir!",
    ],
    "quarto": [
        "🛏️ Achadinho para deixar seu quarto ainda mais confortável!",
        "✨ Um detalhe novo para renovar o quarto sem complicação!",
        "🌙 Garimpo perfeito para dar aquele upgrade no quarto!",
        "🏡 Seu cantinho merece esse achado!",
        "🛒 Encontramos algo interessante para transformar o quarto!",
    ],
    "sala": [
        "🛋️ Achadinho para deixar sua sala ainda mais completa!",
        "🏠 Um toque novo para renovar a sala!",
        "✨ Garimpo para quem gosta de casa bonita e prática!",
        "📺 Item interessante para dar um upgrade na sala!",
        "🛒 Achado do dia para o coração da casa!",
    ],
    "banheiro": [
        "🧼 Achadinho útil para organizar e renovar seu banheiro!",
        "✨ Um pequeno upgrade que faz diferença no banheiro!",
        "🚿 Garimpo prático para sua rotina!",
        "🏠 Item útil para deixar o banheiro mais organizado!",
        "🛒 Achado funcional para seu banheiro — confira!",
    ],
    "acessórios": [
        "✨ Aquele acessório que completa tudo apareceu no radar!",
        "🛍️ Achadinho de acessório para conferir agora!",
        "💎 Um detalhe simples que pode fazer diferença!",
        "🎯 Garimpo rápido: acessório interessante no radar!",
        "🔥 Mais um achado para completar seu dia a dia!",
    ],
}


def normalizar_chave(valor):
    return " ".join(str(valor or "").strip().lower().split())


def garantir_templates_nativos(owner):
    categorias = list(CATEGORIAS_PRINCIPAIS.values())
    for categoria in categorias:
        chave = normalizar_chave(categoria)
        chamadas = DEFAULTS.get(chave, [
            f"✨ Achadinho para {categoria}!",
            f"🛒 Garimpo do dia em {categoria}!",
            f"🔥 Item interessante de {categoria} no radar!",
            f"🎯 Seleção especial de {categoria} para conferir!",
            f"💎 Mais um achado de {categoria}!",
        ])
        TemplateOferta.objects.get_or_create(
            owner=owner, tipo="CATEGORIA", chave=chave,
            defaults={"chamadas": chamadas, "nativo": True, "ativo": True},
        )


def keywords_sem_template(owner, keywords):
    faltantes=[]
    for keyword in keywords:
        chave=normalizar_chave(keyword)
        if not chave:
            continue
        template=TemplateOferta.objects.filter(owner=owner, tipo="KEYWORD", chave__iexact=chave).first()
        configurado = bool(template and template.ativo and (template.divulgar_sem_template or template.chamadas))
        if not configurado:
            faltantes.append(chave)
    return faltantes


def garantir_registros_keywords(owner, keywords):
    for keyword in keywords:
        chave=normalizar_chave(keyword)
        if chave:
            TemplateOferta.objects.get_or_create(
                owner=owner, tipo="KEYWORD", chave=chave,
                defaults={"chamadas": [], "ativo": False, "nativo": False},
            )
