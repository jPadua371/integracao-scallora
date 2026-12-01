import os
import re
from decimal import Decimal
from playwright.sync_api import sync_playwright
from django.conf import settings
from core.models import Produto, Afiliado


def _parse_preco(fracao: str, centavos: str) -> Decimal | None:
    if not fracao:
        return None
    limpo = re.sub(r"[^\d]", "", fracao)
    if not limpo:
        return None
    cents = re.sub(r"[^\d]", "", centavos or "00").ljust(2, "0")[:2]
    try:
        return Decimal(f"{limpo}.{cents}")
    except Exception:
        return None


def coletar_mercado_livre(user, categorias: list[dict], limite_por_categoria: int = 15, log_callback=None) -> int:
    """
    Executa a coleta no Mercado Livre para as categorias/palavras-chave informadas
    e salva os produtos no banco associados ao `user`.
    Retorna o total de produtos processados.
    """
    pasta_cache = os.path.join(settings.BASE_DIR, "ml_session_cache")
    os.makedirs(pasta_cache, exist_ok=True)
    total_processados = 0

    def _log(msg: str, level: str = "info"):
        if log_callback:
            log_callback(msg, level)

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=pasta_cache,
            headless=True,  # Em servidor web precisa ser True
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-setuid-sandbox",
            ],
            ignore_default_args=["--enable-automation"],
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            ),
        )
        page = context.pages[0] if context.pages else context.new_page()
        page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

        for cat in categorias:
            nome_cat = cat.get("name") or cat.get("id") or "geral"
            termos = cat.get("keywords") or [nome_cat]

            for termo in termos:
                slug = termo.strip().replace(" ", "-")
                url_busca = f"https://lista.mercadolivre.com.br/{slug}"
                _log(f"Buscando '{termo}' no Mercado Livre...")

                try:
                    page.goto(url_busca, wait_until="domcontentloaded", timeout=30000)
                    page.wait_for_timeout(2500)
                except Exception as exc:
                    _log(f"Falha ao acessar busca '{termo}': {exc}", "warning")
                    continue

                items = page.locator(".ui-search-result, .poly-card, li.ui-search-layout__item").all()
                if not items:
                    _log(f"Nenhum item encontrado para '{termo}' (possível bloqueio ou CAPTCHA).", "warning")
                    continue

                coletados_termo = 0
                for item in items:
                    if coletados_termo >= limite_por_categoria:
                        break
                    try:
                        titulo_elem = item.locator(".ui-search-item__title, .poly-component__title").first
                        titulo = titulo_elem.inner_text().strip() if titulo_elem.count() > 0 else ""

                        link_elem = item.locator("a.ui-search-link, a.poly-component__title").first
                        link = (link_elem.get_attribute("href") or "").split("#")[0].split("?")[0]

                        if not titulo or not link or not link.startswith("http"):
                            continue

                        preco_elem = item.locator(".andes-money-amount__fraction").first
                        fracao = preco_elem.inner_text() if preco_elem.count() > 0 else ""
                        centavos_elem = item.locator(".andes-money-amount__cents").first
                        centavos = centavos_elem.inner_text() if centavos_elem.count() > 0 else "00"
                        preco_atual = _parse_preco(fracao, centavos)

                        img_elem = item.locator("img").first
                        imagem_url = (img_elem.get_attribute("data-src") or img_elem.get_attribute("src") or "").strip()

                        produto, _ = Produto.objects.update_or_create(
                            owner=user,
                            url_produto=link[:500],
                            defaults={
                                "nome": titulo[:500],
                                "marketplace": "MERCADO_LIVRE",
                                "categoria": nome_cat[:120],
                                "preco_atual": preco_atual,
                                "imagem_url": imagem_url[:500] if imagem_url.startswith("http") else "",
                            },
                        )
                        Afiliado.objects.get_or_create(
                            produto=produto,
                            defaults={"link_afiliado": None, "status": "REVISAR"},
                        )
                        coletados_termo += 1
                        total_processados += 1
                    except Exception:
                        continue

                _log(f"'{termo}': {coletados_termo} produtos salvos.", "success")

        context.close()

    return total_processados