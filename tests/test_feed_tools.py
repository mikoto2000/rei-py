import unittest

from rei.feed_models import FeedUpdateResult
from rei.feed_tools import FeedTools


class FakeFeedService:
    def __init__(self):
        self.calls = []

    def list(self):
        self.calls.append(("list",))
        return ["feed"]

    def add(self, url, display_name):
        self.calls.append(("add", url, display_name))
        return "created"

    def delete(self, feed_id):
        self.calls.append(("delete", feed_id))


class FakeFeedUpdateService:
    def __init__(self):
        self.calls = []

    def update_all(self):
        self.calls.append(("update_all",))
        return [FeedUpdateResult(1, "Feed", 2, None)]

    def update(self, feed_id):
        self.calls.append(("update", feed_id))
        return FeedUpdateResult(feed_id, "Feed", 0, "failed")


class FakeFeedSummaryService:
    def __init__(self):
        self.calls = []

    def summarize_briefing(self):
        self.calls.append(("summarize_briefing",))
        return "briefing"

    def summarize_item(self, item_id):
        self.calls.append(("summarize_item", item_id))
        return "item"


class FeedToolsTest(unittest.TestCase):
    def test_feed_tools_delegate_to_services(self):
        feed_service = FakeFeedService()
        update_service = FakeFeedUpdateService()
        summary_service = FakeFeedSummaryService()
        tools = FeedTools(feed_service, update_service, summary_service)

        self.assertEqual(["feed"], tools.feed_list())
        self.assertEqual("created", tools.feed_add("https://example.com/feed.xml", "Example"))
        self.assertEqual("削除: 1", tools.feed_delete(1))
        self.assertEqual("- Feed | +2", tools.feed_update(None))
        self.assertEqual("- Feed | error=failed", tools.feed_update(1))
        self.assertEqual("briefing", tools.feed_summarize_briefing())
        self.assertEqual("item", tools.feed_summarize_item(10))

        self.assertEqual([("list",), ("add", "https://example.com/feed.xml", "Example"), ("delete", 1)], feed_service.calls)
        self.assertEqual([("update_all",), ("update", 1)], update_service.calls)
        self.assertEqual([("summarize_briefing",), ("summarize_item", 10)], summary_service.calls)


if __name__ == "__main__":
    unittest.main()
