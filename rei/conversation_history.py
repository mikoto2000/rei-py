from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable

from rei.database import SqliteConnectionFactory


@dataclass(frozen=True)
class ConversationSnippet:
    conversation_id: str
    content: str
    timestamp_ms: int


@dataclass(frozen=True)
class ConversationHistoryRepository:
    connection_factory: SqliteConnectionFactory

    def initialize_schema(self) -> None:
        with self.connection_factory.transaction() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS SPRING_AI_CHAT_MEMORY (
                    conversation_id TEXT NOT NULL,
                    content TEXT NOT NULL,
                    type TEXT NOT NULL,
                    timestamp INTEGER NOT NULL
                )
                """
            )

    def append_user_message(self, conversation_id: str, content: str, *, timestamp_ms: int) -> None:
        self._append_message(conversation_id, content, "USER", timestamp_ms)

    def append_assistant_message(self, conversation_id: str, content: str, *, timestamp_ms: int) -> None:
        self._append_message(conversation_id, content, "ASSISTANT", timestamp_ms)

    def find_recent_user_messages(self, *, cutoff_timestamp_ms: int, limit: int) -> list[ConversationSnippet]:
        with self.connection_factory.connect() as connection:
            rows = connection.execute(
                """
                SELECT conversation_id, content, timestamp
                FROM SPRING_AI_CHAT_MEMORY
                WHERE type = 'USER' AND timestamp >= ?
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                (cutoff_timestamp_ms, limit),
            ).fetchall()
        return [
            ConversationSnippet(conversation_id=row[0], content=row[1], timestamp_ms=row[2])
            for row in reversed(rows)
        ]

    def find_recent_chat_history(self, *, limit: int) -> list[dict[str, str]]:
        with self.connection_factory.connect() as connection:
            rows = connection.execute(
                """
                SELECT content, type
                FROM SPRING_AI_CHAT_MEMORY
                WHERE type IN ('USER', 'ASSISTANT')
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            {"role": _chat_role(row[1]), "content": row[0]}
            for row in reversed(rows)
        ]

    def count_messages(self) -> int:
        with self.connection_factory.connect() as connection:
            row = connection.execute("SELECT COUNT(*) FROM SPRING_AI_CHAT_MEMORY").fetchone()
        return int(row[0])

    def _append_message(self, conversation_id: str, content: str, message_type: str, timestamp_ms: int) -> None:
        with self.connection_factory.transaction() as connection:
            connection.execute(
                """
                INSERT INTO SPRING_AI_CHAT_MEMORY (conversation_id, content, type, timestamp)
                VALUES (?, ?, ?, ?)
                """,
                (conversation_id, content, message_type, timestamp_ms),
            )


def _chat_role(message_type: str) -> str:
    return "human" if message_type == "USER" else "ai"


@dataclass(frozen=True)
class ConversationHistoryService:
    repository: ConversationHistoryRepository
    now_ms: Callable[[], int] = lambda: int(time.time() * 1000)

    def find_recent_user_messages(self, *, lookback_days: int, limit: int) -> list[ConversationSnippet]:
        cutoff_timestamp_ms = self.now_ms() - lookback_days * 24 * 60 * 60 * 1000
        return self.repository.find_recent_user_messages(cutoff_timestamp_ms=cutoff_timestamp_ms, limit=limit)
