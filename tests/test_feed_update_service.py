import unittest
from datetime import datetime, timezone

from rei.feed_fetcher import FeedFetchError
from rei.feed_models import FetchedFeed, FetchedFeedItem
from rei.feed_service import FeedService
from rei.feed_update_service import FeedUpdateService
from tests.database_fixtures import temporary_sqlite_database


class FakeFeedFetcher:
    def __init__(self, fetched=None, error=None):
        self.fetched = fetched
        self.error = error
        self.urls = []

    def fetch(self, url):
        self.urls.append(url)
        if self.error is not None:
            raise self.error
        return self.fetched


class FeedUpdateServiceTest(unittest.TestCase):
    def test_update_fetches_and_saves_feed_items(self):
        now = datetime(2026, 4, 22, 8, 0, tzinfo=timezone.utc)
        published_at = datetime(2026, 4, 22, 7, 0, tzinfo=timezone.utc)
        with temporary_sqlite_database() as database:
            feed_service = FeedService(database.factory)
            feed_service.initialize_schema()
            feed = feed_service.add("https://example.com/feed.xml", "Example Feed")
            update_service = FeedUpdateService(
                feed_service,
                FakeFeedFetcher(
                    FetchedFeed(
                        "Fetched Title",
                        "https://example.com",
                        "Desc",
                        [FetchedFeedItem("First Post", "https://example.com/first", published_at)],
                    )
                ),
                now_factory=lambda: now,
            )

            result = update_service.update(feed.id)
            updated = feed_service.find_by_id(feed.id)
            items = feed_service.list_items_for_feed(feed.id)

        self.assertEqual(feed.id, result.feed_id)
        self.assertEqual("Example Feed", result.feed_name)
        self.assertEqual(1, result.added_items)
        self.assertIsNone(result.error_message)
        self.assertEqual("Fetched Title", updated.title)
        self.assertEqual(["First Post"], [item.title for item in items])

    def test_update_records_fetch_failure(self):
        now = datetime(2026, 4, 22, 8, 0, tzinfo=timezone.utc)
        with temporary_sqlite_database() as database:
            feed_service = FeedService(database.factory)
            feed_service.initialize_schema()
            feed = feed_service.add("https://example.com/feed.xml", "Example Feed")
            update_service = FeedUpdateService(
                feed_service,
                FakeFeedFetcher(error=FeedFetchError("フィードの取得に失敗しました", 503)),
                now_factory=lambda: now,
            )

            result = update_service.update(feed.id)
            failures = feed_service.list_failures(feed.id)

        self.assertEqual(0, result.added_items)
        self.assertEqual("フィードの取得に失敗しました", result.error_message)
        self.assertEqual(503, failures[0].http_status)

    def test_update_all_skips_disabled_feeds(self):
        with temporary_sqlite_database() as database:
            feed_service = FeedService(database.factory)
            feed_service.initialize_schema()
            ok_feed = feed_service.add("https://example.com/ok.xml", "Ok")
            disabled_feed = feed_service.add("https://example.com/disabled.xml", "Disabled")
            feed_service.update(disabled_feed.id, "Disabled", False)
            fetcher = FakeFeedFetcher(FetchedFeed("Fetched", None, None, []))
            update_service = FeedUpdateService(feed_service, fetcher)

            results = update_service.update_all()

        self.assertEqual([ok_feed.id], [result.feed_id for result in results])
        self.assertEqual(["https://example.com/ok.xml"], fetcher.urls)


if __name__ == "__main__":
    unittest.main()
