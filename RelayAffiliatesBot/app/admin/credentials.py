from __future__ import annotations

import json
import os
import re
from dataclasses import replace
from pathlib import Path
from typing import Any

from app.config import Settings


class TelegramCredentialsStore:
    """Persiste localmente apenas os dados de autenticação do leitor Telegram."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def load(self, fallback: Settings) -> dict[str, str]:
        values = {
            "api_id": str(fallback.telegram_api_id or ""),
            "api_hash": fallback.telegram_api_hash,
            "phone": fallback.telegram_phone,
            "conversion_enabled": "true" if fallback.conversion_enabled else "false",
            "affiliate_sub_id": fallback.affiliate_sub_id,
        }
        if not self.path.exists():
            return values
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        values.update({key: str(raw.get(key, values[key])).strip() for key in values})
        return values

    def save(self, values: dict[str, str]) -> None:
        normalized = {key: str(values.get(key, "")).strip() for key in ("api_id", "api_hash", "phone")}
        validate_telegram_credentials(normalized)
        normalized["conversion_enabled"] = str(values.get("conversion_enabled", "true")).lower()
        normalized["affiliate_sub_id"] = str(values.get("affiliate_sub_id", "telegram_relay")).strip()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(json.dumps({"version": 1, **normalized}, indent=2), encoding="utf-8")
        try:
            os.chmod(temporary, 0o600)
        except OSError:
            pass
        temporary.replace(self.path)


def validate_telegram_credentials(values: dict[str, str]) -> None:
    api_id = str(values.get("api_id", "")).strip()
    api_hash = str(values.get("api_hash", "")).strip()
    phone = str(values.get("phone", "")).strip()
    try:
        if int(api_id) <= 0:
            raise ValueError
    except (TypeError, ValueError) as exc:
        raise ValueError("O API ID precisa ser um número inteiro positivo.") from exc
    if not re.fullmatch(r"[a-fA-F0-9]{32}", api_hash):
        raise ValueError("O API Hash precisa conter exatamente 32 caracteres hexadecimais.")
    if not re.fullmatch(r"\+[1-9]\d{7,14}", phone):
        raise ValueError("O telefone deve estar no formato internacional, por exemplo +5511999999999.")


def apply_telegram_credentials(settings: Settings, values: dict[str, str]) -> Settings:
    validate_telegram_credentials(values)
    return replace(
        settings,
        telegram_api_id=int(values["api_id"]),
        telegram_api_hash=values["api_hash"].strip(),
        telegram_phone=values["phone"].strip(),
        conversion_enabled=str(values.get("conversion_enabled", "true")).lower() in {"1", "true", "yes", "sim", "on"},
        affiliate_sub_id=str(values.get("affiliate_sub_id", settings.affiliate_sub_id)).strip() or settings.affiliate_sub_id,
    )
