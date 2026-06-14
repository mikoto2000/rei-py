from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable

from rei.feed_models import Feed


@dataclass
class FeedService:
    connection_factory: Any
    now_factory: Callable[[], datetime] = lambda: datetime.now(timezone.utc)

    def initialize_schema(self) -> None:
        with self.connection_factory.connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS feeds (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url TEXT NOT NULL UNIQUE,
                    title TEXT,
                    site_url TEXT,
                    description TEXT,
                    display_name TEXT,
                    enabled INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    last_fetched_at TEXT
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS feed_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    feed_id INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    url TEXT,
                    published_at TEXT,
                    fetched_at TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    dedupe_key TEXT NOT NULL,
                    FOREIGN KEY(feed_id) REFERENCES feeds(id) ON DELETE CASCADE
                )
                """
            )
            connection.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_feed_items_dedupe_key
                ON feed_items(dedupe_key)
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS feed_fetch_failures (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    feed_id INTEGER NOT NULL,
                    failed_at TEXT NOT NULL,
                    error_message TEXT NOT NULL,
                    http_status INTEGER,
                    FOREIGN KEY(feed_id) REFERENCES feeds(id) ON DELETE CASCADE
                )
                """
            )
            connection.commit()

    def add(self, url: str, display_name: str | None) -> Feed:
        if self._exists_by_url(url):
            raise ValueError("同じフィード URL は登録できません")
        now = self.now_factory()
        with self.connection_factory.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO feeds (url, title, site_url, description, display_name, enabled, created_at, updated_at, last_fetched_at)
                VALUES (?, NULL, NULL, NULL, ?, 1, ?, ?, NULL)
                """,
                (url, display_name, _format_datetime(now), _format_datetime(now)),
            )
            connection.commit()
            feed_id = cursor.lastrowid
        return self.find_by_id(feed_id)

    def list(self) -> list[Feed]:
        with self.connection_factory.connect() as connection:
            rows = connection.execute(
                """
                SELECT id, url, title, site_url, description, display_name, enabled, created_at, updated_at, last_fetched_at
                FROM feeds
                ORDER BY id ASC
                """
            ).fetchall()
        return [_map_feed(row) for row in rows]

    def list_active(self) -> list[Feed]:
        with self.connection_factory.connect() as connection:
            rows = connection.execute(
                """
                SELECT id, url, title, site_url, description, display_name, enabled, created_at, updated_at, last_fetched_at
                FROM feeds
                WHERE enabled = 1
                ORDER BY id ASC
                """
            ).fetchall()
        return [_map_feed(row) for row in rows]

    def update(self, feed_id: int, display_name: str | None, enabled: bool | None) -> Feed:
        current = self.find_by_id(feed_id)
        resolved_display_name = current.display_name if display_name is None or not display_name.strip() else display_name
        resolved_enabled = current.enabled if enabled is None else enabled
        now = self.now_factory()
        with self.connection_factory.connect() as connection:
            connection.execute(
                """
                UPDATE feeds
                SET display_name = ?, enabled = ?, updated_at = ?
                WHERE id = ?
                """,
                (resolved_display_name, 1 if resolved_enabled else 0, _format_datetime(now), feed_id),
            )
            connection.commit()
        return self.find_by_id(feed_id)

    def find_by_id(self, feed_id: int) -> Feed:
        with self.connection_factory.connect() as connection:
            row = connection.execute(
                """
                SELECT id, url, title, site_url, description, display_name, enabled, created_at, updated_at, last_fetched_at
                FROM feeds
                WHERE id = ?
                """,
                (feed_id,),
            ).fetchone()
        if row is None:
            raise RuntimeError(f"Feed was not found: {feed_id}")
        return _map_feed(row)

    def delete(self, feed_id: int) -> None:
        with self.connection_factory.connect() as connection:
            connection.execute("DELETE FROM feed_fetch_failures WHERE feed_id = ?", (feed_id,))
            connection.execute("DELETE FROM feed_items WHERE feed_id = ?", (feed_id,))
            connection.execute("DELETE FROM feeds WHERE id = ?", (feed_id,))
            connection.commit()

    def _exists_by_url(self, url: str) -> bool:
        with self.connection_factory.connect() as connection:
            row = connection.execute("SELECT COUNT(*) FROM feeds WHERE url = ?", (url,)).fetchone()
        return bool(row and row[0] > 0)


def _map_feed(row) -> Feed:
    return Feed(
        id=row[0],
        url=row[1],
        title=row[2],
        site_url=row[3],
        description=row[4],
        display_name=row[5],
        enabled=bool(row[6]),
        created_at=_parse_datetime(row[7]),
        updated_at=_parse_datetime(row[8]),
        last_fetched_at=None if row[9] is None else _parse_datetime(row[9]),
    )


def _format_datetime(value: datetime) -> str:
    return value.isoformat()


def _parse_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value)
