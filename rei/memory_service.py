from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from rei.database import SqliteConnectionFactory
from rei.memory_models import Memory, MemoryScope, MemoryStatus, MemoryType


@dataclass(frozen=True)
class MemoryService:
    connection_factory: SqliteConnectionFactory
    search_max_results: int = 10
    short_term_days: int = 30
    long_term_days: int = 365
    now_factory: Callable[[], datetime] = lambda: datetime.now(timezone.utc)
    id_factory: Callable[[], str] = lambda: str(uuid.uuid4())

    def initialize_schema(self) -> None:
        with self.connection_factory.transaction() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    content TEXT NOT NULL,
                    type TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    status TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    expires_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            connection.execute("CREATE TABLE IF NOT EXISTS memory_tags (memory_id TEXT NOT NULL, tag TEXT NOT NULL)")
            connection.execute("CREATE TABLE IF NOT EXISTS memory_sources (memory_id TEXT NOT NULL, source TEXT NOT NULL)")
            connection.execute(
                "CREATE TABLE IF NOT EXISTS memory_relations (from_memory_id TEXT NOT NULL, to_memory_id TEXT NOT NULL, relation_type TEXT NOT NULL)"
            )
            connection.execute("CREATE TABLE IF NOT EXISTS memory_summaries (memory_id TEXT NOT NULL, summary TEXT NOT NULL)")
            connection.execute("CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts USING fts5(memory_id UNINDEXED, content)")

    def save(self, memory: Memory) -> Memory:
        now = self.now_factory()
        saved = Memory(
            id=memory.id if memory.id else self.id_factory(),
            content=memory.content,
            type=memory.type,
            scope=memory.scope,
            status=MemoryStatus.ACTIVE,
            confidence=memory.confidence,
            expires_at=memory.expires_at if memory.expires_at is not None else self._default_expiry(memory.scope, now),
            created_at=memory.created_at if memory.created_at is not None else now,
            updated_at=now,
        )
        with self.connection_factory.transaction() as connection:
            connection.execute(
                """
                INSERT INTO memories(id, content, type, scope, status, confidence, expires_at, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    saved.id,
                    saved.content,
                    saved.type.value,
                    saved.scope.value,
                    saved.status.value,
                    saved.confidence,
                    _to_db_time(saved.expires_at),
                    _to_db_time(saved.created_at),
                    _to_db_time(saved.updated_at),
                ),
            )
            connection.execute(
                "INSERT INTO memory_fts(memory_id, content) VALUES (?, ?)",
                (saved.id, saved.content),
            )
        return saved

    def find_by_id(self, memory_id: str) -> Memory | None:
        with self.connection_factory.connect() as connection:
            row = connection.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
        return None if row is None else _row_to_memory(row)

    def list_active(self) -> list[Memory]:
        with self.connection_factory.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM memories WHERE status = 'ACTIVE' ORDER BY created_at DESC"
            ).fetchall()
        return [_row_to_memory(row) for row in rows]

    def list_active_with_expiry_check(self) -> list[Memory]:
        now = _to_db_time(self.now_factory())
        with self.connection_factory.transaction() as connection:
            connection.execute(
                """
                UPDATE memories
                SET status = 'DEPRECATED', updated_at = ?
                WHERE status = 'ACTIVE' AND expires_at IS NOT NULL AND expires_at < ?
                """,
                (now, now),
            )
        return self.list_active()

    def search(self, query: str, limit: int) -> list[Memory]:
        safe_limit = max(1, min(limit, self.search_max_results))
        with self.connection_factory.connect() as connection:
            rows = connection.execute(
                """
                SELECT m.*
                FROM memory_fts f
                JOIN memories m ON m.id = f.memory_id
                WHERE memory_fts MATCH ? AND m.status = 'ACTIVE'
                ORDER BY rank
                LIMIT ?
                """,
                (query, safe_limit),
            ).fetchall()
        return [_row_to_memory(row) for row in rows]

    def update_status(self, memory_id: str, status: MemoryStatus) -> bool:
        with self.connection_factory.transaction() as connection:
            cursor = connection.execute(
                "UPDATE memories SET status = ?, updated_at = ? WHERE id = ?",
                (status.value, _to_db_time(self.now_factory()), memory_id),
            )
        return cursor.rowcount > 0

    def save_tags(self, memory_id: str, tags: list[str]) -> None:
        with self.connection_factory.transaction() as connection:
            for tag in tags:
                if not tag or not tag.strip():
                    continue
                connection.execute(
                    "INSERT INTO memory_tags(memory_id, tag) VALUES (?, ?)",
                    (memory_id, tag),
                )

    def find_tags(self, memory_id: str) -> list[str]:
        with self.connection_factory.connect() as connection:
            rows = connection.execute(
                "SELECT tag FROM memory_tags WHERE memory_id = ? ORDER BY tag",
                (memory_id,),
            ).fetchall()
        return [row[0] for row in rows]

    def save_source(self, memory_id: str, source: str) -> None:
        if not source or not source.strip():
            return
        with self.connection_factory.transaction() as connection:
            connection.execute(
                "INSERT INTO memory_sources(memory_id, source) VALUES (?, ?)",
                (memory_id, source),
            )

    def find_sources(self, memory_id: str) -> list[str]:
        with self.connection_factory.connect() as connection:
            rows = connection.execute(
                "SELECT source FROM memory_sources WHERE memory_id = ? ORDER BY source",
                (memory_id,),
            ).fetchall()
        return [row[0] for row in rows]

    def save_relation(self, from_memory_id: str, to_memory_id: str, relation_type: str) -> None:
        if not from_memory_id or not to_memory_id or not relation_type:
            return
        with self.connection_factory.transaction() as connection:
            connection.execute(
                "INSERT INTO memory_relations(from_memory_id, to_memory_id, relation_type) VALUES (?, ?, ?)",
                (from_memory_id, to_memory_id, relation_type),
            )

    def relation_count(self) -> int:
        with self.connection_factory.connect() as connection:
            row = connection.execute("SELECT COUNT(*) FROM memory_relations").fetchone()
        return int(row[0])

    def save_summary(self, memory_id: str, summary: str) -> None:
        if not summary or not summary.strip():
            return
        with self.connection_factory.transaction() as connection:
            connection.execute(
                "INSERT INTO memory_summaries(memory_id, summary) VALUES (?, ?)",
                (memory_id, summary),
            )

    def find_summary(self, memory_id: str) -> str | None:
        with self.connection_factory.connect() as connection:
            row = connection.execute(
                "SELECT summary FROM memory_summaries WHERE memory_id = ? ORDER BY rowid DESC LIMIT 1",
                (memory_id,),
            ).fetchone()
        return None if row is None else row[0]

    def _default_expiry(self, scope: MemoryScope, base: datetime) -> datetime | None:
        if scope == MemoryScope.SHORT_TERM:
            return base + timedelta(days=self.short_term_days)
        if scope == MemoryScope.LONG_TERM:
            return base + timedelta(days=self.long_term_days)
        return None


def _to_db_time(value: datetime | None) -> str | None:
    return None if value is None else value.isoformat()


def _from_db_time(value: str | None) -> datetime | None:
    return None if value is None else datetime.fromisoformat(value)


def _row_to_memory(row) -> Memory:
    return Memory(
        id=row[0],
        content=row[1],
        type=MemoryType(row[2]),
        scope=MemoryScope(row[3]),
        status=MemoryStatus(row[4]),
        confidence=row[5],
        expires_at=_from_db_time(row[6]),
        created_at=_from_db_time(row[7]),
        updated_at=_from_db_time(row[8]),
    )
