from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class LinkCandidate:
    url: str
    marketplace: str
    source: str = "text"


@dataclass
class ConversionResult:
    original_url: str
    marketplace: str
    success: bool
    affiliate_url: str | None = None
    status: str = "NOT_CONVERTED"
    reason: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ProcessingResult:
    event_key: str
    forwarded: bool
    conversion_results: list[ConversionResult] = field(default_factory=list)
    notice_sent: bool = False  # compatibilidade; avisos não são mais enviados ao chat.
    offer_applied: bool = False
    error: str | None = None
