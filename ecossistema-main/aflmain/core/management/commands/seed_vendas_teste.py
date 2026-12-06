"""Cria (ou apaga) vendas FALSAS de teste para conferir dashboard e termômetro.

Usa produtos Magalu reais do usuário (preço e comissão lidos na coleta) e grava:
- N comissões aprovadas (financeiro.Commission) neste mês, com pedido TESTE-*;
- despesas de exemplo (financeiro.Expense) com descrição "[TESTE] ...";
- cliques diários (cpa.PerformanceRecord) numa campanha "[TESTE] ...".

Tudo é marcado com a origem "teste_seed" para sair inteiro com --limpar.

    python manage.py seed_vendas_teste --email voce@exemplo.com --vendas 10
    python manage.py seed_vendas_teste --email voce@exemplo.com --limpar
"""

import random
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from core.models import Produto

SOURCE = "teste_seed"
PREFIX = "[TESTE]"
CENT = Decimal("0.01")


class Command(BaseCommand):
    help = "Cria ou remove vendas falsas de teste (comissões, despesas e cliques)."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--vendas", type=int, default=10)
        parser.add_argument("--despesa", type=Decimal, default=Decimal("150.00"), help="Total de despesas do mês (R$).")
        parser.add_argument("--limpar", action="store_true", help="Remove todos os dados de teste.")

    def handle(self, *args, **opts):
        from cpa.models import Campaign as CpaCampaign, PerformanceRecord
        from financeiro.models import Commission, Expense, Marketplace, Product

        user = get_user_model().objects.filter(email__iexact=opts["email"]).first()
        if not user:
            raise CommandError(f"Usuário {opts['email']} não encontrado.")

        with transaction.atomic():
            removed = (
                Commission.objects.filter(user=user, source=SOURCE).delete()[0]
                + Expense.objects.filter(user=user, description__startswith=PREFIX).delete()[0]
                + PerformanceRecord.objects.filter(user=user, source=SOURCE).delete()[0]
                + CpaCampaign.objects.filter(user=user, name__startswith=PREFIX).delete()[0]
            )
            # Produtos financeiros de teste só saem se nada mais apontar para eles.
            for prod in Product.objects.filter(user=user, external_id__startswith="teste-"):
                if not prod.commission_set.exists() and not prod.expense_set.exists():
                    prod.delete()
                    removed += 1
        if opts["limpar"]:
            self.stdout.write(self.style.SUCCESS(f"Dados de teste removidos ({removed} registros)."))
            return

        from core.recommendations import estimate_commission_per_sale

        # Comissão real lida do selo; sem ela, a mesma estimativa que a tela mostra.
        produtos = []
        for p in Produto.objects.filter(owner=user, marketplace__iexact="MAGALU", preco_atual__gt=0).order_by("-comissao_valor", "-id")[:40]:
            valor, _ = estimate_commission_per_sale(p)
            if valor and valor > 0:
                p.comissao_teste = valor
                produtos.append(p)
        if not produtos:
            raise CommandError("Nenhum produto Magalu com preço e comissão para usar nas vendas de teste.")

        rng = random.Random(42)
        hoje = timezone.localdate()
        inicio_mes = hoje.replace(day=1)
        dias_mes = (hoje - inicio_mes).days + 1

        with transaction.atomic():
            mkt, _ = Marketplace.objects.get_or_create(user=user, name="Magalu")
            total_comissao = Decimal("0")
            for i in range(opts["vendas"]):
                p = rng.choice(produtos)
                prod, _ = Product.objects.get_or_create(
                    user=user,
                    external_id=f"teste-{p.pk}",
                    defaults={"marketplace": mkt, "name": p.nome[:180], "url": p.url_produto[:200], "category": p.categoria or ""},
                )
                dia = inicio_mes + timedelta(days=rng.randrange(dias_mes))
                comissao = Decimal(p.comissao_teste).quantize(CENT, rounding=ROUND_HALF_UP)
                Commission.objects.create(
                    user=user,
                    order_id=f"TESTE-{hoje:%Y%m}-{i + 1:03d}",
                    marketplace=mkt,
                    product=prod,
                    order_date=dia,
                    commission_date=dia,
                    approved_at=timezone.now(),
                    sale_value=Decimal(p.preco_atual).quantize(CENT),
                    amount=comissao,
                    status="approved",
                    source=SOURCE,
                )
                total_comissao += comissao

            # Despesa dividida entre os produtos vendidos (impulsionamento de cada post):
            # o ranking "Melhor Produto" exige despesa vinculada a cada produto.
            despesa = opts["despesa"].quantize(CENT)
            vendidos = list(Product.objects.filter(user=user, external_id__startswith="teste-"))
            parte = (despesa / len(vendidos)).quantize(CENT)
            for idx, prod in enumerate(vendidos):
                valor = despesa - parte * (len(vendidos) - 1) if idx == len(vendidos) - 1 else parte
                Expense.objects.create(
                    user=user, description=f"{PREFIX} Impulsionamento · {prod.name[:120]}", amount=valor,
                    date=inicio_mes, category="trafego", marketplace=mkt, product=prod,
                )

            campanha = CpaCampaign.objects.create(user=user, name=f"{PREFIX} Divulgação Magalu", notes="Dados falsos de teste.")
            vendas_por_dia = {}
            for c in Commission.objects.filter(user=user, source=SOURCE):
                vendas_por_dia[c.commission_date] = vendas_por_dia.get(c.commission_date, 0) + 1
            total_cliques = 0
            for d in range(dias_mes):
                dia = inicio_mes + timedelta(days=d)
                cliques = rng.randint(35, 90) + 25 * vendas_por_dia.get(dia, 0)
                total_cliques += cliques
                PerformanceRecord.objects.create(
                    user=user, campaign=campanha, date=dia, spend=Decimal("0"), clicks=cliques,
                    conversions=vendas_por_dia.get(dia, 0), source=SOURCE, external_id=f"teste-{dia.isoformat()}",
                )

        self.stdout.write(self.style.SUCCESS(
            f"{opts['vendas']} vendas de teste · comissão total R$ {total_comissao} · "
            f"despesas R$ {despesa} · {total_cliques} cliques ({inicio_mes:%d/%m} a {hoje:%d/%m})."
        ))
        self.stdout.write("Para remover: python manage.py seed_vendas_teste --email ... --limpar")
