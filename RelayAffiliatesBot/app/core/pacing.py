from __future__ import annotations

import asyncio
import json
import os
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Awaitable, Any


@dataclass(frozen=True)
class PostingPaceConfig:
    mode: str = "random"
    minimum_seconds: float = 5.0
    maximum_seconds: float = 17.0

    def validate(self) -> None:
        if self.mode not in {"random", "none"}:
            raise ValueError("Modo de intervalo inválido: use random ou none.")
        if self.minimum_seconds < 0 or self.maximum_seconds < self.minimum_seconds:
            raise ValueError("Intervalo aleatório inválido: mínimo deve ser >= 0 e máximo >= mínimo.")
        if self.maximum_seconds > 300:
            raise ValueError("O intervalo máximo não pode exceder 300 segundos.")


class PostingPaceStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def load(self) -> PostingPaceConfig:
        if not self.path.exists():
            return PostingPaceConfig()
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        config = PostingPaceConfig(
            mode=str(raw.get("mode", "random")),
            minimum_seconds=float(raw.get("minimum_seconds", 5)),
            maximum_seconds=float(raw.get("maximum_seconds", 17)),
        )
        config.validate()
        return config

    def save(self, config: PostingPaceConfig) -> None:
        config.validate()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(
            json.dumps({
                "version": 1,
                "mode": config.mode,
                "minimum_seconds": config.minimum_seconds,
                "maximum_seconds": config.maximum_seconds,
            }, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        try:
            os.chmod(temporary, 0o600)
        except OSError:
            pass
        temporary.replace(self.path)


class DeliveryPacer:
    """Intervalo entre publicações por destino; não substitui o controle de flood do Telegram."""

    def __init__(
        self,
        config: PostingPaceConfig | None = None,
        *,
        sleep: Callable[[float], Awaitable[Any]] = asyncio.sleep,
        uniform: Callable[[float, float], float] = random.uniform,
    ) -> None:
        self.config = config or PostingPaceConfig()
        self.sleep = sleep
        self.uniform = uniform
        self.last_delay = 0.0

    def update(self, config: PostingPaceConfig) -> None:
        config.validate()
        self.config = config

    async def before_post(self) -> float:
        self.last_delay = 0.0
        if self.config.mode == "none":
            return 0.0
        delay = max(0.0, float(self.uniform(self.config.minimum_seconds, self.config.maximum_seconds)))
        self.last_delay = delay
        if delay:
            await self.sleep(delay)
        return delay
