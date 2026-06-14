import unittest
from datetime import datetime, timezone

from rei.feed_models import (
    Feed,
    FeedBriefingItem,
    FeedFetchFailure,
    FeedHttpResponse,
    FeedItem,
    FeedProperties,
    FeedUpdateResult,
    FetchedFeed,
    FetchedFeedItem,
)


class FeedModelsTest(unittest.TestCase):
    def test_feed_holds_java_record_fields(self):
        now = datetime(2026, 4, 22, 7, 0, tzinfo=timezone.utc)

        feed = Feed(
            id=1,
            url="https://example.com/feed.xml",
            title="Example",
            site_url="https://example.com",
            description="desc",
            display_name="Example Feed",
            enabled=True,
            created_at=now,
            updated_at=now,
            last_fetched_at=None,
        )

        self.assertEqual(1, feed.id)
        self.assertEqual("https://example.com/feed.xml", feed.url)
        self.assertTrue(feed.enabled)

    def test_feed_related_records_hold_java_fields(self):
        now = datetime(2026, 4, 22, 7, 0, tzinfo=timezone.utc)
        item = FeedItem(1, 2, "Title", "https://example.com/1", now, now, now, now)
        failure = FeedFetchFailure(1, 2, now, "failed", 503)
        fetched_item = FetchedFeedItem("Title", "https://example.com/1", now)
        fetched = FetchedFeed("Feed", "https://example.com", "desc", [fetched_item])
        briefing = FeedBriefingItem(1, "Title", "https://example.com/1", now, "Feed")
        result = FeedUpdateResult(2, "Feed", 1, None)
        response = FeedHttpResponse(200, "<rss />")

        self.assertEqual(2, item.feed_id)
        self.assertEqual(503, failure.http_status)
        self.assertEqual([fetched_item], fetched.items)
        self.assertEqual("Feed", briefing.feed_name)
        self.assertEqual(1, result.added_items)
        self.assertEqual("<rss />", response.body)

    def test_feed_properties_uses_default_for_non_positive_briefing_max_items(self):
        self.assertEqual(3, FeedProperties().briefing_max_items)
        self.assertEqual(3, FeedProperties(0).briefing_max_items)
        self.assertEqual(5, FeedProperties(5).briefing_max_items)


if __name__ == "__main__":
    unittest.main()
