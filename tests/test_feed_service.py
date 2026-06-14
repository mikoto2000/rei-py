import unittest
from datetime import datetime, timezone

from rei.feed_models import FetchedFeedItem, Feed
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

    def test_update_fetched_metadata_keeps_existing_non_blank_values(self):
        fetched_at = datetime(2026, 4, 22, 7, 0, tzinfo=timezone.utc)
        with temporary_sqlite_database() as database:
            service = FeedService(database.factory)
            service.initialize_schema()
            created = service.add("https://example.com/feed.xml", "Example Feed")

            updated = service.update_fetched_metadata(created.id, "Fetched Title", "https://example.com", "Desc", fetched_at)
            kept = service.update_fetched_metadata(created.id, "", "", "", fetched_at)

        self.assertEqual("Fetched Title", updated.title)
        self.assertEqual("https://example.com", updated.site_url)
        self.assertEqual("Desc", updated.description)
        self.assertEqual(fetched_at, updated.last_fetched_at)
        self.assertEqual("Fetched Title", kept.title)

    def test_save_fetched_items_deduplicates_by_url_and_lists_newest_first(self):
        fetched_at = datetime(2026, 4, 22, 8, 0, tzinfo=timezone.utc)
        published_at = datetime(2026, 4, 22, 7, 0, tzinfo=timezone.utc)
        with temporary_sqlite_database() as database:
            service = FeedService(database.factory)
            service.initialize_schema()
            feed = service.add("https://example.com/feed.xml", "Example Feed")

            added = service.save_fetched_items(
                feed.id,
                [
                    FetchedFeedItem("First", "https://example.com/first", published_at),
                    FetchedFeedItem("First duplicate", "https://example.com/first", published_at),
                ],
                fetched_at,
            )
            items = service.list_items_for_feed(feed.id)

        self.assertEqual(1, added)
        self.assertEqual(["First"], [item.title for item in items])
        self.assertEqual(fetched_at, items[0].fetched_at)

    def test_record_fetch_failure_and_list_failures(self):
        failed_at = datetime(2026, 4, 22, 8, 0, tzinfo=timezone.utc)
        with temporary_sqlite_database() as database:
            service = FeedService(database.factory)
            service.initialize_schema()
            feed = service.add("https://example.com/feed.xml", "Example Feed")

            service.record_fetch_failure(feed.id, failed_at, "unavailable", 503)
            failures = service.list_failures(feed.id)

        self.assertEqual("unavailable", failures[0].error_message)
        self.assertEqual(503, failures[0].http_status)

    def test_list_briefing_items_limits_per_feed_and_find_briefing_item(self):
        with temporary_sqlite_database() as database:
            service = FeedService(database.factory)
            service.initialize_schema()
            feed = service.add("https://example.com/feed.xml", "Example Feed")
            service.save_fetched_items(
                feed.id,
                [
                    FetchedFeedItem("Today", "https://example.com/today", datetime(2026, 4, 22, 7, 0, tzinfo=timezone.utc)),
                    FetchedFeedItem("Yesterday", "https://example.com/yesterday", datetime(2026, 4, 21, 7, 0, tzinfo=timezone.utc)),
                ],
                datetime(2026, 4, 22, 8, 0, tzinfo=timezone.utc),
            )

            items = service.list_briefing_items(
                datetime(2026, 4, 22, 0, 0, tzinfo=timezone.utc),
                datetime(2026, 4, 22, 23, 59, tzinfo=timezone.utc),
                3,
            )
            found = service.find_briefing_item(items[0].id)

        self.assertEqual(["Today"], [item.title for item in items])
        self.assertEqual("Example Feed", items[0].feed_name)
        self.assertEqual(items[0], found)


if __name__ == "__main__":
    unittest.main()
