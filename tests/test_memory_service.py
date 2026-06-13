import unittest
from datetime import datetime, timedelta, timezone

from rei.memory_models import Memory, MemoryScope, MemoryStatus, MemoryType
from rei.memory_service import MemoryService
from tests.database_fixtures import temporary_sqlite_database


class MemoryServiceTest(unittest.TestCase):
    def test_initialize_schema_creates_required_tables(self):
        with temporary_sqlite_database() as database:
            service = MemoryService(database.factory)
            service.initialize_schema()

            with database.factory.connect() as connection:
                tables = {
                    row[0]
                    for row in connection.execute(
                        "SELECT name FROM sqlite_master WHERE type IN ('table', 'virtual')"
                    ).fetchall()
                }

        self.assertTrue({"memories", "memory_tags", "memory_sources", "memory_relations", "memory_summaries"}.issubset(tables))

    def test_save_and_find_by_id_round_trip(self):
        now = datetime(2026, 1, 2, 3, 4, tzinfo=timezone.utc)
        with temporary_sqlite_database() as database:
            service = MemoryService(database.factory, now_factory=lambda: now, id_factory=lambda: "memory-1")
            service.initialize_schema()

            saved = service.save(
                Memory(
                    id="",
                    content="hello memory",
                    type=MemoryType.KNOWLEDGE,
                    scope=MemoryScope.SHORT_TERM,
                    status=MemoryStatus.CANDIDATE,
                    confidence=0.9,
                    expires_at=None,
                    created_at=None,
                    updated_at=None,
                )
            )
            found = service.find_by_id(saved.id)

        self.assertEqual("memory-1", saved.id)
        self.assertEqual(MemoryStatus.ACTIVE, saved.status)
        self.assertEqual(now + timedelta(days=30), saved.expires_at)
        self.assertEqual(saved, found)

    def test_list_active_orders_newest_first(self):
        base = datetime(2026, 1, 2, tzinfo=timezone.utc)
        times = iter([base, base + timedelta(seconds=1)])
        with temporary_sqlite_database() as database:
            service = MemoryService(database.factory, now_factory=lambda: next(times))
            service.initialize_schema()
            service.save(_memory("old"))
            service.save(_memory("new"))

            memories = service.list_active()

        self.assertEqual(["new", "old"], [memory.content for memory in memories])

    def test_search_returns_active_only(self):
        with temporary_sqlite_database() as database:
            service = MemoryService(database.factory)
            service.initialize_schema()
            saved = service.save(_memory("alpha beta gamma"))
            service.update_status(saved.id, MemoryStatus.DELETED)

            self.assertEqual([], service.search("alpha", limit=10))

    def test_update_status_returns_false_when_missing(self):
        with temporary_sqlite_database() as database:
            service = MemoryService(database.factory)
            service.initialize_schema()

            self.assertFalse(service.update_status("missing", MemoryStatus.DELETED))

    def test_list_active_with_expiry_check_deprecates_expired_memory(self):
        now = datetime(2026, 1, 2, tzinfo=timezone.utc)
        with temporary_sqlite_database() as database:
            service = MemoryService(database.factory, now_factory=lambda: now)
            service.initialize_schema()
            saved = service.save(
                Memory(
                    id="expired",
                    content="will expire",
                    type=MemoryType.KNOWLEDGE,
                    scope=MemoryScope.SHORT_TERM,
                    status=MemoryStatus.CANDIDATE,
                    confidence=0.9,
                    expires_at=now - timedelta(days=1),
                    created_at=None,
                    updated_at=None,
                )
            )

            self.assertEqual([], service.list_active_with_expiry_check())

            self.assertEqual(MemoryStatus.DEPRECATED, service.find_by_id(saved.id).status)

    def test_tags_sources_relations_and_summary_can_be_stored(self):
        with temporary_sqlite_database() as database:
            service = MemoryService(database.factory)
            service.initialize_schema()
            saved = service.save(_memory("with meta"))

            service.save_tags(saved.id, ["python", "", "memory"])
            service.save_source(saved.id, "chat")
            service.save_relation(saved.id, saved.id, "related")
            service.save_summary(saved.id, "summary text")

            self.assertEqual(["memory", "python"], service.find_tags(saved.id))
            self.assertEqual(["chat"], service.find_sources(saved.id))
            self.assertEqual(1, service.relation_count())
            self.assertEqual("summary text", service.find_summary(saved.id))


def _memory(content):
    return Memory(
        id=None,
        content=content,
        type=MemoryType.KNOWLEDGE,
        scope=MemoryScope.SHORT_TERM,
        status=MemoryStatus.CANDIDATE,
        confidence=0.9,
        expires_at=None,
        created_at=None,
        updated_at=None,
    )


if __name__ == "__main__":
    unittest.main()
