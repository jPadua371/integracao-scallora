from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    """Persistência SQLite local, com uma conexão curta por operação."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=20)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    def initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS processed_events (
                    event_key TEXT PRIMARY KEY,
                    source_chat TEXT NOT NULL,
                    source_message_ids TEXT NOT NULL,
                    destination_message_ids TEXT,
                    status TEXT NOT NULL,
                    error TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS conversion_attempts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_key TEXT NOT NULL,
                    marketplace TEXT NOT NULL,
                    original_url TEXT NOT NULL,
                    status TEXT NOT NULL,
                    affiliate_url TEXT,
                    reason TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(event_key) REFERENCES processed_events(event_key)
                );

                CREATE TABLE IF NOT EXISTS affiliate_references (
                    marketplace TEXT NOT NULL,
                    product_key TEXT NOT NULL,
                    original_url TEXT NOT NULL,
                    affiliate_url TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY(marketplace, product_key)
                );

                CREATE TABLE IF NOT EXISTS event_destinations (
                    event_key TEXT NOT NULL,
                    destination TEXT NOT NULL,
                    message_ids TEXT NOT NULL,
                    delivered_at TEXT NOT NULL,
                    PRIMARY KEY(event_key, destination),
                    FOREIGN KEY(event_key) REFERENCES processed_events(event_key)
                );

                CREATE TABLE IF NOT EXISTS template_last_used (
                    category TEXT PRIMARY KEY,
                    template_id TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS event_offers (
                    event_key TEXT PRIMARY KEY,
                    offer_text TEXT NOT NULL,
                    link_urls TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(event_key) REFERENCES processed_events(event_key)
                );

                CREATE INDEX IF NOT EXISTS idx_events_status ON processed_events(status);
                CREATE INDEX IF NOT EXISTS idx_attempts_event ON conversion_attempts(event_key);
                CREATE INDEX IF NOT EXISTS idx_attempts_created ON conversion_attempts(created_at);
                """
            )

    def claim_event(self, event_key: str, source_chat: str, message_ids: list[int]) -> bool:
        now = utc_now()
        with self._connect() as connection:
            cursor = connection.execute(
                """INSERT OR IGNORE INTO processed_events
                   (event_key, source_chat, source_message_ids, status, created_at, updated_at)
                   VALUES (?, ?, ?, 'RECEIVED', ?, ?)""",
                (event_key, source_chat, json.dumps(message_ids), now, now),
            )
            if cursor.rowcount == 1:
                return True
            # Uma falha explícita no encaminhamento pode ser tentada novamente pela repescagem.
            retry = connection.execute(
                """UPDATE processed_events
                   SET status='RECEIVED', error=NULL, updated_at=?
                   WHERE event_key=? AND status IN ('FAILED_RELAY', 'PARTIAL_DESTINATION_FAILURE')""",
                (now, event_key),
            )
            return retry.rowcount == 1

    def event_status(self, event_key: str) -> str | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT status FROM processed_events WHERE event_key=? LIMIT 1", (event_key,)
            ).fetchone()
            return str(row["status"]) if row else None

    def event_exists(self, event_key: str) -> bool:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM processed_events WHERE event_key=? LIMIT 1", (event_key,)
            ).fetchone()
            return row is not None

    def update_event(self, event_key: str, status: str, *, destination_ids: list[int] | None = None,
                     error: str | None = None) -> None:
        with self._connect() as connection:
            connection.execute(
                """UPDATE processed_events
                   SET status=?, destination_message_ids=COALESCE(?, destination_message_ids),
                       error=?, updated_at=? WHERE event_key=?""",
                (status, json.dumps(destination_ids) if destination_ids is not None else None,
                 error, utc_now(), event_key),
            )

    def mark_destination_delivered(self, event_key: str, destination: str, message_ids: list[int]) -> None:
        with self._connect() as connection:
            connection.execute(
                """INSERT INTO event_destinations (event_key, destination, message_ids, delivered_at)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(event_key, destination) DO UPDATE SET
                     message_ids=excluded.message_ids, delivered_at=excluded.delivered_at""",
                (event_key, destination, json.dumps(message_ids), utc_now()),
            )

    def list_delivered_destinations(self, event_key: str) -> dict[str, list[int]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT destination, message_ids FROM event_destinations WHERE event_key=?",
                (event_key,),
            ).fetchall()
            return {str(row["destination"]): json.loads(row["message_ids"]) for row in rows}

    def add_conversion(self, event_key: str, result: Any) -> None:
        with self._connect() as connection:
            connection.execute(
                """INSERT INTO conversion_attempts
                   (event_key, marketplace, original_url, status, affiliate_url, reason, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (event_key, result.marketplace, result.original_url, result.status,
                 result.affiliate_url, result.reason[:1000], utc_now()),
            )

    def list_conversion_attempts(self, limit: int = 500) -> list[dict[str, Any]]:
        """Consulta o log administrativo de conversões, sem publicar avisos nos destinos."""
        limit = max(1, min(int(limit), 5000))
        with self._connect() as connection:
            rows = connection.execute(
                """SELECT ca.id, ca.event_key, ca.marketplace, ca.original_url, ca.status,
                          ca.affiliate_url, ca.reason, ca.created_at, pe.source_chat,
                          pe.source_message_ids, pe.status AS event_status
                   FROM conversion_attempts ca
                   LEFT JOIN processed_events pe ON pe.event_key=ca.event_key
                   ORDER BY ca.id DESC LIMIT ?""",
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def get_event_offer(self, event_key: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT offer_text, link_urls, created_at FROM event_offers WHERE event_key=?",
                (event_key,),
            ).fetchone()
            if not row:
                return None
            result = dict(row)
            result["link_urls"] = json.loads(result["link_urls"])
            return result

    def save_event_offer(self, event_key: str, offer_text: str, link_urls: list[str]) -> None:
        with self._connect() as connection:
            connection.execute(
                """INSERT OR IGNORE INTO event_offers(event_key, offer_text, link_urls, created_at)
                   VALUES (?, ?, ?, ?)""",
                (event_key, offer_text, json.dumps(link_urls, ensure_ascii=False), utc_now()),
            )

    def get_last_template_id(self, category: str) -> str | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT template_id FROM template_last_used WHERE category=?", (category,)
            ).fetchone()
            return str(row["template_id"]) if row else None

    def set_last_template_id(self, category: str, template_id: str) -> None:
        with self._connect() as connection:
            connection.execute(
                """INSERT INTO template_last_used(category, template_id, updated_at)
                   VALUES (?, ?, ?)
                   ON CONFLICT(category) DO UPDATE SET
                     template_id=excluded.template_id, updated_at=excluded.updated_at""",
                (category, template_id, utc_now()),
            )

    def get_reference(self, marketplace: str, product_key: str) -> dict[str, str] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM affiliate_references WHERE marketplace=? AND product_key=?",
                (marketplace, product_key.upper()),
            ).fetchone()
            return dict(row) if row else None

    def add_reference(self, marketplace: str, product_key: str, original_url: str,
                      affiliate_url: str) -> None:
        now = utc_now()
        with self._connect() as connection:
            connection.execute(
                """INSERT INTO affiliate_references
                   (marketplace, product_key, original_url, affiliate_url, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT(marketplace, product_key) DO UPDATE SET
                     original_url=excluded.original_url,
                     affiliate_url=excluded.affiliate_url,
                     updated_at=excluded.updated_at""",
                (marketplace, product_key.upper(), original_url, affiliate_url, now, now),
            )

    def list_references(self, marketplace: str | None = None) -> list[dict[str, str]]:
        with self._connect() as connection:
            if marketplace:
                rows = connection.execute(
                    "SELECT marketplace, product_key, original_url, affiliate_url, updated_at "
                    "FROM affiliate_references WHERE marketplace=? ORDER BY product_key",
                    (marketplace,),
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT marketplace, product_key, original_url, affiliate_url, updated_at "
                    "FROM affiliate_references ORDER BY marketplace, product_key"
                ).fetchall()
            return [dict(row) for row in rows]

    def list_recent_events(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM processed_events ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(row) for row in rows]
