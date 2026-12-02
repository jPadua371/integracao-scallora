from __future__ import annotations

import os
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


def _parse_api_price(value) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value)).quantize(Decimal("0.01"))
    except Exception:
        return None


def _buscar_via_api_oauth(sessao: requests.Session, termo: str, owner_id: int | None) -> list[dict] | None:
    if not owner_id:
        return None
    try:
        from integrations.models import MarketplaceConnection
        conn = MarketplaceConnection.objects.filter(
            user_id=owner_id,
            provider="mercado_livre",
            status="connected",
            is_active=True,
        ).first()
        token = conn.get_access_token() if conn else ""
    except Exception:
        return None
    if not token:
        return None

    resp = sessao.get(
        "https://api.mercadolibre.com/sites/MLB/search",
        params={"q": termo, "limit": 15},
        headers={"Authorization": f"Bearer {token}"},
        timeout=20,
    )
    if resp.status_code != 200:
        return None
    payload = resp.json() if resp.content else {}
    resultados = []
    for item in payload.get("results") or []:
        url = (item.get("permalink") or "").split("#")[0].split("?")[0].strip()
        titulo = (item.get("title") or "").strip()
        if not url or not titulo:
            continue
        thumb = (item.get("thumbnail") or "").strip()
        if thumb.startswith("http://"):
            thumb = "https://" + thumb[len("http://"):]
        thumb = re.sub(r"-[IVSTN]\.(jpg|jpeg|png|webp)(\?.*)?$", r"-O.\1\2", thumb, flags=re.IGNORECASE)
        resultados.append({
            "titulo": titulo,
            "url": url,
            "preco_atual": _parse_api_price(item.get("price")),
            "preco_anterior": _parse_api_price(item.get("original_price")),
            "imagem_url": thumb,
        })
    return resultados


def _parse_preco(fracao: str, centavos: str = "00") -> Decimal | None:
    limpo = re.sub(r"[^\d]", "", fracao or "")
    if not limpo:
        return None
    cents = re.sub(r"[^\d]", "", centavos or "00").ljust(2, "0")[:2]
    try:
        return Decimal(f"{limpo}.{cents}")
    except Exception:
        return None


def _extrair_url_imagem_card(card) -> str:
    img_el = card.select_one(
        "img.poly-component__picture, img.ui-search-result-image__element, img"
    )
    if not img_el:
        return ""

    candidatos = [
        img_el.get("data-src"),
        img_el.get("src"),
    ]

    for attr_set in ("data-srcset", "srcset"):
        raw_set = (img_el.get(attr_set) or "").strip()
        if raw_set:
            primeira = raw_set.split(",")[0].strip().split(" ")[0]
            candidatos.append(primeira)

    for url in candidatos:
        u = (url or "").strip()
        if not u or u.startswith("data:"):
            continue
        if u.startswith("//"):
            u = "https:" + u
        if u.startswith("http://"):
            u = "https://" + u[len("http://"):]
        if u.startswith("https://"):
            # Normaliza sufixo de thumbnail do Mercado Livre (-I, -V, -S, -T, -N) para alta resolução (-O)
            u = re.sub(
                r"-[IVSTN]\.(jpg|jpeg|png|webp)(\?.*)?$",
                r"-O.\1\2",
                u,
                flags=re.IGNORECASE,
            )
            return u

    return ""


def _extrair_cards_html(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("li.ui-search-layout__item, div.poly-card, div.ui-search-result__wrapper")
    resultados = []
    urls_vistas = set()

    for card in cards:
        link_el = card.select_one(
            "a.poly-component__title, a.ui-search-link, a.ui-search-item__group__element"
        )
        if not link_el:
            continue

        href = (link_el.get("href") or "").split("#")[0].split("?")[0].strip()
        if not href.startswith("http") or href in urls_vistas:
            continue
        urls_vistas.add(href)

        titulo = link_el.get_text(" ", strip=True)
        if not titulo:
            titulo_el = card.select_one(".poly-component__title, .ui-search-item__title")
            titulo = titulo_el.get_text(" ", strip=True) if titulo_el else ""
        if not titulo:
            continue

        # Preço atual (ignora blocos riscados de preço anterior)
        preco_atual = None
        bloco_atual = card.select_one(".poly-price__current, .ui-search-price__second-line") or card
        frac_el = bloco_atual.select_one(".andes-money-amount__fraction")
        cents_el = bloco_atual.select_one(".andes-money-amount__cents")
        if frac_el:
            preco_atual = _parse_preco(
                frac_el.get_text(strip=True),
                cents_el.get_text(strip=True) if cents_el else "00",
            )

        # Preço anterior (riscado)
        preco_anterior = None
        bloco_ant = card.select_one("s.andes-money-amount, .andes-money-amount--previous")
        if bloco_ant:
            ant_frac = bloco_ant.select_one(".andes-money-amount__fraction")
            ant_cents = bloco_ant.select_one(".andes-money-amount__cents")
            if ant_frac:
                preco_anterior = _parse_preco(
                    ant_frac.get_text(strip=True),
                    ant_cents.get_text(strip=True) if ant_cents else "00",
                )

        imagem_url = _extrair_url_imagem_card(card)

        resultados.append({
            "titulo": titulo,
            "url": href,
            "preco_atual": preco_atual,
            "preco_anterior": preco_anterior,
            "imagem_url": imagem_url,
        })

    return resultados


class ControladorMercadoLivre:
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
            "marketplace": "mercadolivre",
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
                mensagem="Coleta web do Mercado Livre iniciada.",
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

        loop_ativo = bool(categorias_loop or keywords_loop) and not run_sync
        started_at = time.monotonic()
        bloqueios = 0
        sessao = requests.Session()
        sessao.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
            "Referer": "https://www.mercadolivre.com.br/",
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

                    _log(f"Buscando '{termo}' no Mercado Livre...")
                    resultados = _buscar_via_api_oauth(sessao, termo, owner_id)
                    if not resultados:
                        slug = quote(termo.strip().replace(" ", "-"))
                        url_busca = f"https://lista.mercadolivre.com.br/{slug}"
                        try:
                            resp = sessao.get(url_busca, timeout=12 if run_sync else 25)
                            if resp.status_code != 200:
                                bloqueios += 1
                                _log(f"Resposta HTTP {resp.status_code} ao buscar '{termo}'.", "WARNING")
                                continue
                            if "suspicious-traffic-frontend" in resp.text or "account-verification" in resp.text:
                                bloqueios += 1
                                _log(
                                    f"Mercado Livre exibiu desafio anti-bot ao buscar '{termo}'. Conecte sua conta em Configurações > Integrações para usar a API oficial.",
                                    "ERROR",
                                )
                                continue
                            resultados = _extrair_cards_html(resp.text)
                        except Exception as exc:
                            bloqueios += 1
                            _log(f"Falha na requisição para '{termo}': {exc}", "WARNING")
                            continue

                    if not resultados:
                        _log(f"Nenhum card extraído para '{termo}'.", "WARNING")
                        continue

                    coletados = 0
                    for item in resultados[:15]:
                        if not self._aguardar_se_pausado():
                            break

                        produto, _ = Produto.objects.update_or_create(
                            owner_id=owner_id,
                            url_produto=item["url"][:500],
                            defaults={
                                "nome": item["titulo"][:500],
                                "marketplace": "MERCADO_LIVRE",
                                "categoria": categoria_nome[:120],
                                "preco_atual": item["preco_atual"],
                                "preco_anterior": item["preco_anterior"],
                                "imagem_url": item["imagem_url"][:3000],
                            },
                        )
                        Afiliado.objects.get_or_create(
                            produto=produto,
                            defaults={"link_afiliado": None, "status": "REVISAR"},
                        )
                        if item["preco_atual"] is not None:
                            HistoricoPreco.objects.create(produto=produto, preco=item["preco_atual"])

                        record_provenance(
                            produto,
                            user=execucao.owner,
                            source_system="web_mercadolivre_html",
                            platform=slugify("MERCADO_LIVRE"),
                            entity_type="product",
                            deduplication_key=build_deduplication_key(url_produto=produto.url_produto),
                            source_reference=produto.url_produto[:500],
                            import_batch_reference=f"execution:{execucao.pk}",
                            payload={"marketplace": "MERCADO_LIVRE", "nome": produto.nome, "categoria": produto.categoria},
                        )

                        coletados += 1
                        self._processados += 1
                        execucao.produtos_processados = self._processados
                        execucao.save(update_fields=["produtos_processados"])

                    _log(f"'{termo}': {coletados} produtos coletados no Mercado Livre.", "OK")

                if self._parar or not loop_ativo:
                    break
                _log("Aguardando próximo ciclo de loop (30s)...")
                for _ in range(60):
                    if self._parar:
                        break
                    time.sleep(0.5)

            if self._processados == 0 and bloqueios > 0 and not self._parar:
                self._erro = (
                    "O Mercado Livre bloqueou a busca anônima (desafio anti-bot). "
                    "Conecte sua conta do Mercado Livre em Configurações > Integrações ou execute a coleta localmente."
                )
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
                _log(f"Coleta Mercado Livre encerrada ({estado_final}). Total: {self._processados} produtos.")
        except Exception as exc:
            self._erro = str(exc)
            self._estado = "erro"
            execucao.estado = "ERRO"
            execucao.erro = self._erro[:5000]
            execucao.fim = timezone.now()
            execucao.save(update_fields=["estado", "erro", "fim"])
            _log(f"Erro na coleta Mercado Livre: {self._erro}", "ERROR")
        finally:
            if not run_sync:
                close_old_connections()


controlador_ml = ControladorMercadoLivre()