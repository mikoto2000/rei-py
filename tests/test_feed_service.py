import unittest
from datetime import datetime, timezone

from rei.feed_models import Feed
from rei.feed_service import FeedService
from tests.database_fixtures import temporary_sqlite_database


class FeedServiceTest(unittest.TestCase):
    def test_initialize_schema_creates_feed_tables_and_dedupe_index(self):
        with temporary_sqlite_database() as database:
            service = FeedService(database.factory)
            service.initialize_schema()

            with database.factory.connect() as connection:
                tables = {
                    row[0]
                    for row in connection.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'table'"
                    ).fetchall()
                }
                indexes = {
                    row[0]
                    for row in connection.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'index'"
                    ).fetchall()
                }

        self.assertTrue({"feeds", "feed_items", "feed_fetch_failures"}.issubset(tables))
        self.assertIn("idx_feed_items_dedupe_key", indexes)

    def test_add_and_list_feeds(self):
        now = datetime(2026, 4, 22, 7, 0, tzinfo=timezone.utc)
        with temporary_sqlite_database() as database:
            service = FeedService(database.factory, now_factory=lambda: now)
            service.initialize_schema()

            created = service.add("https://example.com/feed.xml", "Example Feed")
            feeds = service.list()

        self.assertEqual(created, feeds[0])
        self.assertEqual("https://example.com/feed.xml", created.url)
        self.assertEqual("Example Feed", created.display_name)
        self.assertTrue(created.enabled)
        self.assertEqual(now, created.created_at)
        self.assertIsNone(created.last_fetched_at)

    def test_add_rejects_duplicate_feed_url(self):
        with temporary_sqlite_database() as database:
            service = FeedService(database.factory)
            service.initialize_schema()
            service.add("https://example.com/feed.xml", "Example Feed")

            with self.assertRaisesRegex(ValueError, "同じフィード URL は登録できません"):
                service.add("https://example.com/feed.xml", "Duplicate")

    def test_update_keeps_existing_values_when_arguments_are_blank(self):
        now = datetime(2026, 4, 22, 7, 0, tzinfo=timezone.utc)
        later = datetime(2026, 4, 22, 8, 0, tzinfo=timezone.utc)
        times = iter([now, later])
        with temporary_sqlite_database() as database:
            service = FeedService(database.factory, now_factory=lambda: next(times))
            service.initialize_schema()
            created = service.add("https://example.com/feed.xml", "Example Feed")

            updated = service.update(created.id, "", False)
            active = service.list_active()

        self.assertEqual("Example Feed", updated.display_name)
        self.assertFalse(updated.enabled)
        self.assertEqual([], active)
        self.assertEqual(later, updated.updated_at)

    def test_find_by_id_and_delete(self):
        with temporary_sqlite_database() as database:
            service = FeedService(database.factory)
            service.initialize_schema()
            created = service.add("https://example.com/feed.xml", "Example Feed")

            found = service.find_by_id(created.id)
            service.delete(created.id)

            self.assertEqual(created, found)
            self.assertEqual([], service.list())


if __name__ == "__main__":
    unittest.main()
