from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class RoutingConfig:
    sources: tuple[str, ...]
    destinations: tuple[str, ...]
    routes: dict[str, tuple[str, ...]]
    publisher_mode: str = "user"
    bot_token: str = ""
    category_mode: bool = False
    source_categories: dict[str, tuple[str, ...]] = field(default_factory=dict)
    enabled_categories: tuple[str, ...] = ()
    destination_names: dict[str, str] = field(default_factory=dict)
    destination_categories: dict[str, tuple[str, ...]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.category_mode:
            return
        enabled = set(self.enabled_categories)
        source_to_categories: dict[str, set[str]] = {}
        for category, entries in self.source_categories.items():
            if category not in enabled:
                continue
            for source in entries:
                source_to_categories.setdefault(source, set()).add(category)
        active_sources = tuple(source_to_categories)
        computed_routes: dict[str, tuple[str, ...]] = {}
        for source, categories in source_to_categories.items():
            targets = tuple(
                destination for destination in self.destinations
                if categories.intersection(self.destination_categories.get(destination, ()))
            )
            computed_routes[source] = targets
        object.__setattr__(self, "sources", active_sources)
        object.__setattr__(self, "routes", computed_routes)

    def category_for_source(self, source: str) -> str:
        if self.category_mode:
            for category in self.enabled_categories:
                if source in self.source_categories.get(category, ()):
                    return category
        return "acessorios"

    def validate(self) -> list[str]:
        errors: list[str] = []
        if not self.sources:
            errors.append("Adicione pelo menos uma origem.")
        if not self.destinations:
            errors.append("Adicione pelo menos um destino.")
        if self.publisher_mode not in {"user", "bot"}:
            errors.append("Modo de publicação inválido: use 'user' ou 'bot'.")
        if self.publisher_mode == "bot" and not _looks_like_bot_token(self.bot_token):
            errors.append(
                "O modo Bot API exige o token completo do BotFather (formato numérico:segredo); "
                "o ID numérico do bot sozinho não autentica."
            )

        if len(set(self.sources)) != len(self.sources):
            errors.append("Há origens duplicadas na lista de canais/grupos.")
        if len(set(self.destinations)) != len(self.destinations):
            errors.append("Há destinos duplicados na lista de canais/grupos.")

        if self.category_mode:
            category_keys = set(self.source_categories)
            source_membership: dict[str, str] = {}
            for category, entries in self.source_categories.items():
                for source in entries:
                    previous = source_membership.get(source)
                    if previous and previous != category:
                        errors.append(
                            f"A origem {source} está cadastrada em mais de uma categoria ({previous}, {category})."
                        )
                    source_membership[source] = category
            if not self.enabled_categories:
                errors.append("Ative pelo menos uma categoria de origem.")
            for category in self.enabled_categories:
                if category not in category_keys:
                    errors.append(f"Categoria ativa sem configuração: {category}.")
                elif not self.source_categories.get(category):
                    errors.append(f"A categoria {category} está ativa, mas não possui origens cadastradas.")
            for destination in self.destinations:
                if not self.destination_categories.get(destination):
                    errors.append(f"O destino {destination} não está associado a nenhuma categoria.")
            if self.destination_categories:
                unknown_categories = {
                    category for values in self.destination_categories.values() for category in values
                    if category not in category_keys
                }
                if unknown_categories:
                    errors.append("Destinos usam categorias inexistentes: " + ", ".join(sorted(unknown_categories)))

        source_set = set(self.sources)
        destination_set = set(self.destinations)
        for source in self.sources:
            targets = self.routes.get(source, ())
            if not targets:
                errors.append(f"A origem {source} não possui destino associado.")
                continue
            unknown = [target for target in targets if target not in destination_set]
            if unknown:
                errors.append(f"A origem {source} aponta para destino(s) não cadastrado(s): {', '.join(unknown)}.")
        unknown_sources = [source for source in self.routes if source not in source_set]
        if unknown_sources:
            errors.append(f"Há regra(s) para origem(ns) não cadastrada(s): {', '.join(unknown_sources)}.")
        return errors


def _looks_like_bot_token(value: str) -> bool:
    if not value or ":" not in value:
        return False
    bot_id, secret = value.split(":", 1)
    return bot_id.isdigit() and len(secret) >= 20


def _clean_lines(values: list[str] | tuple[str, ...]) -> tuple[str, ...]:
    result: list[str] = []
    seen: set[str] = set()
    for item in values:
        value = item.strip()
        if value and value not in seen:
            result.append(value)
            seen.add(value)
    return tuple(result)


def parse_route_lines(text: str) -> dict[str, tuple[str, ...]]:
    routes: dict[str, tuple[str, ...]] = {}
    for line_number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "->" not in line:
            raise ValueError(f"Linha {line_number}: use o formato @origem -> @destino1, @destino2.")
        source, targets_raw = line.split("->", 1)
        source = source.strip()
        targets = _clean_lines(tuple(targets_raw.split(",")))
        if not source or not targets:
            raise ValueError(f"Linha {line_number}: origem e pelo menos um destino são obrigatórios.")
        if source in routes:
            raise ValueError(f"Linha {line_number}: a origem {source} foi configurada mais de uma vez.")
        routes[source] = targets
    return routes


def format_route_lines(routes: dict[str, tuple[str, ...]]) -> str:
    return "\n".join(f"{source} -> {', '.join(destinations)}" for source, destinations in routes.items())


class RoutingConfigStore:
    """Configuração local de relações origem -> um ou vários destinos."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def load(self, settings: Any) -> RoutingConfig:
        if self.path.exists():
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            category_mode = bool(raw.get("category_mode", False))
            config = RoutingConfig(
                sources=_clean_lines(tuple(raw.get("sources", []))),
                destinations=_clean_lines(tuple(raw.get("destinations", []))),
                routes={
                    str(source).strip(): _clean_lines(tuple(targets))
                    for source, targets in raw.get("routes", {}).items()
                },
                publisher_mode=str(raw.get("publisher_mode", settings.telegram_publisher_mode)).lower(),
                bot_token=str(raw.get("bot_token", settings.telegram_bot_token)).strip(),
                category_mode=category_mode,
                source_categories={
                    str(category): _clean_lines(tuple(items))
                    for category, items in raw.get("source_categories", {}).items()
                },
                enabled_categories=_clean_lines(tuple(raw.get("enabled_categories", []))),
                destination_names={str(key): str(value) for key, value in raw.get("destination_names", {}).items()},
                destination_categories={
                    str(destination): _clean_lines(tuple(items))
                    for destination, items in raw.get("destination_categories", {}).items()
                },
            )
        else:
            sources = _clean_lines(settings.source_chats)
            destinations = _clean_lines((settings.destination_chat,))
            routes = {source: destinations for source in sources}
            config = RoutingConfig(
                sources=sources,
                destinations=destinations,
                routes=routes,
                publisher_mode=settings.telegram_publisher_mode,
                bot_token=settings.telegram_bot_token,
            )
        return config

    def save(self, config: RoutingConfig) -> None:
        errors = config.validate()
        if errors:
            raise ValueError("\n".join(errors))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": 2 if config.category_mode else 1,
            "publisher_mode": config.publisher_mode,
            "bot_token": config.bot_token,
            "sources": list(config.sources),
            "destinations": list(config.destinations),
            "routes": {source: list(destinations) for source, destinations in config.routes.items()},
            "category_mode": config.category_mode,
            "source_categories": {category: list(items) for category, items in config.source_categories.items()},
            "enabled_categories": list(config.enabled_categories),
            "destination_names": config.destination_names,
            "destination_categories": {destination: list(items) for destination, items in config.destination_categories.items()},
        }
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        try:
            os.chmod(temporary, 0o600)
        except OSError:
            pass
        temporary.replace(self.path)
