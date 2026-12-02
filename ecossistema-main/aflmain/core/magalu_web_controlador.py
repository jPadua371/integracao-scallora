from __future__ import annotations

import json
import re
import threading
import time
from decimal import Decimal
from urllib.parse import quote

import requests
from bs4 import BeautifulSoup
from django.db import close_old_connections
from django.utils import timezone
from django.utils.text import slugify

from .data_provenance import build_deduplication_key, record_provenance
from .models import Afiliado, Execucao, HistoricoPreco, LogExecucao, Produto

DEFAULT_VITRINE_SLUG = "magazinevoce"
BASE_VITRINE_URL = "https://www.magazinevoce.com.br"


def _parse_magalu_price(value) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        cleaned = str(value).strip().replace(",", ".")
        dec = Decimal(cleaned)
        return dec.quantize(Decimal("0.01")) if dec > 0 else None
    except Exception:
        return None


def _resolve_user_vitrine_slug(owner_id: int | None) -> tuple[str, bool]:
    """Retorna (slug_da_vitrine, eh_loja_afiliado_configurada)."""
    if not owner_id:
        return DEFAULT_VITRINE_SLUG, False
    try:
        from integrations.models import MarketplaceConnection
        conn = MarketplaceConnection.objects.filter(
            user_id=owner_id,
            provider="magalu",
            is_active=True,
        ).order_by("-status", "-created_at").first()
        if not conn:
            return DEFAULT_VITRINE_SLUG, False
        creds = conn.get_credentials()
        raw = str(creds.get("affiliate_id") or creds.get("partner_tag") or "").strip()
        slug = re.sub(r"[^a-zA-Z0-9_-]", "", raw)
        if slug and slug.lower() != DEFAULT_VITRINE_SLUG:
            return slug, True
    except Exception:
        pass
    return DEFAULT_VITRINE_SLUG, False


def _extrair_produtos_next_data(html: str, store_slug: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    script = soup.find("script", id="__NEXT_DATA__")
    resultados = []
    urls_vistas = set()

    if script and script.string:
        try:
            nd = json.loads(script.string)
            products = (
                nd.get("props", {})
                .get("pageProps", {})
                .get("data", {})
                .get("search", {})
                .get("products", [])
            )
            for p in products or []:
                if not isinstance(p, dict) or p.get("available") is False:
                    continue
                title = str(p.get("title") or "").strip()
                path = str(p.get("path") or p.get("url") or "").strip()
                if not title or "/p/" not in path:
                    continue
                clean_path = path.split("?")[0].split("#")[0]
                if not clean_path.startswith("/"):
                    clean_path = "/" + clean_path
                full_url = f"{BASE_VITRINE_URL}{clean_path}"
                if full_url in urls_vistas:
                    continue
                urls_vistas.add(full_url)

                price_obj = p.get("price") or {}
                preco_atual = _parse_magalu_price(
                    price_obj.get("bestPrice") or price_obj.get("fullPrice") or price_obj.get("price")
                )
                preco_ref = _parse_magalu_price(price_obj.get("price") or price_obj.get("fullPrice"))
                preco_anterior = preco_ref if (preco_ref and preco_atual and preco_ref > preco_atual) else None

                img = str(p.get("image") or "").strip()
                if img:
                    img = img.replace("{w}", "420").replace("{h}", "420")

                affiliate_url = full_url
                if store_slug != DEFAULT_VITRINE_SLUG and clean_path.startswith(f"/{DEFAULT_VITRINE_SLUG}/"):
                    affiliate_url = f"{BASE_VITRINE_URL}/{store_slug}" + clean_path[len(f"/{DEFAULT_VITRINE_SLUG}"):]

                comissao_raw = (
                    p.get("commissionPercentage")
                    or p.get("commissionRate")
                    or p.get("commission")
                    or p.get("comissao")
                )
                comissao_pct = _parse_magalu_price(comissao_raw)

                resultados.append({
                    "titulo": title,
                    "url": full_url,
                    "affiliate_url": affiliate_url,
                    "preco_atual": preco_atual,
                    "preco_anterior": preco_anterior,
                    "imagem_url": img,
                    "comissao_porcentagem": comissao_pct,
                })
        except Exception:
            pass

    if resultados:
        return resultados

    # Fallback para links /p/ no HTML caso a estrutura __NEXT_DATA__ mude.
    for anchor in soup.select("a[href*='/p/']"):
        href = (anchor.get("href") or "").split("?")[0].split("#")[0].strip()
        if not href:
            continue
        if href.startswith("/"):
            href = f"{BASE_VITRINE_URL}{href}"
        if not href.startswith("http") or href in urls_vistas:
            continue
        urls_vistas.add(href)
        title = anchor.get_text(" ", strip=True)
        if not title:
            img_el = anchor.find("img")
            title = (img_el.get("alt") or "").strip() if img_el else ""
        if not title or len(title) < 4:
            continue
        img_el = anchor.find("img")
        img = (img_el.get("src") or "").strip() if img_el else ""
        resultados.append({
            "titulo": title,
            "url": href,
            "affiliate_url": href,
            "preco_atual": None,
            "preco_anterior": None,
            "imagem_url": img,
        })
    return resultados


class ControladorMagaluWeb:
    def __init__(self):
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self.owner_id: int | None = None
        self.execucao_id: int | None = None
        self._estado = "parado"
        self._erro = ""
        self._pausado = False
        self._parar = False
        self._inicio = None
        self._categorias: list[str] = []
        self._keywords: list[str] = []
        self._processados = 0
        self._links = 0
        self._total = 0

    def esta_executando(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def esta_pausado(self) -> bool:
        return self.esta_executando() and self._estado == "pausado"

    def parada_solicitada(self) -> bool:
        return self.esta_executando() and self._parar

    def status(self) -> dict:
        executando = self.esta_executando()
        estado = self._estado if executando else (self._estado if self._estado in ("finalizado", "erro") else "parado")
        return {
            "sucesso": True,
            "executando": executando,
            "marketplace": "magalu",
            "estado": estado,
            "status": estado,
            "erro": self._erro or None,
            "execucao_id": self.execucao_id,
            "inicio": self._inicio.isoformat() if self._inicio else None,
            "categorias": self._categorias,
            "keywords": self._keywords,
            "progresso": {
                "processados": self._processados,
                "links": self._links,
                "total": self._total,
            },
        }

    def iniciar(
        self,
        categorias_selecionadas: list[str],
        keywords: list[str],
        categorias_loop: list[str] | None = None,
        keywords_loop: list[str] | None = None,
        owner_id: int | None = None,
        run_sync: bool = False,
    ) -> bool:
        with self._lock:
            if self.esta_executando():
                return False
            self.owner_id = owner_id
            self._estado = "iniciando"
            self._erro = ""
            self._pausado = False
            self._parar = False
            self._inicio = timezone.now()
            self._categorias = list(categorias_selecionadas)
            self._keywords = list(keywords)
            self._processados = 0
            self._links = 0
            self._total = (len(categorias_selecionadas) + len(keywords)) * 15

            execucao = Execucao.objects.create(
                owner_id=owner_id,
                estado="EXECUTANDO",
                categorias=self._categorias,
                keywords=self._keywords,
                categorias_loop=list(categorias_loop or []),
                keywords_loop=list(keywords_loop or []),
                produtos_total=self._total,
            )
            self.execucao_id = execucao.pk
            LogExecucao.objects.create(
                execucao=execucao,
                nivel="INFO",
                mensagem="Coleta web Magazine Luiza iniciada.",
            )

            args = (
                execucao.pk,
                owner_id,
                list(categorias_selecionadas),
                list(keywords),
                [] if run_sync else list(categorias_loop or []),
                [] if run_sync else list(keywords_loop or []),
                run_sync,
            )
            if run_sync:
                self._executar(*args)
                return True

            self._thread = threading.Thread(
                target=self._executar,
                args=args,
                daemon=True,
            )
            self._thread.start()
            return True

    def pausar(self) -> bool:
        if not self.esta_executando() or self._pausado:
            return False
        self._pausado = True
        self._estado = "pausado"
        return True

    def retomar(self) -> bool:
        if not self.esta_executando() or not self._pausado:
            return False
        self._pausado = False
        self._estado = "executando"
        return True

    def parar(self) -> bool:
        if not self.esta_executando():
            return False
        self._parar = True
        self._pausado = False
        self._estado = "parando"
        return True

    def _aguardar_se_pausado(self) -> bool:
        while self._pausado and not self._parar:
            time.sleep(0.5)
        return not self._parar

    def _executar(
        self,
        execucao_id: int,
        owner_id: int | None,
        categorias: list[str],
        keywords: list[str],
        categorias_loop: list[str],
        keywords_loop: list[str],
        run_sync: bool = False,
    ):
        if not run_sync:
            close_old_connections()
        execucao = Execucao.objects.get(pk=execucao_id)
        self._estado = "executando"

        def _log(msg: str, nivel: str = "INFO"):
            LogExecucao.objects.create(execucao=execucao, nivel=nivel, mensagem=msg[:2000])

        store_slug, has_affiliate_store = _resolve_user_vitrine_slug(owner_id)
        loop_ativo = bool(categorias_loop or keywords_loop) and not run_sync
        started_at = time.monotonic()
        falhas = 0
        sessao = requests.Session()
        sessao.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
        })

        try:
            while True:
                termos = [(c, c) for c in categorias] + [(k, k) for k in keywords]
                for categoria_nome, termo in termos:
                    if not self._aguardar_se_pausado():
                        break
                    if run_sync and (time.monotonic() - started_at) > 18.0:
                        _log("Tempo limite da coleta síncrona atingido; resultados parciais salvos.", "WARNING")
                        break

                    _log(f"Buscando '{termo}' na Magazine Luiza (vitrine {store_slug})...")
                    termo_url = quote(termo.strip(), safe="")
                    url_busca = f"{BASE_VITRINE_URL}/{store_slug}/busca/{termo_url}/"
                    resultados = []

                    try:
                        resp = sessao.get(url_busca, timeout=15 if run_sync else 25)
                        if resp.status_code == 404 and store_slug != DEFAULT_VITRINE_SLUG:
                            # Loja customizada não encontrada; tenta vitrine padrão preservando prefixo se possível.
                            url_fallback = f"{BASE_VITRINE_URL}/{DEFAULT_VITRINE_SLUG}/busca/{termo_url}/"
                            resp = sessao.get(url_fallback, timeout=15 if run_sync else 25)
                        if resp.status_code != 200:
                            falhas += 1
                            _log(f"Resposta HTTP {resp.status_code} ao buscar '{termo}' na Magalu.", "WARNING")
                            continue
                        resultados = _extrair_produtos_next_data(resp.text, store_slug)
                    except Exception as exc:
                        falhas += 1
                        _log(f"Falha ao consultar '{termo}' na Magalu: {exc}", "WARNING")
                        continue

                    if not resultados:
                        _log(f"Nenhum produto encontrado para '{termo}' na Magazine Luiza.", "WARNING")
                        continue

                    coletados = 0
                    for item in resultados[:15]:
                        if not self._aguardar_se_pausado():
                            break

                        defaults_produto = {
                            "nome": item["titulo"][:500],
                            "marketplace": "MAGALU",
                            "categoria": categoria_nome[:120],
                            "preco_atual": item["preco_atual"],
                            "preco_anterior": item["preco_anterior"],
                            "imagem_url": item["imagem_url"][:3000],
                        }
                        if item.get("comissao_porcentagem") is not None:
                            defaults_produto["comissao_porcentagem"] = item["comissao_porcentagem"]

                        produto, _ = Produto.objects.update_or_create(
                            owner_id=owner_id,
                            url_produto=item["url"][:500],
                            defaults=defaults_produto,
                        )
                        link_afiliado = item["affiliate_url"] if has_affiliate_store else None
                        Afiliado.objects.update_or_create(
                            produto=produto,
                            defaults={
                                "link_afiliado": link_afiliado,
                                "status": "OK" if link_afiliado else "REVISAR",
                            },
                        )
                        if link_afiliado:
                            self._links += 1
                            execucao.links_obtidos = self._links
                        if item["preco_atual"] is not None:
                            HistoricoPreco.objects.create(produto=produto, preco=item["preco_atual"])

                        record_provenance(
                            produto,
                            user=execucao.owner,
                            source_system="web_magazinevoce_nextdata",
                            platform=slugify("MAGALU"),
                            entity_type="product",
                            deduplication_key=build_deduplication_key(url_produto=produto.url_produto),
                            source_reference=produto.url_produto[:500],
                            import_batch_reference=f"execution:{execucao.pk}",
                            payload={"marketplace": "MAGALU", "nome": produto.nome, "categoria": produto.categoria},
                        )

                        coletados += 1
                        self._processados += 1
                        execucao.produtos_processados = self._processados
                        execucao.save(update_fields=["produtos_processados", "links_obtidos"])

                    _log(f"'{termo}': {coletados} produtos coletados na Magazine Luiza.", "OK")

                if self._parar or not loop_ativo:
                    break
                _log("Aguardando próximo ciclo de loop (30s)...")
                for _ in range(60):
                    if self._parar:
                        break
                    time.sleep(0.5)

            if self._processados == 0 and falhas > 0 and not self._parar:
                self._erro = "Não foi possível obter produtos da Magazine Luiza neste momento. Tente novamente ou verifique os logs abaixo."
                self._estado = "erro"
                execucao.estado = "ERRO"
                execucao.erro = self._erro[:5000]
                execucao.fim = timezone.now()
                execucao.save(update_fields=["estado", "erro", "fim"])
                _log(self._erro, "ERROR")
            else:
                estado_final = "PARADO" if self._parar else "FINALIZADO"
                self._estado = estado_final.lower()
                execucao.estado = estado_final
                execucao.fim = timezone.now()
                execucao.save(update_fields=["estado", "fim"])
                _log(f"Coleta Magazine Luiza encerrada ({estado_final}). Total: {self._processados} produtos.")
        except Exception as exc:
            self._erro = str(exc)
            self._estado = "erro"
            execucao.estado = "ERRO"
            execucao.erro = self._erro[:5000]
            execucao.fim = timezone.now()
            execucao.save(update_fields=["estado", "erro", "fim"])
            _log(f"Erro na coleta Magazine Luiza: {self._erro}", "ERROR")
        finally:
            if not run_sync:
                close_old_connections()


controlador_magalu_web = ControladorMagaluWeb()
