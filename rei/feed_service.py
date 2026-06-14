from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable

from rei.feed_models import Feed, FeedBriefingItem, FeedFetchFailure, FeedItem, FetchedFeedItem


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

    def update_fetched_metadata(
        self,
        feed_id: int,
        title: str | None,
        site_url: str | None,
        description: str | None,
        fetched_at: datetime,
    ) -> Feed:
        current = self.find_by_id(feed_id)
        with self.connection_factory.connect() as connection:
            connection.execute(
                """
                UPDATE feeds
                SET title = ?, site_url = ?, description = ?, updated_at = ?, last_fetched_at = ?
                WHERE id = ?
                """,
                (
                    current.title if title is None or not title.strip() else title,
                    current.site_url if site_url is None or not site_url.strip() else site_url,
                    current.description if description is None or not description.strip() else description,
                    _format_datetime(fetched_at),
                    _format_datetime(fetched_at),
                    feed_id,
                ),
            )
            connection.commit()
        return self.find_by_id(feed_id)

    def save_fetched_items(self, feed_id: int, items: list[FetchedFeedItem], fetched_at: datetime | None) -> int:
        added = 0
        now = fetched_at or self.now_factory()
        with self.connection_factory.connect() as connection:
            for item in items:
                dedupe_key = _dedupe_key(item)
                if dedupe_key is None:
                    continue
                cursor = connection.execute(
                    """
                    INSERT OR IGNORE INTO feed_items
                        (feed_id, title, url, published_at, fetched_at, created_at, updated_at, dedupe_key)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        feed_id,
                        item.title,
                        item.url,
                        None if item.published_at is None else _format_datetime(item.published_at),
                        _format_datetime(now),
                        _format_datetime(now),
                        _format_datetime(now),
                        dedupe_key,
                    ),
                )
                added += cursor.rowcount
            connection.commit()
        return added

    def list_items_for_feed(self, feed_id: int) -> list[FeedItem]:
        with self.connection_factory.connect() as connection:
            rows = connection.execute(
                """
                SELECT id, feed_id, title, url, published_at, fetched_at, created_at, updated_at
                FROM feed_items
                WHERE feed_id = ?
                ORDER BY published_at DESC, id DESC
                """,
                (feed_id,),
            ).fetchall()
        return [_map_feed_item(row) for row in rows]

    def record_fetch_failure(self, feed_id: int, failed_at: datetime, error_message: str, http_status: int | None) -> None:
        with self.connection_factory.connect() as connection:
            connection.execute(
                """
                INSERT INTO feed_fetch_failures (feed_id, failed_at, error_message, http_status)
                VALUES (?, ?, ?, ?)
                """,
                (feed_id, _format_datetime(failed_at), error_message, http_status),
            )
            connection.commit()

    def list_failures(self, feed_id: int) -> list[FeedFetchFailure]:
        with self.connection_factory.connect() as connection:
            rows = connection.execute(
                """
                SELECT id, feed_id, failed_at, error_message, http_status
                FROM feed_fetch_failures
                WHERE feed_id = ?
                ORDER BY failed_at DESC, id DESC
                """,
                (feed_id,),
            ).fetchall()
        return [_map_feed_fetch_failure(row) for row in rows]

    def list_briefing_items(self, from_: datetime, to: datetime, max_items_per_feed: int) -> list[FeedBriefingItem]:
        with self.connection_factory.connect() as connection:
            rows = connection.execute(
                """
                SELECT id, title, url, published_at, feed_name
                FROM (
                    SELECT i.id, i.title, i.url, i.published_at,
                           COALESCE(NULLIF(f.display_name, ''), NULLIF(f.title, ''), f.url) AS feed_name,
                           ROW_NUMBER() OVER (PARTITION BY i.feed_id ORDER BY i.published_at DESC, i.id DESC) AS row_num
                    FROM feed_items i
                    JOIN feeds f ON f.id = i.feed_id
                    WHERE f.enabled = 1
                      AND i.published_at IS NOT NULL
                      AND i.published_at >= ?
                      AND i.published_at <= ?
                )
                WHERE row_num <= ?
                ORDER BY published_at DESC, id DESC
                """,
                (_format_datetime(from_), _format_datetime(to), max_items_per_feed),
            ).fetchall()
        return [_map_feed_briefing_item(row) for row in rows]

    def find_briefing_item(self, item_id: int) -> FeedBriefingItem:
        with self.connection_factory.connect() as connection:
            row = connection.execute(
                """
                SELECT i.id, i.title, i.url, i.published_at,
                       COALESCE(NULLIF(f.display_name, ''), NULLIF(f.title, ''), f.url) AS feed_name
                FROM feed_items i
                JOIN feeds f ON f.id = i.feed_id
                WHERE i.id = ?
                """,
                (item_id,),
            ).fetchone()
        if row is None:
            raise RuntimeError(f"Feed item was not found: {item_id}")
        return _map_feed_briefing_item(row)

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


def _map_feed_item(row) -> FeedItem:
    return FeedItem(
        id=row[0],
        feed_id=row[1],
        title=row[2],
        url=row[3],
        published_at=None if row[4] is None else _parse_datetime(row[4]),
        fetched_at=_parse_datetime(row[5]),
        created_at=_parse_datetime(row[6]),
        updated_at=_parse_datetime(row[7]),
    )


def _map_feed_fetch_failure(row) -> FeedFetchFailure:
    return FeedFetchFailure(
        id=row[0],
        feed_id=row[1],
        failed_at=_parse_datetime(row[2]),
        error_message=row[3],
        http_status=row[4],
    )


def _map_feed_briefing_item(row) -> FeedBriefingItem:
    return FeedBriefingItem(
        id=row[0],
        title=row[1],
        url=row[2],
        published_at=_parse_datetime(row[3]),
        feed_name=row[4],
    )


def _format_datetime(value: datetime) -> str:
    return value.isoformat()


def _parse_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value)


def _dedupe_key(item: FetchedFeedItem) -> str | None:
    if item.url is not None and item.url.strip():
        return "url:" + item.url.strip()
    if item.title is not None and item.title.strip() and item.published_at is not None:
        return "title-published:" + item.title.strip() + "|" + _format_datetime(item.published_at)
    return None
