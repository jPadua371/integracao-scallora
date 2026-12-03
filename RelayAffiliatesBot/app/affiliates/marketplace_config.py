from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

MARKETPLACES: tuple[tuple[str, str], ...] = (
    ("shopee", "Shopee"),
    ("mercadolivre", "Mercado Livre"),
    ("amazon", "Amazon"),
    ("aliexpress", "AliExpress"),
    ("magalu", "Magalu"),
    ("shein", "Shein"),
    ("temu", "Temu"),
    ("casas_bahia", "Casas Bahia"),
    ("ponto", "Ponto"),
    ("extra", "Extra"),
    ("carrefour", "Carrefour"),
    ("kabum", "KaBuM"),
    ("americanas", "Americanas"),
    ("netshoes", "Netshoes"),
    ("fastshop", "Fast Shop"),
)

MARKETPLACE_LABELS = dict(MARKETPLACES)


def default_marketplace_config(settings: Any | None = None) -> dict[str, dict[str, Any]]:
    config: dict[str, dict[str, Any]] = {
        marketplace: {"mode": "manual"} for marketplace, _label in MARKETPLACES
    }
    config["shopee"] = {
        "mode": "api_then_manual" if settings and settings.shopee_api_enabled else "manual",
        "app_id": getattr(settings, "shopee_app_id", "") if settings else "",
        "secret": getattr(settings, "shopee_secret", "") if settings else "",
        "sub_ids": list(getattr(settings, "shopee_sub_ids", ())) if settings else [],
    }
    config["amazon"] = {"mode": "manual", "tracking_tag": ""}
    return config


class MarketplaceConfigStore:
    """Configuração por marketplace; arquivos gravados somente na pasta privada data/."""

    def __init__(self, path: str | Path, settings: Any | None = None) -> None:
        self.path = Path(path)
        self.settings = settings

    def load(self) -> dict[str, dict[str, Any]]:
        config = default_marketplace_config(self.settings)
        if not self.path.exists():
            return config
        payload = json.loads(self.path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict) or not isinstance(payload.get("marketplaces", {}), dict):
            raise ValueError("O arquivo de marketplaces deve conter um objeto 'marketplaces'.")
        for marketplace, values in payload.get("marketplaces", {}).items():
            if marketplace not in config or not isinstance(values, dict):
                continue
            config[marketplace].update(values)
        return config

    def save_marketplace(self, marketplace: str, values: dict[str, Any]) -> dict[str, Any]:
        if marketplace not in MARKETPLACE_LABELS:
            raise ValueError(f"Marketplace desconhecido: {marketplace}")
        current = self.load()
        mode = str(values.get("mode", "manual")).strip()
        allowed = {"manual", "disabled"}
        if marketplace == "shopee":
            allowed.add("api_then_manual")
        if marketplace == "amazon":
            allowed.add("tag_then_manual")
        if mode not in allowed:
            raise ValueError(f"Modo de conversão inválido para {MARKETPLACE_LABELS[marketplace]}.")

        normalized: dict[str, Any] = {"mode": mode}
        if marketplace == "shopee":
            normalized.update(
                app_id=str(values.get("app_id", "")).strip(),
                secret=str(values.get("secret", "")).strip(),
                sub_ids=[item.strip()[:50] for item in str(values.get("sub_ids", "")).split(",") if item.strip()][:5],
            )
            if mode == "api_then_manual" and not (normalized["app_id"] and normalized["secret"]):
                raise ValueError("Para usar a API Shopee, informe App ID e Secret liberados para sua conta.")
        elif marketplace == "amazon":
            normalized["tracking_tag"] = str(values.get("tracking_tag", "")).strip()
            if mode == "tag_then_manual" and not normalized["tracking_tag"]:
                raise ValueError("Informe sua ID de rastreamento/tag dos Associados Amazon.")
            if any(char.isspace() for char in normalized["tracking_tag"]):
                raise ValueError("A tag Amazon não pode conter espaços.")

        current[marketplace] = normalized
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(
            json.dumps({"version": 1, "marketplaces": current}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        try:
            os.chmod(temporary, 0o600)
        except OSError:
            pass
        temporary.replace(self.path)
        return current[marketplace]
