from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path

from app.config import Settings
from app.links.catalog import identify_direct_product_marketplace, identify_marketplace, is_http_url
from app.links.product_keys import reference_key
from app.storage.database import Database


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="relay-affiliates-bot",
        description="Capta mensagens do Telegram, republica a origem e tenta converter links de marketplaces.",
    )
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("run", help="inicia o monitoramento em modo terminal")
    sub.add_parser("admin", help="abre o painel administrativo local e inicia o monitoramento automaticamente")

    add = sub.add_parser("add-reference", help="cadastra um link afiliado manual para um produto específico")
    add.add_argument("--marketplace", required=True, help="ex.: shopee, mercadolivre, amazon, aliexpress, magalu")
    add.add_argument("--product-key", help="identificador estável (opcional; se omitido, usa hash exato da URL original)")
    add.add_argument("--original-url", required=True, help="URL original do produto")
    add.add_argument("--affiliate-url", required=True, help="link gerado na sua conta de afiliado")

    sub.add_parser("list-references", help="lista referências manuais cadastradas")
    sub.add_parser("check-config", help="valida a configuração sem conectar ao Telegram")
    return parser


def configure_logging() -> None:
    Path("data").mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(Path("data") / "runtime.log", encoding="utf-8"),
        ],
    )


def main() -> int:
    args = build_parser().parse_args()
    command = args.command or "run"
    settings = Settings.from_env()
    database = Database(settings.database_path)

    if command == "add-reference":
        market = args.marketplace.strip().lower()
        original_market = identify_direct_product_marketplace(args.original_url)
        affiliate_market = identify_marketplace(args.affiliate_url)
        if not is_http_url(args.original_url) or original_market != market:
            print("ERRO: a URL original não pertence ao marketplace informado.")
            return 2
        if not is_http_url(args.affiliate_url) or affiliate_market != market:
            print("ERRO: a URL afiliada precisa pertencer ao mesmo marketplace, usando domínio reconhecido.")
            return 2
        key = args.product_key.strip().upper() if args.product_key else reference_key(market, args.original_url)
        database.add_reference(market, key, args.original_url.strip(), args.affiliate_url.strip())
        print(f"Referência salva: {market} / {key}")
        return 0

    if command == "list-references":
        refs = database.list_references()
        if not refs:
            print("Nenhuma referência cadastrada.")
            return 0
        for ref in refs:
            print(f"{ref['marketplace']} | {ref['product_key']} | {ref['affiliate_url']}")
        return 0

    if command == "check-config":
        errors = settings.validate()
        if errors:
            print("Configuração incompleta:")
            for error in errors:
                print(f" - {error}")
            return 2
        print("Configuração básica válida. Isso não confirma credenciais nem permissões nos chats.")
        return 0

    errors = settings.validate(
        require_routes=(command != "admin"),
        require_telegram_credentials=(command != "admin"),
    )
    if errors:
        print("Configuração incompleta. Copie .env.example para .env e preencha:")
        for error in errors:
            print(f" - {error}")
        return 2

    if command == "admin":
        configure_logging()
        from app.admin.panel import launch_admin_panel

        try:
            launch_admin_panel(settings)
        except Exception as exc:
            print(f"Não foi possível abrir o painel administrativo: {type(exc).__name__}: {exc}")
            return 1
        return 0

    configure_logging()
    from app.telegram.runtime import TelegramRuntime

    try:
        asyncio.run(TelegramRuntime(settings).run())
    except KeyboardInterrupt:
        print("\nMonitoramento encerrado pelo operador.")
        return 0
    except Exception as exc:
        logging.getLogger(__name__).exception("Falha ao iniciar o bot: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
