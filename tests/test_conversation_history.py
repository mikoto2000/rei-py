import unittest

from rei.conversation_history import ConversationHistoryRepository, ConversationHistoryService
from tests.database_fixtures import temporary_sqlite_database


class ConversationHistoryRepositoryTest(unittest.TestCase):
    def test_appends_messages_to_spring_ai_chat_memory(self):
        with temporary_sqlite_database() as database:
            repository = ConversationHistoryRepository(database.factory)
            repository.initialize_schema()

            repository.append_user_message("conversation-1", "hello", timestamp_ms=1000)
            repository.append_assistant_message("conversation-1", "answer", timestamp_ms=1001)

            with database.factory.connect() as connection:
                rows = connection.execute(
                    "SELECT conversation_id, content, type, timestamp FROM SPRING_AI_CHAT_MEMORY ORDER BY timestamp"
                ).fetchall()

        self.assertEqual(
            [
                ("conversation-1", "hello", "USER", 1000),
                ("conversation-1", "answer", "ASSISTANT", 1001),
            ],
            rows,
        )

    def test_find_recent_user_messages_returns_user_messages_oldest_first(self):
        with temporary_sqlite_database() as database:
            repository = ConversationHistoryRepository(database.factory)
            repository.initialize_schema()
            repository.append_user_message("c1", "old", timestamp_ms=1000)
            repository.append_assistant_message("c1", "assistant", timestamp_ms=1001)
            repository.append_user_message("c2", "new", timestamp_ms=2000)

            snippets = repository.find_recent_user_messages(cutoff_timestamp_ms=1000, limit=10)

        self.assertEqual(["old", "new"], [snippet.content for snippet in snippets])
        self.assertEqual(["c1", "c2"], [snippet.conversation_id for snippet in snippets])

    def test_find_recent_chat_history_returns_langchain_roles_oldest_first(self):
        with temporary_sqlite_database() as database:
            repository = ConversationHistoryRepository(database.factory)
            repository.initialize_schema()
            repository.append_user_message("c1", "old", timestamp_ms=1000)
            repository.append_assistant_message("c1", "old answer", timestamp_ms=1001)
            repository.append_user_message("c1", "new", timestamp_ms=2000)
            repository.append_assistant_message("c1", "new answer", timestamp_ms=2001)

            history = repository.find_recent_chat_history(limit=2)

        self.assertEqual(
            [
                {"role": "human", "content": "new"},
                {"role": "ai", "content": "new answer"},
            ],
            history,
        )

    def test_count_messages_returns_chat_memory_rows(self):
        with temporary_sqlite_database() as database:
            repository = ConversationHistoryRepository(database.factory)
            repository.initialize_schema()
            repository.append_user_message("c1", "hello", timestamp_ms=1000)
            repository.append_assistant_message("c1", "answer", timestamp_ms=1001)

            self.assertEqual(2, repository.count_messages())


class ConversationHistoryServiceTest(unittest.TestCase):
    def test_find_recent_user_messages_calculates_cutoff_from_lookback_days(self):
        with temporary_sqlite_database() as database:
            repository = ConversationHistoryRepository(database.factory)
            repository.initialize_schema()
            repository.append_user_message("c1", "old", timestamp_ms=999)
            repository.append_user_message("c2", "recent 1", timestamp_ms=1000)
            repository.append_assistant_message("c2", "assistant", timestamp_ms=1001)
            repository.append_user_message("c3", "recent 2", timestamp_ms=2000)
            service = ConversationHistoryService(repository, now_ms=lambda: 1000 + 2 * 24 * 60 * 60 * 1000)

            snippets = service.find_recent_user_messages(lookback_days=2, limit=10)

        self.assertEqual(["recent 1", "recent 2"], [snippet.content for snippet in snippets])


if __name__ == "__main__":
    unittest.main()
