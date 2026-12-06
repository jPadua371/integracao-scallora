"""Atualiza a comissão real dos produtos Magalu lendo o selo do Parceiro Magalu.

Abre (ou reaproveita) o Chrome de depuração do coletor, que guarda o login do
influenciador, visita a página de cada produto e lê o selo verde de comissão.
Não gera links nem clica em nada: só lê a página.

    python manage.py atualizar_comissoes_magalu --email voce@exemplo.com
    python manage.py atualizar_comissoes_magalu --email voce@exemplo.com --limite 20 --dry-run
"""

import time
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from core.models import Produto


class Command(BaseCommand):
    help = "Lê a comissão real (selo do Parceiro Magalu) dos produtos Magalu do usuário."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True, help="E-mail do dono dos produtos.")
        parser.add_argument("--limite", type=int, default=0, help="Máximo de produtos (0 = todos).")
        parser.add_argument("--dry-run", action="store_true", help="Só mostra, não grava.")
        parser.add_argument("--pausa", type=float, default=1.5, help="Segundos entre produtos.")

    def handle(self, *args, **opts):
        User = get_user_model()
        user = User.objects.filter(email__iexact=opts["email"]).first()
        if not user:
            raise CommandError(f"Usuário {opts['email']} não encontrado.")

        produtos = Produto.objects.filter(owner=user, marketplace__iexact="MAGALU").exclude(url_produto="").order_by("-id")
        if opts["limite"]:
            produtos = produtos[: opts["limite"]]
        produtos = list(produtos)
        if not produtos:
            self.stdout.write("Nenhum produto Magalu para atualizar.")
            return

        # Imports tardios: Selenium só é necessário quando o comando roda de verdade.
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from magalu_bot import bot
        from magalu_bot.automacao.afiliados import (
            _capturar_precos,
            _normalizar_valor_monetario,
            capturar_comissao_parceiro,
        )
        from magalu_bot.config.config import CHROME_DEBUGGER

        bot.iniciar_chrome_se_necessario()
        options = Options()
        options.add_experimental_option("debuggerAddress", CHROME_DEBUGGER)
        driver = webdriver.Chrome(options=options)

        lidos = sem_selo = 0
        try:
            if not bot.verificar_login(driver):
                raise CommandError(
                    "O Chrome do coletor não está logado no Parceiro Magalu. Faça login nele e rode de novo."
                )

            for i, produto in enumerate(produtos, start=1):
                try:
                    driver.get(produto.url_produto)
                    time.sleep(1.5)
                    _, preco_texto = _capturar_precos(driver, produto.url_produto)
                    preco_base = preco_texto or (f"R$ {produto.preco_atual}".replace(".", ",") if produto.preco_atual else None)
                    percentual, valor = capturar_comissao_parceiro(driver, preco_base)
                except Exception as erro:  # página fora do ar, timeout etc.
                    self.stdout.write(self.style.WARNING(f"[{i}/{len(produtos)}] erro: {erro} — {produto.nome[:60]}"))
                    continue

                if valor <= 0:
                    sem_selo += 1
                    self.stdout.write(f"[{i}/{len(produtos)}] sem selo de comissão — {produto.nome[:60]}")
                    continue

                lidos += 1
                self.stdout.write(self.style.SUCCESS(
                    f"[{i}/{len(produtos)}] R$ {valor} ({percentual}%) — {produto.nome[:60]}"
                ))
                if not opts["dry_run"]:
                    campos = ["comissao_valor"]
                    produto.comissao_valor = valor
                    preco_lido = _normalizar_valor_monetario(preco_texto) if preco_texto else None
                    if preco_lido and preco_lido > Decimal("0"):
                        # O valor do selo corresponde ao preço de agora: atualiza junto para o % bater.
                        produto.preco_atual = preco_lido
                        campos.append("preco_atual")
                    produto.save(update_fields=campos)
                time.sleep(opts["pausa"])
        finally:
            bot.fechar_chrome_se_necessario()

        if lidos and not opts["dry_run"]:
            from core.recommendations import atualizar_produtos_quentes
            atualizar_produtos_quentes(user, forcar=True)

        self.stdout.write(f"\nComissões lidas: {lidos} · sem selo: {sem_selo} · total: {len(produtos)}")
