from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    telegram_api_id: int
    telegram_api_hash: str
    telegram_phone: str
    source_chats: tuple[str, ...]
    destination_chat: str
    telegram_session_path: Path
    database_path: Path
    admin_password_path: Path
    conversion_enabled: bool
    affiliate_sub_id: str
    shopee_api_enabled: bool
    shopee_app_id: str
    shopee_secret: str
    shopee_sub_ids: tuple[str, ...]
    routing_config_path: Path = Path("data/routing.json")
    telegram_publisher_mode: str = "user"
    telegram_bot_token: str = ""
    affiliate_config_path: Path = Path("data/marketplaces.json")
    telegram_credentials_path: Path = Path("data/telegram_credentials.json")
    posting_preferences_path: Path = Path("data/posting_preferences.json")
    templates_path: Path = Path("data/templates.json")

    @classmethod
    def from_env(cls, env_file: str | Path = ".env") -> "Settings":
        load_dotenv(dotenv_path=env_file, override=False)

        def boolean(name: str, default: bool) -> bool:
            value = os.getenv(name)
            if value is None:
                return default
            return value.strip().lower() in {"1", "true", "yes", "sim", "on"}

        def csv(name: str) -> tuple[str, ...]:
            return tuple(item.strip() for item in os.getenv(name, "").split(",") if item.strip())

        # O painel solicita as credenciais em um modal; um valor legado inválido no
        # .env não deve impedir que o administrador consiga abrir a interface e corrigi-lo.
        try:
            api_id = int(os.getenv("TELEGRAM_API_ID", "0").strip() or "0")
        except ValueError:
            api_id = 0

        return cls(
            telegram_api_id=api_id,
            telegram_api_hash=os.getenv("TELEGRAM_API_HASH", "").strip(),
            telegram_phone=os.getenv("TELEGRAM_PHONE", "").strip(),
            source_chats=csv("TELEGRAM_SOURCE_CHATS"),
            destination_chat=os.getenv("TELEGRAM_DESTINATION_CHAT", "").strip(),
            telegram_session_path=Path(os.getenv("TELEGRAM_SESSION_PATH", "data/relay_user")),
            database_path=Path(os.getenv("DATABASE_PATH", "data/relay.sqlite3")),
            admin_password_path=Path(os.getenv("ADMIN_PASSWORD_FILE", "data/admin_password.json")),
            conversion_enabled=boolean("AFFILIATE_CONVERSION_ENABLED", True),
            affiliate_sub_id=os.getenv("AFFILIATE_SUB_ID", "telegram_relay").strip(),
            shopee_api_enabled=boolean("SHOPEE_API_ENABLED", False),
            shopee_app_id=os.getenv("SHOPEE_APP_ID", "").strip(),
            shopee_secret=os.getenv("SHOPEE_SECRET", "").strip(),
            shopee_sub_ids=csv("SHOPEE_SUB_IDS"),
            routing_config_path=Path(os.getenv("TELEGRAM_ROUTING_FILE", "data/routing.json")),
            telegram_publisher_mode=os.getenv("TELEGRAM_PUBLISHER_MODE", "user").strip().lower(),
            telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
            affiliate_config_path=Path(os.getenv("AFFILIATE_CONFIG_FILE", "data/marketplaces.json")),
            telegram_credentials_path=Path(os.getenv("TELEGRAM_CREDENTIALS_FILE", "data/telegram_credentials.json")),
            posting_preferences_path=Path(os.getenv("POSTING_PREFERENCES_FILE", "data/posting_preferences.json")),
            templates_path=Path(os.getenv("OFFER_TEMPLATES_FILE", "data/templates.json")),
        )

    def validate(self, require_routes: bool = True, require_telegram_credentials: bool = True) -> list[str]:
        errors: list[str] = []
        if require_telegram_credentials:
            if self.telegram_api_id <= 0:
                errors.append("TELEGRAM_API_ID não foi configurado ou não é válido.")
            if len(self.telegram_api_hash) != 32:
                errors.append("TELEGRAM_API_HASH precisa conter os 32 caracteres do API Hash.")
            if not self.telegram_phone.startswith("+") or not self.telegram_phone[1:].isdigit():
                errors.append("TELEGRAM_PHONE deve estar no formato internacional (ex.: +5511999999999).")
        if self.routing_config_path.exists():
            try:
                from app.routing import RoutingConfigStore
                route_config = RoutingConfigStore(self.routing_config_path).load(self)
                if require_routes:
                    errors.extend(route_config.validate())
            except Exception as exc:
                if require_routes:
                    errors.append(f"Arquivo de roteamento inválido ({self.routing_config_path}): {exc}")
        elif require_routes:
            if not self.source_chats:
                errors.append("Configure origens no painel ou TELEGRAM_SOURCE_CHATS.")
            if not self.destination_chat:
                errors.append("Configure destinos no painel ou TELEGRAM_DESTINATION_CHAT.")
            if self.telegram_publisher_mode not in {"user", "bot"}:
                errors.append("TELEGRAM_PUBLISHER_MODE deve ser user ou bot.")
            if self.telegram_publisher_mode == "bot":
                from app.routing import _looks_like_bot_token
                if not _looks_like_bot_token(self.telegram_bot_token):
                    errors.append("TELEGRAM_BOT_TOKEN precisa ser o token completo do BotFather; o ID sozinho não autentica.")
        return errors
