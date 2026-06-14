import io
import unittest
from datetime import datetime, timezone

from rei.commands import CommandRegistry
from rei.feed_commands import register_feed_commands
from rei.feed_models import Feed, FeedBriefingItem, FeedUpdateResult


class FakeFeedService:
    def __init__(self):
        self.calls = []
        self.feed = _feed(1, "https://example.com/feed.xml", "Example Feed", True)

    def add(self, url, display_name):
        self.calls.append(("add", url, display_name))
        return _feed(1, url, display_name, True)

    def list(self):
        self.calls.append(("list",))
        return [self.feed]

    def update(self, feed_id, display_name, enabled):
        self.calls.append(("update", feed_id, display_name, enabled))
        return _feed(feed_id, self.feed.url, display_name or self.feed.display_name, self.feed.enabled if enabled is None else enabled)

    def delete(self, feed_id):
        self.calls.append(("delete", feed_id))

    def list_briefing_items(self, from_, to, limit):
        self.calls.append(("list_briefing_items", from_, to, limit))
        return [_briefing_item()]


class FakeFeedUpdateService:
    def __init__(self, results=None):
        self.calls = []
        self.results = results or [FeedUpdateResult(1, "Example Feed", 2, None)]

    def update_all(self):
        self.calls.append(("update_all",))
        return self.results

    def update(self, feed_id):
        self.calls.append(("update", feed_id))
        return self.results[0]


class FakeFeedSummaryService:
    def __init__(self):
        self.calls = []

    def summarize_briefing(self):
        self.calls.append(("summarize_briefing",))
        return "briefing summary"

    def summarize_item(self, item_id):
        self.calls.append(("summarize_item", item_id))
        return "item summary"


class FeedCommandsTest(unittest.TestCase):
    def test_feed_add_delegates_to_service(self):
        service = FakeFeedService()
        registry = CommandRegistry()
        register_feed_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/feed add --name Example https://example.com/feed.xml", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([("add", "https://example.com/feed.xml", "Example")], service.calls)
        self.assertEqual("追加: 1 | Example | https://example.com/feed.xml\n", stdout.getvalue())

    def test_feed_list_prints_feeds(self):
        service = FakeFeedService()
        registry = CommandRegistry()
        register_feed_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/feed list", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([("list",)], service.calls)
        self.assertEqual("Example Feed | https://example.com/feed.xml | - | enabled\n", stdout.getvalue())

    def test_feed_list_prints_empty_message(self):
        class EmptyFeedService(FakeFeedService):
            def list(self):
                return []

        registry = CommandRegistry()
        register_feed_commands(registry, EmptyFeedService())
        stdout = io.StringIO()

        exit_code = registry.dispatch("/feed list", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("登録済みフィードはありません\n", stdout.getvalue())

    def test_feed_edit_resolves_enabled_flags(self):
        service = FakeFeedService()
        registry = CommandRegistry()
        register_feed_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/feed edit --name Renamed --disabled 1", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([("update", 1, "Renamed", False)], service.calls)
        self.assertEqual("更新: 1 | Renamed | disabled\n", stdout.getvalue())

    def test_feed_delete_delegates_to_service(self):
        service = FakeFeedService()
        registry = CommandRegistry()
        register_feed_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/feed delete 1", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([("delete", 1)], service.calls)
        self.assertEqual("削除: 1\n", stdout.getvalue())

    def test_feed_update_all_prints_results(self):
        feed_service = FakeFeedService()
        update_service = FakeFeedUpdateService()
        registry = CommandRegistry()
        register_feed_commands(registry, feed_service, update_service)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/feed update", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([("update_all",)], update_service.calls)
        self.assertEqual("更新: Example Feed | +2\n", stdout.getvalue())

    def test_feed_update_prints_failure_result(self):
        feed_service = FakeFeedService()
        update_service = FakeFeedUpdateService([FeedUpdateResult(1, "Example Feed", 0, "failed")])
        registry = CommandRegistry()
        register_feed_commands(registry, feed_service, update_service)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/feed update 1", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([("update", 1)], update_service.calls)
        self.assertEqual("更新失敗: Example Feed | failed\n", stdout.getvalue())

    def test_feed_summary_delegates_to_service(self):
        summary_service = FakeFeedSummaryService()
        registry = CommandRegistry()
        register_feed_commands(registry, FakeFeedService(), feed_summary_service=summary_service)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/feed summary", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([("summarize_briefing",)], summary_service.calls)
        self.assertEqual("briefing summary\n", stdout.getvalue())

    def test_feed_item_list_prints_items(self):
        service = FakeFeedService()
        registry = CommandRegistry()
        register_feed_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch(
            "/feed item list --from 2026-04-22T00:00:00Z --to 2026-04-22T23:00:00Z --limit 5",
            stdout=stdout,
            stderr=io.StringIO(),
        )

        self.assertEqual(0, exit_code)
        self.assertEqual("1 | 2026-04-22T07:00:00Z | Example Feed | Today | https://example.com/today\n", stdout.getvalue())

    def test_feed_item_summarize_delegates_to_service(self):
        summary_service = FakeFeedSummaryService()
        registry = CommandRegistry()
        register_feed_commands(registry, FakeFeedService(), feed_summary_service=summary_service)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/feed item summarize 1", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([("summarize_item", 1)], summary_service.calls)
        self.assertEqual("item summary\n", stdout.getvalue())


def _feed(feed_id, url, display_name, enabled):
    now = datetime(2026, 4, 22, 7, 0, tzinfo=timezone.utc)
    return Feed(
        id=feed_id,
        url=url,
        title=None,
        site_url=None,
        description=None,
        display_name=display_name,
        enabled=enabled,
        created_at=now,
        updated_at=now,
        last_fetched_at=None,
    )


def _briefing_item():
    return FeedBriefingItem(
        id=1,
        title="Today",
        url="https://example.com/today",
        published_at=datetime(2026, 4, 22, 7, 0, tzinfo=timezone.utc),
        feed_name="Example Feed",
    )


if __name__ == "__main__":
    unittest.main()
