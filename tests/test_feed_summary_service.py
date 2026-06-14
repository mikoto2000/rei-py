import unittest
from datetime import datetime, timezone

from rei.feed_models import FeedBriefingItem, FeedProperties
from rei.feed_summary_service import FeedSummaryService


class FakeFeedService:
    def __init__(self, items):
        self.items = items

    def list_briefing_items(self, from_, to, max_items_per_feed):
        return self.items

    def find_briefing_item(self, item_id):
        return self.items[0]


class FakeGenerator:
    def __init__(self, result="summary", error=None):
        self.result = result
        self.error = error
        self.prompts = []

    def generate(self, prompt):
        self.prompts.append(prompt)
        if self.error:
            raise self.error
        return self.result


class FeedSummaryServiceTest(unittest.TestCase):
    def test_summarize_briefing_returns_no_items_message(self):
        service = FeedSummaryService(
            FakeFeedService([]),
            page_fetcher=lambda item: None,
            summary_generator=FakeGenerator(),
            feed_properties=FeedProperties(3),
        )

        self.assertEqual(
            "昨日 00:00 以降の新着記事はありませんでした",
            service.summarize_briefing(_dt(0), _dt(1)),
        )

    def test_summarize_briefing_builds_prompt_with_fallback_page_content(self):
        item = _item()
        generator = FakeGenerator("generated")
        service = FeedSummaryService(
            FakeFeedService([item]),
            page_fetcher=lambda item: None,
            summary_generator=generator,
            feed_properties=FeedProperties(3),
        )

        self.assertEqual("generated", service.summarize_briefing(_dt(0), _dt(1)))

        self.assertIn("記事一覧", generator.prompts[0])
        self.assertIn("title=Today url=https://example.com/today", generator.prompts[0])

    def test_summarize_item_returns_failure_message_when_generator_fails(self):
        service = FeedSummaryService(
            FakeFeedService([_item()]),
            page_fetcher=lambda item: None,
            summary_generator=FakeGenerator(error=RuntimeError("boom")),
            feed_properties=FeedProperties(3),
        )

        self.assertEqual(
            "記事要約の生成に失敗しました。タイトルと URL を確認してください。",
            service.summarize_item(1),
        )


def _dt(hour):
    return datetime(2026, 4, 22, hour, 0, tzinfo=timezone.utc)


def _item():
    return FeedBriefingItem(
        id=1,
        title="Today",
        url="https://example.com/today",
        published_at=_dt(7),
        feed_name="Example Feed",
    )


if __name__ == "__main__":
    unittest.main()
